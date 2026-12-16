"""Regression tests for PBC-01, PBC-02, and PBC-03 on isolated gamut_test."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from gamut.ai import service as ai_svc
from gamut.ai.service import AiGenerationResult, AiProviderError
from gamut.api.app import create_app
from gamut.db.models import (
    AiCall,
    Case,
    Execution,
    Experiment,
    Finding,
    Match,
    Scanner,
    Variant,
    Workflow,
)
from gamut.db.models.audit import FindingLabel
from gamut.part_a.provenance import normalized_yaml_hash, raw_yaml_hash
from gamut.part_b.metrics import compute_part_b_metrics
from gamut.scanners.registry import sync_scanners_to_db

WF_YAML_1 = """\
name: CI-1
on: [push]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
"""

WF_YAML_2 = """\
name: CI-2
on: [pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
"""


def _seed_part_b_multi_exp(admin_engine, tmp_path: Path) -> dict[str, object]:
    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar() == "gamut_test"
        sync_scanners_to_db(s)
        scanners = s.execute(select(Scanner).order_by(Scanner.name)).scalars().all()
        sc1, sc2 = scanners[0], scanners[1]

        w1_p = tmp_path / "wf1.yml"
        w2_p = tmp_path / "wf2.yml"
        w1_p.write_text(WF_YAML_1, encoding="utf-8")
        w2_p.write_text(WF_YAML_2, encoding="utf-8")

        wf1 = Workflow(
            part="B",
            source_repo="org/repo1",
            path=".github/workflows/ci1.yml",
            commit_sha="a" * 40,
            licence="MIT",
            file_hash=raw_yaml_hash(WF_YAML_1),
            normalised_hash=normalized_yaml_hash(WF_YAML_1),
            valid=True,
            eligibility={"injection": True},
            categories={},
            dataset_id="test-pbc",
        )
        wf2 = Workflow(
            part="B",
            source_repo="org/repo2",
            path=".github/workflows/ci2.yml",
            commit_sha="b" * 40,
            licence="Apache-2.0",
            file_hash=raw_yaml_hash(WF_YAML_2),
            normalised_hash=normalized_yaml_hash(WF_YAML_2),
            valid=True,
            eligibility={"injection": True},
            categories={},
            dataset_id="test-pbc",
        )
        s.add_all([wf1, wf2])
        s.flush()

        v1 = Variant(
            workflow_id=wf1.id,
            kind="original",
            content_hash=wf1.file_hash,
            storage_path=str(w1_p),
        )
        v2 = Variant(
            workflow_id=wf2.id,
            kind="original",
            content_hash=wf2.file_hash,
            storage_path=str(w2_p),
        )
        s.add_all([v1, v2])
        s.flush()

        exp_old_id = int(
            s.execute(
                text("SELECT public.gamut_create_benchmark_experiment(CAST(:m AS jsonb), :h)"),
                {"m": json.dumps({"part": "B", "batch": "old"}), "h": "1" * 64},
            ).scalar_one()
        )
        exp_new_id = int(
            s.execute(
                text("SELECT public.gamut_create_benchmark_experiment(CAST(:m AS jsonb), :h)"),
                {"m": json.dumps({"part": "B", "batch": "new"}), "h": "2" * 64},
            ).scalar_one()
        )
        exp_old = s.get(Experiment, exp_old_id)
        exp_new = s.get(Experiment, exp_new_id)
        assert exp_old is not None and exp_new is not None

        # exp_old covers wf1 only (2 executions, 2 findings)
        old_fids: list[int] = []
        for idx, sc in enumerate([sc1, sc2]):
            ex = Execution(
                experiment_id=exp_old.id,
                scanner_id=sc.id,
                variant_id=v1.id,
                attempt_number=1,
                is_canonical=True,
                status="completed_with_findings",
                input_hash=v1.content_hash,
                config_hash=sc.config_hash,
                raw_output_hash=f"old{idx}" + "0" * 60,
                runtime_ms=10,
                exit_code=0,
                files_analysed=1,
            )
            s.add(ex)
            s.flush()
            f = Finding(
                execution_id=ex.id,
                scanner_id=sc.id,
                rule_id=f"OLD-{sc.name}",
                mapped_class="injection",
                file=".github/workflows/ci1.yml",
                line_start=1,
                line_end=2,
                message="Old batch finding",
                raw={},
            )
            s.add(f)
            s.flush()
            old_fids.append(f.id)

        # exp_new covers wf1 + wf2 (4 executions, 3 findings on sc1/sc2)
        new_fids: list[int] = []
        for vid, sc, has_finding, msg in [
            (v1.id, sc1, True, "New finding 1 ghp_secret1234567890abcdef"),
            (v1.id, sc2, True, "New finding 2"),
            (v2.id, sc1, True, "New finding 3"),
            (v2.id, sc2, False, ""),
        ]:
            ex = Execution(
                experiment_id=exp_new.id,
                scanner_id=sc.id,
                variant_id=vid,
                attempt_number=1,
                is_canonical=True,
                status="completed_with_findings" if has_finding else "completed_zero_findings",
                input_hash=v1.content_hash,
                config_hash=sc.config_hash,
                raw_output_hash=f"new{vid}{sc.id}" + "0" * (64 - len(f"new{vid}{sc.id}")),
                runtime_ms=15,
                exit_code=0,
                files_analysed=1,
            )
            s.add(ex)
            s.flush()
            if has_finding:
                f = Finding(
                    execution_id=ex.id,
                    scanner_id=sc.id,
                    rule_id=f"NEW-{sc.name}",
                    mapped_class="injection",
                    file=".github/workflows/ci.yml",
                    line_start=3,
                    line_end=4,
                    message=msg,
                    raw={},
                )
                s.add(f)
                s.flush()
                new_fids.append(f.id)

        s.commit()
        return {
            "exp_old": exp_old.id,
            "exp_new": exp_new.id,
            "sc1": sc1.name,
            "sc2": sc2.name,
            "old_fids": old_fids,
            "new_fids": new_fids,
        }


def test_pbc01_part_b_metrics_default_and_explicit_experiment_selection(
    admin_engine, app_engine, clean_tables, tmp_path: Path
) -> None:
    # Empty Part B DB must not crash
    with Session(app_engine) as s:
        empty_m = compute_part_b_metrics(s)
        assert empty_m["experiment_id"] is None
        assert empty_m["corpus_overview"]["eligible_workflows"] == 0

    seeded = _seed_part_b_multi_exp(admin_engine, tmp_path)
    app = create_app()
    app.state.db_engine = app_engine
    client = TestClient(app)

    # Default overview must select latest Part B benchmark experiment (exp_new), no double-counting
    r_def = client.get("/api/v1/corpus/overview")
    assert r_def.status_code == 200
    d_def = r_def.json()
    assert d_def["experiment_id"] == seeded["exp_new"]
    assert d_def["corpus_overview"]["eligible_workflows"] == 2
    assert d_def["scanners"][seeded["sc1"]]["attempted"] == 2
    assert d_def["scanners"][seeded["sc1"]]["finding_count"] == 2
    assert d_def["scanners"][seeded["sc2"]]["attempted"] == 2
    assert d_def["scanners"][seeded["sc2"]]["finding_count"] == 1
    assert sum(v["finding_count"] for v in d_def["scanners"].values()) == 3

    # Explicit historical experiment selection works
    r_old = client.get(f"/api/v1/corpus/overview?experiment_id={seeded['exp_old']}")
    assert r_old.status_code == 200
    d_old = r_old.json()
    assert d_old["experiment_id"] == seeded["exp_old"]
    assert d_old["scanners"][seeded["sc1"]]["attempted"] == 1
    assert sum(v["finding_count"] for v in d_old["scanners"].values()) == 2

    # Non-existent experiment_id returns 0 attempted cleanly
    r_missing = client.get("/api/v1/corpus/overview?experiment_id=999999")
    assert r_missing.status_code == 200
    assert r_missing.json()["scanners"][seeded["sc1"]]["attempted"] == 0


def test_pbc02_narrative_replicates_and_part_b_scope(
    admin_engine, app_engine, clean_tables, tmp_path: Path, monkeypatch
) -> None:
    seeded = _seed_part_b_multi_exp(admin_engine, tmp_path)
    monkeypatch.setenv("GAMUT_AI_PROVIDER", "ollama")
    monkeypatch.setenv("GAMUT_AI_MODEL", "qwen2.5:7b-instruct")
    monkeypatch.setenv("GAMUT_AI_RATE_LIMIT_PER_MIN", "30")
    ai_svc.get_rate_limiter().reset()

    captured_prompts: list[str] = []

    class FakeProvider:
        def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0):
            captured_prompts.append(user_prompt)
            # Return a number that is NOT in metrics to test number_check rejection
            if "invented" in system_prompt or len(captured_prompts) == 2:
                return AiGenerationResult(
                    text="Experiment saw 98765 findings.",
                    provider="ollama",
                    model="qwen2.5:7b-instruct",
                    model_version="v1",
                )
            return AiGenerationResult(
                text=f"Experiment {seeded['exp_new']} scanned 2 workflows with 3 total findings.",
                provider="ollama",
                model="qwen2.5:7b-instruct",
                model_version="v1",
            )

    monkeypatch.setattr("gamut.api.ai.get_ai_provider", lambda cfg=None: FakeProvider())

    app = create_app()
    app.state.db_engine = app_engine
    client = TestClient(app)

    # Part B narrative must scope to exp_new (2 workflows, not 3 or 1058)
    r_pb = client.post("/api/v1/ai/narrative", json={"scope": "part_b"})
    assert r_pb.status_code == 200
    body = r_pb.json()
    assert body["evidence_refs"]["experiment_id"] == seeded["exp_new"]
    assert body["number_check"]["passed"] is True
    assert json.loads(captured_prompts[0].split("Metrics JSON:\n", 1)[1])["experiment_id"] == seeded["exp_new"]

    # Unsupported invented number is rejected (422)
    r_bad = client.post("/api/v1/ai/narrative", json={"scope": "part_b"})
    assert r_bad.status_code == 422


def test_pbc03_cluster_findings_identity_dedup_and_isolation(
    admin_engine, app_engine, clean_tables, tmp_path: Path, monkeypatch
) -> None:
    seeded = _seed_part_b_multi_exp(admin_engine, tmp_path)
    monkeypatch.setenv("GAMUT_AI_PROVIDER", "ollama")
    monkeypatch.setenv("GAMUT_AI_MODEL", "qwen2.5:7b-instruct")
    monkeypatch.setenv("GAMUT_AI_RATE_LIMIT_PER_MIN", "30")
    ai_svc.get_rate_limiter().reset()

    new_fids: list[int] = seeded["new_fids"]  # 3 findings
    old_fids: list[int] = seeded["old_fids"]  # 2 findings

    class FakeClusterProvider:
        mode = "normal"

        def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0):
            if self.mode == "malformed":
                return AiGenerationResult(
                    text="not json {{{",
                    provider="ollama",
                    model="qwen2.5:7b-instruct",
                    model_version="v1",
                )
            if self.mode == "fail":
                raise AiProviderError("provider down")
            # Intentionally include: duplicate within cluster, duplicate across clusters,
            # hallucinated ID (999999), bool (True), old_fid (out of scope), and omit new_fids[2]
            payload = {
                "clusters": [
                    {
                        "cluster_name": "Cluster A",
                        "description": "First group",
                        "finding_ids": [new_fids[0], new_fids[0], 999999, True, old_fids[0]],
                    },
                    {
                        "cluster_name": "Cluster B",
                        "description": "Second group",
                        "finding_ids": [new_fids[0], new_fids[1]],
                    },
                ]
            }
            return AiGenerationResult(
                text=json.dumps(payload),
                provider="ollama",
                model="qwen2.5:7b-instruct",
                model_version="v1",
            )

    fake = FakeClusterProvider()
    monkeypatch.setattr("gamut.api.ai.get_ai_provider", lambda cfg=None: fake)

    app = create_app()
    app.state.db_engine = app_engine
    client = TestClient(app)

    r_cl = client.post("/api/v1/ai/cluster", json={"part": "B", "limit": 30})
    assert r_cl.status_code == 200
    data = r_cl.json()
    assert data["experiment_id"] == seeded["exp_new"]
    assert data["deterministic"] is False
    assert data["is_complete_partition"] is False
    assert data["unassigned_finding_ids"] == [new_fids[2]]
    assert set(int(k) for k in data["findings_by_id"].keys()) == set(new_fids)
    # Deduplicated within & across clusters, hallucinated/out-of-scope IDs removed
    assert data["clusters"][0]["finding_ids"] == [new_fids[0]]
    assert data["clusters"][1]["finding_ids"] == [new_fids[1]]

    # Secret redacted in findings_by_id and ai_call.prompt
    assert "ghp_secret" not in json.dumps(data["findings_by_id"])
    with Session(app_engine) as s:
        call = s.get(AiCall, data["call_id"])
        assert call is not None
        assert "ghp_secret" not in call.prompt
        assert s.scalar(select(func.count()).select_from(Case)) == 0
        assert s.scalar(select(func.count()).select_from(Match)) == 0
        assert s.scalar(select(func.count()).select_from(FindingLabel)) == 0

    # Part A separation: no Part A findings exist -> empty clusters, call_id=None
    r_part_a = client.post("/api/v1/ai/cluster", json={"part": "A", "limit": 30})
    assert r_part_a.status_code == 200
    assert r_part_a.json()["clusters"] == []
    assert r_part_a.json()["call_id"] is None

    # Explicit historical experiment selection works
    r_old_cl = client.post(
        "/api/v1/ai/cluster",
        json={"part": "B", "limit": 30, "experiment_id": seeded["exp_old"]},
    )
    assert r_old_cl.status_code == 200
    assert set(int(k) for k in r_old_cl.json()["findings_by_id"].keys()) == set(old_fids)

    # Malformed LLM output -> 502
    fake.mode = "malformed"
    assert client.post("/api/v1/ai/cluster", json={"part": "B", "limit": 30}).status_code == 502

    # Provider failure -> 502
    fake.mode = "fail"
    assert client.post("/api/v1/ai/cluster", json={"part": "B", "limit": 30}).status_code == 502
