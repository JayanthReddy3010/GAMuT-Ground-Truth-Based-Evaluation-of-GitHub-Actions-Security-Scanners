"""Phase 2 tests for explanation engine, prompt assembly, 6-category validation, and /api/v1/ai/explain."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gamut.ai import engine as engine_mod
from gamut.ai import evidence as ev_mod
from gamut.ai import prompts as prompts_mod
from gamut.ai import validators as val_mod
from gamut.ai.prompts import build_explain_prompts
from gamut.ai.schemas import EvidenceError
from gamut.ai.service import AiConfig, AiGenerationResult, AiProviderError, get_rate_limiter
from gamut.ai.validators import validate_explanation
from gamut.api.app import create_app
from gamut.db.models.ops import AiCall
from gamut.db.models.workflow import Workflow

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ai_evidence import _seed_sample_db  # noqa: E402


@pytest.fixture(autouse=True)
def _allow_tmp_storage_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        ev_mod,
        "_ALLOWED_STORAGE_ROOTS",
        (*ev_mod._ALLOWED_STORAGE_ROOTS, tmp_path),
    )


class _FakeProvider:
    def __init__(self, text_or_fn: Any, *, provider: str = "ollama", model: str = "llama3.1") -> None:
        self._text_or_fn = text_or_fn
        self._provider = provider
        self._model = model
        self.calls: list[tuple[str, str, float]] = []

    def generate(
        self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0
    ) -> AiGenerationResult:
        self.calls.append((system_prompt, user_prompt, temperature))
        out = (
            self._text_or_fn(system_prompt, user_prompt)
            if callable(self._text_or_fn)
            else str(self._text_or_fn)
        )
        return AiGenerationResult(
            text=out,
            model=self._model,
            model_version="test-v1",
            provider=self._provider,
        )


def _mock_cfg(provider: str = "ollama", rate_limit: int = 20) -> AiConfig:
    return AiConfig(
        provider=provider,
        model="llama3.1",
        model_version="test-v1",
        base_url="http://127.0.0.1:11434",
        api_key="test-key" if provider != "ollama" else "",
        temperature=0.0,
        timeout_seconds=10.0,
        rate_limit_per_min=rate_limit,
    )


def _valid_output_for_bundle(bundle: Any) -> str:
    ref0 = bundle.evidence_refs[0]
    claims: list[dict[str, Any]] = [
        {
            "claim_id": "c1",
            "claim_type": "evidence_observation",
            "statement": f"Observed authorized evidence for {ref0}.",
            "cited_refs": [ref0],
            "entity_refs": [bundle.entities[0].ref] if bundle.entities else [],
            "metric_ref": None,
        }
    ]
    if bundle.metrics:
        m0 = bundle.metrics[0]
        sid = int(m0.entity_ref.split(":", 1)[1]) if m0.entity_ref and m0.entity_ref.startswith("scanner:") else None
        claims.append(
            {
                "claim_id": "c2",
                "claim_type": "metric_statement",
                "statement": f"Metric {m0.name} is {m0.value}.",
                "cited_refs": [m0.metric_id],
                "entity_refs": [m0.entity_ref] if m0.entity_ref else [],
                "metric_ref": {
                    "metric_id": m0.metric_id,
                    "metric_name": m0.name,
                    "scanner_id": sid,
                    "experiment_id": bundle.scope.experiment_id,
                    "tolerance": bundle.scope.tolerance,
                    "weakness_class": m0.weakness_class,
                    "claimed_value": m0.value,
                },
            }
        )
    return json.dumps(
        {
            "summary": f"Evidence-grounded summary for {bundle.explanation_type}.",
            "claims": claims,
            "limitations_acknowledged": bundle.limitations[:2],
            "uncertainty": None,
        }
    )


def test_explain_endpoint_all_six_types_and_read_only_benchmark(
    clean_tables: None, admin_engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = clean_tables
    get_rate_limiter().reset()
    with Session(admin_engine) as db:
        ids = _seed_sample_db(db, tmp_path)
        wf_count_before = db.scalar(select(func.count()).select_from(Workflow))

    monkeypatch.setattr("httpx.post", lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("No HTTP")))

    app = create_app()
    app.state.db_engine = admin_engine
    client = TestClient(app)

    cases = [
        ("workflow", {"workflow_id": ids["wf_a"]}),
        ("mutation", {"case_id": ids["case"]}),
        ("finding", {"finding_id": ids["f_a"]}),
        ("detection_miss", {"case_id": ids["case"], "scanner_id": ids["sc1"], "tolerance": "overlap"}),
        ("metrics", {"scope": "part_a", "experiment_id": ids["exp_a"], "tolerance": "overlap"}),
        ("comparison", {"scope": "part_a", "experiment_id": ids["exp_a"], "scanner_ids": [ids["sc1"], ids["sc2"]], "tolerance": "overlap"}),
    ]

    for etype, ctx in cases:
        with Session(admin_engine) as db:
            from gamut.ai.evidence import retrieve_evidence

            expected_bundle = retrieve_evidence(db, etype, ctx)  # type: ignore[arg-type]
        fake = _FakeProvider(_valid_output_for_bundle(expected_bundle))
        monkeypatch.setattr(engine_mod, "get_ai_config", lambda: _mock_cfg())
        monkeypatch.setattr(engine_mod, "get_ai_provider", lambda _cfg, f=fake: f)

        resp = client.post("/api/v1/ai/explain", json={"explanation_type": etype, "context": ctx})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["evidence_status"] == "verified"
        assert body["ai_status"] == "validated"
        assert body["validation_status"] == "passed"
        assert body["explanation"] is not None
        assert body["call_id"] is not None
        assert len(fake.calls) == 1
        if expected_bundle.metrics:
            assert len(body["rendered_metrics"]) >= 1
            assert body["rendered_metrics"][0]["authoritative_value"] == expected_bundle.metrics[0].value

    with Session(admin_engine) as db:
        assert db.scalar(select(func.count()).select_from(Workflow)) == wf_count_before
        assert db.scalar(select(func.count()).select_from(AiCall)) == 6


def test_six_category_validators_reject_invalid_outputs(
    clean_tables: None, admin_engine, tmp_path: Path
) -> None:
    _ = clean_tables
    with Session(admin_engine) as db:
        ids = _seed_sample_db(db, tmp_path)
        from gamut.ai.evidence import retrieve_evidence

        bundle_a = retrieve_evidence(db, "metrics", {"scope": "part_a", "experiment_id": ids["exp_a"], "tolerance": "overlap"})
        bundle_b = retrieve_evidence(db, "metrics", {"scope": "part_b", "experiment_id": ids["exp_b"]})
        bundle_cmp = retrieve_evidence(db, "comparison", {"scope": "part_a", "experiment_id": ids["exp_a"], "scanner_ids": [ids["sc1"], ids["sc2"]], "tolerance": "overlap"})
        bundle_fail = retrieve_evidence(db, "detection_miss", {"case_id": ids["case"], "scanner_id": ids["sc3"], "tolerance": "overlap"})
        bundle_fb = retrieve_evidence(db, "finding", {"finding_id": ids["f_b"]})

    # 1. Schema failures: malformed JSON, extra field, oversized
    for bad_raw in ("not json", json.dumps({"summary": "ok", "claims": [{"claim_id": "1", "claim_type": "evidence_observation", "statement": "x", "cited_refs": [bundle_a.evidence_refs[0]], "extra": 1}]})):
        parsed, _, rep = validate_explanation(bad_raw, bundle_a)
        assert parsed is None and rep.passed is False
        assert rep.categories[0].passed is False

    # 2. Citation failures: fabricated & duplicate ref
    fab = json.loads(_valid_output_for_bundle(bundle_a))
    fab["claims"][0]["cited_refs"] = ["finding:999999"]
    parsed, _, rep = validate_explanation(json.dumps(fab), bundle_a)
    assert parsed is None and not next(c for c in rep.categories if c.category == "citation").passed

    dup = json.loads(_valid_output_for_bundle(bundle_a))
    dup["claims"][0]["cited_refs"] = [bundle_a.evidence_refs[0], bundle_a.evidence_refs[0]]
    parsed, _, rep = validate_explanation(json.dumps(dup), bundle_a)
    assert parsed is None and not next(c for c in rep.categories if c.category == "citation").passed

    # 3. Numerical failure: wrong count & unsupported number
    bad_num = json.loads(_valid_output_for_bundle(bundle_a))
    bad_num["claims"][1]["metric_ref"]["claimed_value"] = 0.42
    bad_num["claims"][1]["statement"] = "Recall is 42.0%."
    parsed, _, rep = validate_explanation(json.dumps(bad_num), bundle_a)
    assert parsed is None and not next(c for c in rep.categories if c.category == "numerical").passed

    # 4. Entity failure: cross-scanner / out-of-context entity in statement
    bad_ent = json.loads(_valid_output_for_bundle(bundle_a))
    bad_ent["claims"][0]["statement"] = "Scanner scanner:9999 outperformed."
    parsed, _, rep = validate_explanation(json.dumps(bad_ent), bundle_a)
    assert parsed is None and not next(c for c in rep.categories if c.category == "entity").passed

    # 5. Scope failures: Part B GT, native GT, comparison ranking, failed execution as confirmed miss
    bad_b = json.loads(_valid_output_for_bundle(bundle_b))
    bad_b["summary"] = "Part B ground truth confirms 100% true positive rate."
    parsed, _, rep = validate_explanation(json.dumps(bad_b), bundle_b)
    assert parsed is None and not next(c for c in rep.categories if c.category == "scope").passed

    bad_cmp = json.loads(_valid_output_for_bundle(bundle_cmp))
    bad_cmp["summary"] = "zizmor is the universally best scanner."
    parsed, _, rep = validate_explanation(json.dumps(bad_cmp), bundle_cmp)
    assert parsed is None and not next(c for c in rep.categories if c.category == "scope").passed

    bad_fail = json.loads(_valid_output_for_bundle(bundle_fail))
    bad_fail["summary"] = "This is a confirmed detection miss."
    parsed, _, rep = validate_explanation(json.dumps(bad_fail), bundle_fail)
    assert parsed is None and not next(c for c in rep.categories if c.category == "scope").passed

    bad_fb = json.loads(_valid_output_for_bundle(bundle_fb))
    bad_fb["summary"] = "This finding is a verified true positive."
    parsed, _, rep = validate_explanation(json.dumps(bad_fb), bundle_fb)
    assert parsed is None and not next(c for c in rep.categories if c.category == "scope").passed

    # 6. Metric association failures: scanner swap, metric swap, experiment swap, tolerance swap
    for field, bad_val in (
        ("scanner_id", ids["sc2"]),
        ("metric_name", "precision"),
        ("experiment_id", 9999),
        ("tolerance", "exact"),
    ):
        swap = json.loads(_valid_output_for_bundle(bundle_a))
        swap["claims"][1]["metric_ref"][field] = bad_val
        parsed, _, rep = validate_explanation(json.dumps(swap), bundle_a)
        assert parsed is None and not next(c for c in rep.categories if c.category == "metric_association").passed


def test_provenance_privacy_prompt_injection_and_fallbacks(
    clean_tables: None, admin_engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = clean_tables
    get_rate_limiter().reset()
    with Session(admin_engine) as db:
        ids = _seed_sample_db(db, tmp_path)
        from gamut.ai.evidence import retrieve_evidence

        bundle_mut = retrieve_evidence(db, "mutation", {"case_id": ids["case"]})

    # Prompt construction preserves UNTRUSTED_DATA_JSON and redacts secrets
    sys_p, usr_p = build_explain_prompts(bundle_mut)
    assert "data_not_instructions" in sys_p
    assert "UNTRUSTED_DATA_JSON=" in usr_p
    assert "ghp_RealLikeSecretToken9988776655" not in usr_p

    # Prompt size overflow
    with monkeypatch.context() as mp:
        mp.setattr(prompts_mod, "MAX_PROMPT_BYTES", 100)
        with pytest.raises(EvidenceError) as e_big:
            build_explain_prompts(bundle_mut)
        assert e_big.value.code == "prompt_too_large"

    app = create_app()
    app.state.db_engine = admin_engine
    client = TestClient(app)

    # Restricted & unknown provenance NEVER invoke provider (not even local Ollama) and return 403
    called = False

    def _forbid_provider(*_a: Any, **_kw: Any) -> Any:
        nonlocal called
        called = True
        raise AssertionError("Provider must never be called for restricted/unknown provenance")

    monkeypatch.setattr(engine_mod, "get_ai_config", lambda: _mock_cfg("ollama"))
    monkeypatch.setattr(engine_mod, "get_ai_provider", _forbid_provider)

    for ctx in (
        {"explanation_type": "workflow", "context": {"workflow_id": ids["wf_up"]}},
        {"explanation_type": "workflow", "context": {"workflow_id": ids["wf_b_missing"]}},
        {"explanation_type": "finding", "context": {"finding_id": ids["f_up"]}},
    ):
        r = client.post("/api/v1/ai/explain", json=ctx)
        assert r.status_code == 403
        assert "evidence" not in r.json()
        assert called is False

    # Provider unavailable -> returns verified evidence with ai_status=unavailable
    from gamut.ai.service import AiUnavailableError

    monkeypatch.setattr(engine_mod, "get_ai_provider", lambda _c: (_ for _ in ()).throw(AiUnavailableError("not configured")))
    r_unavail = client.post("/api/v1/ai/explain", json={"explanation_type": "workflow", "context": {"workflow_id": ids["wf_a"]}})
    assert r_unavail.status_code == 200
    assert r_unavail.json()["ai_status"] == "unavailable"
    assert r_unavail.json()["evidence"]["evidence_status"] == "verified"
    assert r_unavail.json()["explanation"] is None

    # Provider error / timeout -> preserves authorized evidence, explanation=None
    class _ErrProvider:
        def generate(self, *_a: Any, **_kw: Any) -> AiGenerationResult:
            raise AiProviderError("AI provider request timed out")

    monkeypatch.setattr(engine_mod, "get_ai_provider", lambda _c: _ErrProvider())
    r_err = client.post("/api/v1/ai/explain", json={"explanation_type": "workflow", "context": {"workflow_id": ids["wf_a"]}})
    assert r_err.status_code == 200
    assert r_err.json()["ai_status"] == "provider_error"
    assert r_err.json()["explanation"] is None
    assert r_err.json()["evidence"]["evidence_status"] == "verified"

    # Rate limit exceeded -> ai_status=rate_limited, preserves authorized evidence
    monkeypatch.setattr(engine_mod, "get_ai_config", lambda: _mock_cfg("ollama", rate_limit=1))
    monkeypatch.setattr(engine_mod, "get_ai_provider", lambda _c: _FakeProvider("bad"))
    get_rate_limiter().reset()
    r_first = client.post("/api/v1/ai/explain", json={"explanation_type": "workflow", "context": {"workflow_id": ids["wf_a"]}})
    assert r_first.json()["ai_status"] == "validation_failed"
    assert r_first.json()["explanation"] is None
    r_rl = client.post("/api/v1/ai/explain", json={"explanation_type": "workflow", "context": {"workflow_id": ids["wf_a"]}})
    assert r_rl.status_code == 200
    assert r_rl.json()["ai_status"] == "rate_limited"
    assert r_rl.json()["evidence"]["evidence_status"] == "verified"

    # Audit DB failure does not crash or leak secrets
    get_rate_limiter().reset()
    monkeypatch.setattr(engine_mod, "get_ai_config", lambda: _mock_cfg("ollama", rate_limit=20))
    monkeypatch.setattr(engine_mod, "record_ai_call", lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("audit disk full")))
    r_aud = client.post("/api/v1/ai/explain", json={"explanation_type": "workflow", "context": {"workflow_id": ids["wf_a"]}})
    assert r_aud.status_code == 200
    assert any("Audit logging failed" in lim for lim in r_aud.json()["limitations"])

    # Output size bound check
    monkeypatch.setattr(val_mod, "MAX_PROVIDER_OUTPUT_BYTES", 32)
    parsed, _, rep = validate_explanation('{"summary": "too big for 32 bytes"}', bundle_mut)
    assert parsed is None and not rep.passed


def test_p2_f01_f02_metric_association_and_scoped_numerical_grounding(
    clean_tables: None, admin_engine, tmp_path: Path
) -> None:
    _ = clean_tables
    with Session(admin_engine) as db:
        ids = _seed_sample_db(db, tmp_path)
        from gamut.ai.evidence import retrieve_evidence

        bundle_a = retrieve_evidence(db, "metrics", {"scope": "part_a", "experiment_id": ids["exp_a"], "tolerance": "overlap"})
        bundle_b = retrieve_evidence(db, "metrics", {"scope": "part_b", "experiment_id": ids["exp_b"]})

    # P2-F01: Omitted experiment_id, tolerance, or weakness_class when authoritative -> REJECT
    for omit_field in ("experiment_id", "tolerance", "weakness_class"):
        omitted = json.loads(_valid_output_for_bundle(bundle_a))
        omitted["claims"][1]["metric_ref"][omit_field] = None
        parsed, rendered, rep = validate_explanation(json.dumps(omitted), bundle_a)
        assert parsed is None and rendered == []
        assert not next(c for c in rep.categories if c.category == "metric_association").passed

    # P2-F01: Fabricated non-null dimension when legitimately null (Part B tolerance is None) -> REJECT
    fab_tol = json.loads(_valid_output_for_bundle(bundle_b))
    fab_tol["claims"][1]["metric_ref"]["tolerance"] = "overlap"
    parsed, _, rep = validate_explanation(json.dumps(fab_tol), bundle_b)
    assert parsed is None and not next(c for c in rep.categories if c.category == "metric_association").passed

    # P2-F02: Number from entity ID or another metric cannot authorize prose number
    cross_num = json.loads(_valid_output_for_bundle(bundle_a))
    cross_num["claims"][0]["statement"] = f"Workflow had {ids['exp_a']} findings and 99% recall."
    parsed, _, rep = validate_explanation(json.dumps(cross_num), bundle_a)
    assert parsed is None and not next(c for c in rep.categories if c.category == "numerical").passed

    # P2-F02: Percentage scaling confusion (0.8% != 80% for 1.0 or 0.8)
    pct_bad = json.loads(_valid_output_for_bundle(bundle_a))
    pct_bad["claims"][1]["statement"] = "Metric recall is 1.0%."
    parsed, _, rep = validate_explanation(json.dumps(pct_bad), bundle_a)
    assert parsed is None and not next(c for c in rep.categories if c.category == "numerical").passed


def test_p2_f03_scope_paraphrases_and_legitimate_scoped_language(
    clean_tables: None, admin_engine, tmp_path: Path
) -> None:
    _ = clean_tables
    with Session(admin_engine) as db:
        ids = _seed_sample_db(db, tmp_path)
        from gamut.ai.evidence import retrieve_evidence

        bundle_cmp = retrieve_evidence(db, "comparison", {"scope": "part_a", "experiment_id": ids["exp_a"], "scanner_ids": [ids["sc1"], ids["sc2"]], "tolerance": "overlap"})
        bundle_fail = retrieve_evidence(db, "detection_miss", {"case_id": ids["case"], "scanner_id": ids["sc3"], "tolerance": "overlap"})
        bundle_fb = retrieve_evidence(db, "finding", {"finding_id": ids["f_b"]})

    # Paraphrases that MUST be rejected
    for bad_phrase in (
        "This scanner always outperforms every other scanner.",
        "This scanner is universally superior.",
        "No other scanner performs better.",
        "This scanner is the best for every workflow.",
        "These results apply to all GitHub Actions workflows.",
    ):
        obj = json.loads(_valid_output_for_bundle(bundle_cmp))
        obj["summary"] = bad_phrase
        parsed, rendered, rep = validate_explanation(json.dumps(obj), bundle_cmp)
        assert parsed is None and rendered == []
        assert not next(c for c in rep.categories if c.category == "scope").passed

    for miss_phrase in (
        "The scanner missed the vulnerability.",
        "The scanner failed to detect the vulnerability.",
        "The scanner overlooked the case.",
    ):
        obj = json.loads(_valid_output_for_bundle(bundle_fail))
        obj["claims"][0]["statement"] = miss_phrase
        parsed, _, rep = validate_explanation(json.dumps(obj), bundle_fail)
        assert parsed is None and not next(c for c in rep.categories if c.category == "scope").passed

    # Legitimate scoped language MUST remain valid
    ok_cmp = json.loads(_valid_output_for_bundle(bundle_cmp))
    ok_cmp["summary"] = "Within this experiment, scanner zizmor had higher recall than actionlint."
    parsed_ok, _, rep_ok = validate_explanation(json.dumps(ok_cmp), bundle_cmp)
    assert parsed_ok is not None and rep_ok.passed

    ok_fail = json.loads(_valid_output_for_bundle(bundle_fail))
    ok_fail["summary"] = "The execution failed, so a confirmed detection miss cannot be established."
    parsed_f, _, rep_f = validate_explanation(json.dumps(ok_fail), bundle_fail)
    assert parsed_f is not None and rep_f.passed

    ok_fb = json.loads(_valid_output_for_bundle(bundle_fb))
    ok_fb["summary"] = "The native scanner reported this finding."
    parsed_n, _, rep_n = validate_explanation(json.dumps(ok_fb), bundle_fb)
    assert parsed_n is not None and rep_n.passed

