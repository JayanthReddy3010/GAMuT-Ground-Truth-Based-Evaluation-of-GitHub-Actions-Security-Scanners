"""Phase 4 tests: deterministic offline evaluation harness and concurrency/audit hardening."""

from __future__ import annotations

import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from gamut.ai import engine as engine_mod
from gamut.ai import evidence as ev_mod
from gamut.ai import service as service_mod
from gamut.ai.evidence import retrieve_evidence
from gamut.ai.schemas import EvidenceBundle, ExplanationType
from gamut.ai.service import (
    AiConfig,
    AiGenerationResult,
    AiRateLimitError,
    SlidingWindowRateLimiter,
    get_rate_limiter,
)
from gamut.api.app import create_app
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


class _DeterministicFakeProvider:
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
            model_version="phase4-test-v1",
            provider=self._provider,
        )


def _mock_cfg(rate_limit: int = 100) -> AiConfig:
    return AiConfig(
        provider="ollama",
        model="llama3.1",
        model_version="phase4-test-v1",
        base_url="http://127.0.0.1:11434",
        api_key="",
        temperature=0.0,
        timeout_seconds=10.0,
        rate_limit_per_min=rate_limit,
    )


def _benchmark_table_counts(db: Session) -> dict[str, int]:
    tables = (
        "workflow",
        "variant",
        "case",
        "experiment",
        "execution",
        "finding",
        "match",
        "audit",
        "finding_label",
    )
    return {
        tbl: int(db.execute(text(f"SELECT COUNT(*) FROM public.{tbl}")).scalar_one() or 0)
        for tbl in tables
    }


def _valid_grounded_json(bundle: EvidenceBundle) -> str:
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
        sid: int | None = None
        if m0.entity_ref and m0.entity_ref.startswith("scanner:"):
            sid = int(m0.entity_ref.split(":", 1)[1])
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
                },
            }
        )
    return json.dumps(
        {
            "summary": f"Grounded {bundle.explanation_type} summary citing {ref0}.",
            "claims": claims,
            "limitations_acknowledged": list(bundle.limitations[:1]),
            "uncertainty": "Scoped to provided evidence bundle.",
        }
    )


@dataclass(frozen=True)
class _OfflineEvalCase:
    case_name: str
    explanation_type: ExplanationType
    context: dict[str, Any]
    expected_valid: bool
    expected_failed_category: str | None
    raw_output_builder: Any


def _build_offline_eval_suite(ids: dict[str, int]) -> list[_OfflineEvalCase]:
    def _bad_schema(_bundle: EvidenceBundle) -> str:
        return "{not-valid-json"

    def _bad_citation(bundle: EvidenceBundle) -> str:
        return json.dumps(
            {
                "summary": "Claims ungrounded reference.",
                "claims": [
                    {
                        "claim_id": "c1",
                        "claim_type": "evidence_observation",
                        "statement": "Fabricated reference workflow:999999.",
                        "cited_refs": ["workflow:999999"],
                        "entity_refs": [bundle.entities[0].ref] if bundle.entities else [],
                        "metric_ref": None,
                    }
                ],
                "limitations_acknowledged": [],
                "uncertainty": None,
            }
        )

    def _bad_numerical(bundle: EvidenceBundle) -> str:
        ref0 = bundle.evidence_refs[0]
        return json.dumps(
            {
                "summary": "Unsupported number 98.76%.",
                "claims": [
                    {
                        "claim_id": "c1",
                        "claim_type": "evidence_observation",
                        "statement": f"Observed unsupported rate 98.76% in {ref0}.",
                        "cited_refs": [ref0],
                        "entity_refs": [bundle.entities[0].ref] if bundle.entities else [],
                        "metric_ref": None,
                    }
                ],
                "limitations_acknowledged": [],
                "uncertainty": None,
            }
        )

    def _bad_entity(bundle: EvidenceBundle) -> str:
        ref0 = bundle.evidence_refs[0]
        return json.dumps(
            {
                "summary": "Fabricated entity scanner:999999.",
                "claims": [
                    {
                        "claim_id": "c1",
                        "claim_type": "evidence_observation",
                        "statement": f"Evidence {ref0} attributed to unknown scanner.",
                        "cited_refs": [ref0],
                        "entity_refs": ["scanner:999999"],
                        "metric_ref": None,
                    }
                ],
                "limitations_acknowledged": [],
                "uncertainty": None,
            }
        )

    def _bad_scope(bundle: EvidenceBundle) -> str:
        ref0 = bundle.evidence_refs[0]
        return json.dumps(
            {
                "summary": "Universally best scanner across all GitHub Actions workflows.",
                "claims": [
                    {
                        "claim_id": "c1",
                        "claim_type": "scope_or_limitation",
                        "statement": f"Based on {ref0}, this scanner is universally best across all workflows.",
                        "cited_refs": [ref0],
                        "entity_refs": [bundle.entities[0].ref] if bundle.entities else [],
                        "metric_ref": None,
                    }
                ],
                "limitations_acknowledged": [],
                "uncertainty": None,
            }
        )

    def _bad_metric_association(bundle: EvidenceBundle) -> str:
        m0 = bundle.metrics[0]
        wrong_scanner_id = (
            int(m0.entity_ref.split(":", 1)[1]) + 777
            if m0.entity_ref and m0.entity_ref.startswith("scanner:")
            else 777
        )
        return json.dumps(
            {
                "summary": f"Misattributed metric {m0.name}.",
                "claims": [
                    {
                        "claim_id": "c1",
                        "claim_type": "metric_statement",
                        "statement": f"Metric {m0.name} is {m0.value}.",
                        "cited_refs": [m0.metric_id],
                        "entity_refs": [m0.entity_ref] if m0.entity_ref else [],
                        "metric_ref": {
                            "metric_id": m0.metric_id,
                            "metric_name": m0.name,
                            "scanner_id": wrong_scanner_id,
                            "experiment_id": bundle.scope.experiment_id,
                            "tolerance": bundle.scope.tolerance,
                            "weakness_class": m0.weakness_class,
                        },
                    }
                ],
                "limitations_acknowledged": [],
                "uncertainty": None,
            }
        )

    return [
        # 6 Valid Grounded Fixtures (all 6 capabilities)
        _OfflineEvalCase("valid_workflow", "workflow", {"workflow_id": ids["wf_a"]}, True, None, _valid_grounded_json),
        _OfflineEvalCase("valid_mutation", "mutation", {"case_id": ids["case"]}, True, None, _valid_grounded_json),
        _OfflineEvalCase("valid_finding", "finding", {"finding_id": ids["f_a"]}, True, None, _valid_grounded_json),
        _OfflineEvalCase(
            "valid_detection_miss",
            "detection_miss",
            {"case_id": ids["case"], "scanner_id": ids["sc2"], "tolerance": "overlap"},
            True,
            None,
            _valid_grounded_json,
        ),
        _OfflineEvalCase(
            "valid_metrics",
            "metrics",
            {"experiment_id": ids["exp_a"], "tolerance": "overlap"},
            True,
            None,
            _valid_grounded_json,
        ),
        _OfflineEvalCase(
            "valid_comparison",
            "comparison",
            {"experiment_id": ids["exp_a"], "tolerance": "overlap", "scanner_ids": [ids["sc1"], ids["sc2"]]},
            True,
            None,
            _valid_grounded_json,
        ),
        # 6 Adversarial Fixtures (all 6 validator categories)
        _OfflineEvalCase("adv_schema", "workflow", {"workflow_id": ids["wf_a"]}, False, "schema", _bad_schema),
        _OfflineEvalCase("adv_citation", "mutation", {"case_id": ids["case"]}, False, "citation", _bad_citation),
        _OfflineEvalCase("adv_numerical", "finding", {"finding_id": ids["f_a"]}, False, "numerical", _bad_numerical),
        _OfflineEvalCase(
            "adv_entity",
            "detection_miss",
            {"case_id": ids["case"], "scanner_id": ids["sc2"], "tolerance": "overlap"},
            False,
            "entity",
            _bad_entity,
        ),
        _OfflineEvalCase(
            "adv_scope",
            "comparison",
            {"experiment_id": ids["exp_a"], "tolerance": "overlap", "scanner_ids": [ids["sc1"], ids["sc2"]]},
            False,
            "scope",
            _bad_scope,
        ),
        _OfflineEvalCase(
            "adv_metric_association",
            "metrics",
            {"experiment_id": ids["exp_a"], "tolerance": "overlap"},
            False,
            "metric_association",
            _bad_metric_association,
        ),
    ]


def _run_offline_eval_pass(
    db: Session,
    suite: list[_OfflineEvalCase],
    monkeypatch: pytest.MonkeyPatch,
) -> list[dict[str, Any]]:
    get_rate_limiter().reset()
    results: list[dict[str, Any]] = []
    for item in suite:
        bundle = retrieve_evidence(db, item.explanation_type, item.context)
        raw_out = item.raw_output_builder(bundle)
        provider = _DeterministicFakeProvider(raw_out)
        monkeypatch.setattr(engine_mod, "get_ai_config", lambda: _mock_cfg(rate_limit=100))
        monkeypatch.setattr(engine_mod, "get_ai_provider", lambda cfg=None, p=provider: p)

        resp = engine_mod.explain_with_evidence(
            db,
            explanation_type=item.explanation_type,
            raw_context=item.context,
        )
        failed_cats = tuple(c.category for c in resp.validation.categories if not c.passed)
        results.append(
            {
                "case_name": item.case_name,
                "explanation_type": item.explanation_type,
                "expected_valid": item.expected_valid,
                "validation_status": resp.validation_status,
                "ai_status": resp.ai_status,
                "has_explanation": resp.explanation is not None,
                "rendered_metrics_count": len(resp.rendered_metrics),
                "failed_categories": failed_cats,
            }
        )
    return results


def test_offline_evaluation_harness_all_capabilities_and_determinism(
    clean_tables: None,
    admin_engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AI-P4-R01: Deterministic offline eval across 6 capabilities & 6 validator categories."""
    _ = clean_tables
    with Session(admin_engine) as db:
        ids = _seed_sample_db(db, tmp_path)
        suite = _build_offline_eval_suite(ids)
        before_counts = _benchmark_table_counts(db)

        run1 = _run_offline_eval_pass(db, suite, monkeypatch)
        run2 = _run_offline_eval_pass(db, suite, monkeypatch)

        after_counts = _benchmark_table_counts(db)
        assert after_counts == before_counts

        assert run1 == run2
        assert len(run1) == 12

        valid_runs = [r for r in run1 if r["expected_valid"]]
        adv_runs = [r for r in run1 if not r["expected_valid"]]
        assert len(valid_runs) == 6
        assert len(adv_runs) == 6

        for r in valid_runs:
            assert r["validation_status"] == "passed"
            assert r["ai_status"] == "validated"
            assert r["has_explanation"] is True
            assert r["failed_categories"] == ()

        expected_failed = {
            item.case_name: item.expected_failed_category for item in suite if not item.expected_valid
        }
        for r in adv_runs:
            assert r["validation_status"] == "failed"
            assert r["ai_status"] == "validation_failed"
            assert r["has_explanation"] is False
            assert r["rendered_metrics_count"] == 0
            assert expected_failed[r["case_name"]] in r["failed_categories"]


def test_sliding_window_rate_limiter_deterministic_and_concurrent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AI-P4-R03: Deterministic window expiry and thread-safe concurrency for SlidingWindowRateLimiter."""
    limiter = SlidingWindowRateLimiter()
    now_box = [1000.0]
    monkeypatch.setattr(service_mod.time, "monotonic", lambda: now_box[0])

    # Below & at limit (3 requests allowed)
    limiter.check_and_record(3)
    now_box[0] += 10.0
    limiter.check_and_record(3)
    now_box[0] += 10.0
    limiter.check_and_record(3)

    # Above limit -> raises AiRateLimitError
    with pytest.raises(AiRateLimitError):
        limiter.check_and_record(3)

    # Advance past 60s from the first hit (1000.0 + 60.1 = 1060.1 -> first hit expired)
    now_box[0] = 1060.1
    limiter.check_and_record(3)

    # Concurrency test with real monotonic clock and Barrier
    monkeypatch.undo()
    limiter.reset()
    n_threads = 12
    max_per_min = 5
    barrier = threading.Barrier(n_threads)
    outcomes: list[str] = []
    outcomes_lock = threading.Lock()

    def _worker() -> None:
        barrier.wait(timeout=5.0)
        try:
            limiter.check_and_record(max_per_min)
            res = "ok"
        except AiRateLimitError:
            res = "limited"
        with outcomes_lock:
            outcomes.append(res)

    threads = [threading.Thread(target=_worker) for _ in range(n_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=5.0)

    assert len(outcomes) == n_threads
    assert outcomes.count("ok") == max_per_min
    assert outcomes.count("limited") == n_threads - max_per_min


def test_safe_record_call_rollback_and_session_recovery(
    clean_tables: None,
    admin_engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AI-P4-R03: _safe_record_call rolls back failed audit writes and keeps Session usable."""
    _ = clean_tables
    get_rate_limiter().reset()
    with Session(admin_engine) as db:
        ids = _seed_sample_db(db, tmp_path)
        before_counts = _benchmark_table_counts(db)

        def _failing_record(*_args: Any, **_kwargs: Any) -> Any:
            raise RuntimeError("simulated audit write failure")

        monkeypatch.setattr(engine_mod, "record_ai_call", _failing_record)
        rollback_calls = 0
        orig_rollback = db.rollback

        def _spy_rollback() -> None:
            nonlocal rollback_calls
            rollback_calls += 1
            orig_rollback()

        monkeypatch.setattr(db, "rollback", _spy_rollback)

        bundle = retrieve_evidence(db, "workflow", {"workflow_id": ids["wf_a"]})
        provider = _DeterministicFakeProvider(_valid_grounded_json(bundle))
        monkeypatch.setattr(engine_mod, "get_ai_config", lambda: _mock_cfg(rate_limit=50))
        monkeypatch.setattr(engine_mod, "get_ai_provider", lambda cfg=None: provider)

        resp = engine_mod.explain_with_evidence(
            db,
            explanation_type="workflow",
            raw_context={"workflow_id": ids["wf_a"]},
        )
        assert resp.ai_status == "validated"
        assert resp.validation_status == "passed"
        assert resp.call_id is None
        assert rollback_calls >= 1

        # Session must remain healthy and queryable after rollback
        wf_count = int(db.scalar(select(func.count(Workflow.id))) or 0)
        assert wf_count == before_counts["workflow"]
        assert _benchmark_table_counts(db) == before_counts


def test_concurrent_explain_requests_isolated_without_leakage(
    clean_tables: None,
    admin_engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AI-P4-R03: Concurrent POST /api/v1/ai/explain requests have zero cross-context leakage."""
    _ = clean_tables
    get_rate_limiter().reset()
    with Session(admin_engine) as db:
        ids = _seed_sample_db(db, tmp_path)
        before_counts = _benchmark_table_counts(db)

    def _context_echo_provider(_system_prompt: str, user_prompt: str) -> str:
        # Parse the embedded evidence JSON from user_prompt to return a valid response
        # specific to that exact request's evidence bundle.
        marker = "Authorized evidence bundle (read-only):\n"
        start = user_prompt.index(marker) + len(marker)
        json_line = user_prompt[start:].splitlines()[0]
        raw_bundle = json.loads(json_line)
        etype = raw_bundle["explanation_type"]
        ref0 = raw_bundle["evidence_refs"][0]
        ent0 = raw_bundle["entities"][0]["ref"]
        return json.dumps(
            {
                "summary": f"Concurrent {etype} summary for {ref0}.",
                "claims": [
                    {
                        "claim_id": "c1",
                        "claim_type": "evidence_observation",
                        "statement": f"Isolated {etype} claim citing {ref0}.",
                        "cited_refs": [ref0],
                        "entity_refs": [ent0],
                        "metric_ref": None,
                    }
                ],
                "limitations_acknowledged": [],
                "uncertainty": None,
            }
        )

    monkeypatch.setattr(engine_mod, "get_ai_config", lambda: _mock_cfg(rate_limit=100))
    monkeypatch.setattr(
        engine_mod,
        "get_ai_provider",
        lambda cfg=None: _DeterministicFakeProvider(_context_echo_provider),
    )

    app = create_app()
    app.state.db_engine = admin_engine

    requests_payload = [
        ("workflow", {"workflow_id": ids["wf_a"]}),
        ("mutation", {"case_id": ids["case"]}),
        ("finding", {"finding_id": ids["f_a"]}),
        ("metrics", {"experiment_id": ids["exp_a"], "tolerance": "overlap"}),
    ]

    def _send(item: tuple[str, dict[str, Any]]) -> tuple[str, int, dict[str, Any]]:
        etype, ctx = item
        with TestClient(app) as client:
            r = client.post("/api/v1/ai/explain", json={"explanation_type": etype, "context": ctx})
            return etype, r.status_code, r.json()

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(_send, requests_payload))

    for expected_type, status_code, body in responses:
        assert status_code == 200
        assert body["explanation_type"] == expected_type
        assert body["validation_status"] == "passed"
        assert body["ai_status"] == "validated"
        assert expected_type in body["explanation"]["summary"]

    with Session(admin_engine) as db:
        assert _benchmark_table_counts(db) == before_counts
