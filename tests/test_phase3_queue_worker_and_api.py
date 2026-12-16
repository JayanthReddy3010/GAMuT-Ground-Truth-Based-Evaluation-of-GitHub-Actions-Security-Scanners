"""PostgreSQL 16 integration tests for Phase 3 job queue, worker, recovery, and API."""

from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from gamut.api.app import app
from gamut.cli import build_parser
from gamut.db.engine import make_session_factory
from gamut.db.models.execution import Execution, Finding
from gamut.db.models.ops import Job
from gamut.db.models.workflow import Variant, Workflow
from gamut.jobs.queue import claim_next_job, enqueue_scan_jobs
from gamut.scanners.docker_runner import DockerRunOutput
from gamut.scanners.registry import sync_scanners_to_db
from gamut.worker.runner import WorkerConfig, process_one_job

CLEAN_WF = """\
name: Clean
on: [push]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
        with:
          persist-credentials: false
"""

INJECT_WF = """\
name: Inject
on: [pull_request]
permissions:
  contents: read
jobs:
  greet:
    runs-on: ubuntu-latest
    steps:
      - run: echo "${{ github.event.pull_request.title }}"
"""


def _seed_wf_and_scanners(app_engine, tmp_path: Path, yaml_text: str = INJECT_WF) -> tuple[int, dict[str, int]]:
    wf_file = tmp_path / "ci.yml"
    wf_file.write_text(yaml_text, encoding="utf-8")
    digest = hashlib.sha256(yaml_text.encode("utf-8")).hexdigest()
    with Session(app_engine) as session:
        scanners = sync_scanners_to_db(session)
        wf = Workflow(
            part="A",
            source_repo="example/repo",
            path=".github/workflows/ci.yml",
            file_hash=digest,
            normalised_hash=digest,
            valid=True,
        )
        session.add(wf)
        session.flush()
        session.add(
            Variant(
                workflow_id=wf.id,
                kind="original",
                parent_id=None,
                content_hash=digest,
                storage_path=str(wf_file),
            )
        )
        session.commit()
        return wf.id, {name: s.id for name, s in scanners.items()}


def test_api_experiments_idempotency_and_pagination(app_engine, tmp_path: Path) -> None:
    wf_id, scanner_ids = _seed_wf_and_scanners(app_engine, tmp_path)
    app.state.db_engine = app_engine
    client = TestClient(app)

    sc_resp = client.get("/api/v1/scanners?limit=5&offset=0")
    assert sc_resp.status_code == 200
    assert sc_resp.json()["total"] == 8
    assert len(sc_resp.json()["items"]) == 5

    payload = {
        "source": "interactive",
        "workflow_ids": [wf_id],
        "case_spec": {},
        "scanner_ids": [scanner_ids["actionlint"]],
    }
    r1 = client.post("/api/v1/experiments", json=payload)
    assert r1.status_code == 202
    body1 = r1.json()
    assert len(body1["job_ids"]) == 1
    assert body1["idempotent_replay"] is False

    # Idempotent replay returns same experiment_id and job_ids
    r2 = client.post("/api/v1/experiments", json=payload)
    assert r2.status_code == 202
    assert r2.json()["experiment_id"] == body1["experiment_id"]
    assert r2.json()["job_ids"] == body1["job_ids"]
    assert r2.json()["idempotent_replay"] is True

    prog = client.get(f"/api/v1/experiments/{body1['experiment_id']}/progress")
    assert prog.status_code == 200
    assert prog.json()["total_jobs"] == 1
    assert prog.json()["job_states"] == {"queued": 1}

    jobs_resp = client.get("/api/v1/jobs?state=queued&limit=50&offset=0")
    assert jobs_resp.status_code == 200
    assert jobs_resp.json()["total"] == 1


def test_worker_execution_zero_findings_and_timeout_retry(app_engine, tmp_path: Path) -> None:
    wf_id, scanner_ids = _seed_wf_and_scanners(app_engine, tmp_path, CLEAN_WF)
    app.state.db_engine = app_engine
    client = TestClient(app)

    r = client.post(
        "/api/v1/experiments",
        json={
            "source": "interactive",
            "workflow_ids": [wf_id],
            "scanner_ids": [scanner_ids["actionlint"]],
        },
    )
    assert r.status_code == 202
    exp_id = r.json()["experiment_id"]

    # 1. Simulate timeout -> job should be re-queued (attempts=1), execution status=timed_out
    timeout_out = DockerRunOutput(
        argv=("docker", "run"),
        started_at=datetime.now(UTC),
        runtime_ms=50,
        exit_code=None,
        stdout="",
        stderr="",
        timed_out=True,
        infra_error="timeout_after_60s",
    )
    cfg = WorkerConfig(worker_id="w-test", runs_root=tmp_path / "runs", verify_digest=False)
    with patch("gamut.scanners.adapters.run_docker_scanner", return_value=timeout_out):
        assert process_one_job(app_engine, cfg) is True

    with Session(app_engine) as s:
        job = s.scalars(select(Job).where(Job.experiment_id == exp_id)).one()
        assert job.state == "queued"
        assert job.attempts == 1

    # 2. Next run succeeds with zero findings -> completed_zero_findings, job completed
    zero_out = DockerRunOutput(
        argv=("docker", "run"),
        started_at=datetime.now(UTC),
        runtime_ms=25,
        exit_code=0,
        stdout="[]",
        stderr="",
        timed_out=False,
    )
    with patch("gamut.scanners.adapters.run_docker_scanner", return_value=zero_out):
        assert process_one_job(app_engine, cfg) is True

    res_resp = client.get(f"/api/v1/experiments/{exp_id}/results")
    assert res_resp.status_code == 200
    execs = res_resp.json()["executions"]
    assert len(execs) == 1
    assert execs[0]["status"] == "completed_zero_findings"
    assert execs[0]["findings"] == []


def test_failure_injection_worker_kill_and_recovery(
    admin_engine, app_engine, tmp_path: Path
) -> None:
    """Mandatory failure-injection test: killed worker's job and execution are recovered cleanly."""
    wf_id, scanner_ids = _seed_wf_and_scanners(app_engine, tmp_path, INJECT_WF)
    app.state.db_engine = app_engine
    client = TestClient(app)

    r = client.post(
        "/api/v1/experiments",
        json={
            "source": "interactive",
            "workflow_ids": [wf_id],
            "scanner_ids": [scanner_ids["actionlint"]],
        },
    )
    exp_id = r.json()["experiment_id"]
    job_id = r.json()["job_ids"][0]

    # Simulate worker-1 claiming the job and execution, then getting killed mid-run
    with make_session_factory(app_engine).begin() as s:
        claimed = claim_next_job(s, worker_id="worker-killed")
        assert claimed is not None and claimed.id == job_id
        var_id = int(claimed.payload["variant_id"])
        sc = s.get(type(sync_scanners_to_db(s)["actionlint"]), scanner_ids["actionlint"])
        var = s.get(Variant, var_id)
        assert sc is not None and var is not None
        s.execute(
            text("SELECT public.gamut_claim_execution(:e, :s, :v, :ih, :ch, 'worker-killed', 60)"),
            {
                "e": exp_id,
                "s": sc.id,
                "v": var_id,
                "ih": var.content_hash,
                "ch": sc.config_hash,
            },
        )

    # Expire both the job updated_at and execution lease_expires_at via admin_engine
    past = datetime.now(UTC) - timedelta(seconds=600)
    with admin_engine.begin() as conn:
        conn.execute(
            text("UPDATE public.job SET updated_at = :p WHERE id = :jid"),
            {"p": past, "jid": job_id},
        )
        conn.execute(
            text("UPDATE public.execution SET lease_expires_at = :p WHERE experiment_id = :eid"),
            {"p": past, "eid": exp_id},
        )

    # Restarted worker recovers stale job, retries execution, and completes with findings
    finding_json = json.dumps([
        {
            "kind": "expression",
            "message": "untrusted input",
            "filepath": ".github/workflows/ci.yml",
            "line": 8,
        }
    ])
    ok_out = DockerRunOutput(
        argv=("docker", "run"),
        started_at=datetime.now(UTC),
        runtime_ms=30,
        exit_code=1,
        stdout=finding_json,
        stderr="",
        timed_out=False,
    )
    cfg = WorkerConfig(
        worker_id="worker-restarted",
        stale_job_seconds=60,
        runs_root=tmp_path / "runs",
        verify_digest=False,
    )
    with patch("gamut.scanners.adapters.run_docker_scanner", return_value=ok_out):
        assert process_one_job(app_engine, cfg) is True

    with Session(app_engine) as s:
        canonical_count = s.scalar(
            select(func.count())
            .select_from(Execution)
            .where(Execution.experiment_id == exp_id, Execution.is_canonical.is_(True))
        )
        assert canonical_count == 1
        findings_count = s.scalar(select(func.count()).select_from(Finding))
        assert findings_count == 1
        job = s.get(Job, job_id)
        assert job is not None and job.state == "completed"


def test_concurrent_job_claiming_skip_locked(app_engine, tmp_path: Path) -> None:
    wf_id, scanner_ids = _seed_wf_and_scanners(app_engine, tmp_path)
    with make_session_factory(app_engine).begin() as s:
        exp_id_row = enqueue_scan_jobs(
            s,
            experiment_id=None,  # type: ignore[arg-type]
            tasks=[{"workflow_id": wf_id, "scanner_id": scanner_ids["actionlint"]}],
        )
        assert len(exp_id_row) == 1

    def _claim(wid: str) -> int | None:
        with make_session_factory(app_engine).begin() as s:
            j = claim_next_job(s, worker_id=wid)
            return j.id if j else None

    with ThreadPoolExecutor(max_workers=2) as pool:
        claimed = list(pool.map(_claim, ["w1", "w2"]))
    assert len([c for c in claimed if c is not None]) == 1


def test_all_seven_statuses_persisted_distinctly_and_invalid_rejected(
    app_engine, tmp_path: Path
) -> None:
    """Verify all 7 §6.7 statuses persist distinctly via gamut_complete_execution in PostgreSQL 16."""
    import pytest

    wf_id, scanner_ids = _seed_wf_and_scanners(app_engine, tmp_path, CLEAN_WF)
    client = TestClient(app)
    app.state.db_engine = app_engine

    all_statuses = [
        ("completed_with_findings", "a" * 64),
        ("completed_zero_findings", "b" * 64),
        ("unsupported", None),
        ("skipped", None),
        ("failed", None),
        ("timed_out", None),
        ("incomplete", "c" * 64),
    ]
    scanner_list = list(scanner_ids.values())
    with make_session_factory(app_engine).begin() as s:
        var = s.scalars(select(Variant).where(Variant.workflow_id == wf_id)).one()
        var_id = var.id
        var_hash = var.content_hash

    for idx, (st, rhash) in enumerate(all_statuses):
        sid = scanner_list[idx]
        resp = client.post(
            "/api/v1/experiments",
            json={
                "source": "interactive",
                "workflow_ids": [wf_id],
                "case_spec": {"idx": idx},
                "scanner_ids": [sid],
            },
        )
        assert resp.status_code == 202
        exp_id = resp.json()["experiment_id"]
        with app_engine.begin() as conn:
            ex_id = conn.execute(
                text(
                    "SELECT public.gamut_claim_execution(:e, :s, :v, :ih, :ch, 'w-7', 60)"
                ),
                {"e": exp_id, "s": sid, "v": var_id, "ih": var_hash, "ch": "d" * 64},
            ).scalar_one()
            conn.execute(
                text(
                    "SELECT public.gamut_complete_execution("
                    ":ex, 'w-7', :st, 1, 10, 1, :rh, NULL, NULL)"
                ),
                {"ex": ex_id, "st": st, "rh": rhash},
            )
            persisted = conn.execute(
                text("SELECT status, lease_expires_at FROM public.execution WHERE id = :ex"),
                {"ex": ex_id},
            ).one()
            assert persisted == (st, None)

    # Invalid status must be rejected by gamut_complete_execution
    resp_bad = client.post(
        "/api/v1/experiments",
        json={
            "source": "interactive",
            "workflow_ids": [wf_id],
            "case_spec": {"idx": 99},
            "scanner_ids": [scanner_list[7]],
        },
    )
    exp_bad = resp_bad.json()["experiment_id"]
    with app_engine.begin() as conn:
        ex_bad = conn.execute(
            text("SELECT public.gamut_claim_execution(:e, :s, :v, :ih, :ch, 'w-7', 60)"),
            {"e": exp_bad, "s": scanner_list[7], "v": var_id, "ih": var_hash, "ch": "d" * 64},
        ).scalar_one()
    with pytest.raises(DBAPIError):
        with app_engine.begin() as conn:
            conn.execute(
                text(
                    "SELECT public.gamut_complete_execution("
                    ":ex, 'w-7', 'bogus_status', 1, 10, 1, NULL)"
                ),
                {"ex": ex_bad},
            )


def test_worker_persists_incomplete_status_distinctly(app_engine, tmp_path: Path) -> None:
    wf_id, scanner_ids = _seed_wf_and_scanners(app_engine, tmp_path, CLEAN_WF)
    app.state.db_engine = app_engine
    client = TestClient(app)

    r = client.post(
        "/api/v1/experiments",
        json={
            "source": "interactive",
            "workflow_ids": [wf_id],
            "scanner_ids": [scanner_ids["scharf"]],
        },
    )
    exp_id = r.json()["experiment_id"]
    incomplete_out = DockerRunOutput(
        argv=("docker", "run"),
        started_at=datetime.now(UTC),
        runtime_ms=15,
        exit_code=1,
        stdout='{"status":"incomplete","complete":false,"findings":[]}',
        stderr="",
        timed_out=False,
    )
    cfg = WorkerConfig(worker_id="w-inc", runs_root=tmp_path / "runs", verify_digest=False)
    with patch("gamut.scanners.adapters.run_docker_scanner", return_value=incomplete_out):
        assert process_one_job(app_engine, cfg) is True

    with Session(app_engine) as s:
        ex = s.scalars(select(Execution).where(Execution.experiment_id == exp_id)).one()
        assert ex.status == "incomplete"
        assert ex.lease_expires_at is None
        job = s.scalars(select(Job).where(Job.experiment_id == exp_id)).one()
        assert job.state == "completed"


def test_cli_parser_subcommands_present() -> None:
    parser = build_parser()
    for cmd in ("sync-scanners", "jobs", "executions"):
        args = parser.parse_args([cmd])
        assert args.command == cmd
    ev_args = parser.parse_args(["evidence", "a" * 64])
    assert ev_args.command == "evidence"


def test_cross_phase_0_to_3_end_to_end_pipeline(app_engine, tmp_path: Path) -> None:
    """Section 8 cross-phase integration: mutate -> validate -> persist -> enqueue -> worker (real Docker) -> evidence & findings."""
    from gamut.db.models.scanner import Capability, RuleMapping
    from gamut.mutate.engine import generate_mutation
    from gamut.mutate.ground_truth import persist_ground_truth_case
    from gamut.mutate.registry import discover_targets
    from gamut.runs.evidence import verify_evidence_hash
    from gamut.validate.validators import validate_mutation_artifact

    # Phase 2: target discovery, mutation, independent validation, and DB persistence
    base_wf = (
        "name: Base PR\non:\n  pull_request:\n    branches: [main]\n"
        "permissions:\n  contents: read\njobs:\n  greet:\n    runs-on: ubuntu-latest\n"
        "    steps:\n      - run: echo \"hello\"\n"
    )
    targets = discover_targets(base_wf, "I1")
    artifact = generate_mutation(base_wf, "I1", targets[0].target_path)
    report = validate_mutation_artifact(artifact)
    assert report.valid is True

    with make_session_factory(app_engine).begin() as s:
        scanners = sync_scanners_to_db(s)
        assert s.scalar(select(func.count()).select_from(Capability)) == 40
        assert s.scalar(select(func.count()).select_from(RuleMapping)) > 0
        persisted = persist_ground_truth_case(
            s,
            artifact=artifact,
            report=report,
            part="A",
            source_repo="example/repo",
            cases_root=tmp_path / "cases",
        )
        actionlint_id = scanners["actionlint"].id
        wf_id = persisted.workflow_id
        mutant_var_id = persisted.mutant_variant_id

    # Phase 3: enqueue experiment via API, run worker with real actionlint Docker image
    app.state.db_engine = app_engine
    client = TestClient(app)
    resp = client.post(
        "/api/v1/experiments",
        json={
            "source": "interactive",
            "workflow_ids": [wf_id],
            "case_spec": {"variant_ids": [mutant_var_id]},
            "scanner_ids": [actionlint_id],
        },
    )
    assert resp.status_code == 202
    exp_id = resp.json()["experiment_id"]

    runs_root = tmp_path / "runs"
    cfg = WorkerConfig(worker_id="w-e2e", runs_root=runs_root, verify_digest=True)
    assert process_one_job(app_engine, cfg) is True

    with Session(app_engine) as s:
        ex = s.scalars(select(Execution).where(Execution.experiment_id == exp_id)).one()
        assert ex.status == "completed_with_findings"
        assert ex.raw_output_hash is not None
        assert verify_evidence_hash(runs_root / ex.raw_output_hash, ex.raw_output_hash) is True
        findings = s.scalars(select(Finding).where(Finding.execution_id == ex.id)).all()
        assert any(f.mapped_class == "injection" for f in findings)


def _assert_gamut_test(session: Session) -> None:
    db_name = session.execute(text("SELECT current_database()")).scalar_one()
    assert db_name == "gamut_test", f"Refusing non-test database: {db_name!r}"


def _seed_two_experiments(app_engine, tmp_path: Path) -> tuple[int, int, int, int]:
    wf_id, scanner_ids = _seed_wf_and_scanners(app_engine, tmp_path)
    app.state.db_engine = app_engine
    client = TestClient(app)
    sid = scanner_ids["actionlint"]

    r_a = client.post(
        "/api/v1/experiments",
        json={"source": "interactive", "workflow_ids": [wf_id], "case_spec": {}, "scanner_ids": [sid]},
    )
    assert r_a.status_code == 202
    exp_a = r_a.json()["experiment_id"]

    # Second experiment with different case_spec to get a distinct experiment ID
    r_b = client.post(
        "/api/v1/experiments",
        json={
            "source": "interactive",
            "workflow_ids": [wf_id],
            "case_spec": {"note": "exp_b"},
            "scanner_ids": [sid],
        },
    )
    assert r_b.status_code == 202
    exp_b = r_b.json()["experiment_id"]
    assert exp_a != exp_b

    with Session(app_engine) as s:
        _assert_gamut_test(s)
        j_a = s.scalars(select(Job).where(Job.experiment_id == exp_a).order_by(Job.id)).first()
        j_b = s.scalars(select(Job).where(Job.experiment_id == exp_b).order_by(Job.id)).first()
        assert j_a is not None and j_b is not None
        # Ensure A is strictly older than B
        j_a.created_at = datetime.now(UTC) - timedelta(minutes=10)
        j_b.created_at = datetime.now(UTC) - timedelta(minutes=1)
        s.commit()
        return exp_a, exp_b, j_a.id, j_b.id


def test_claim_next_job_global_fifo_and_experiment_isolation(app_engine, tmp_path: Path) -> None:
    """Tests 1-3: Global FIFO preserved when experiment_id=None; isolated when experiment_id is set."""
    exp_a, exp_b, j_a_id, j_b_id = _seed_two_experiments(app_engine, tmp_path)

    with Session(app_engine) as s:
        _assert_gamut_test(s)
        # Test 2: Claiming with experiment_id=exp_b skips older exp_a job
        claimed_b = claim_next_job(s, worker_id="w-iso", experiment_id=exp_b)
        assert claimed_b is not None and claimed_b.id == j_b_id
        assert claimed_b.experiment_id == exp_b

        # Test 3: Empty experiment queue returns None without claiming exp_a
        claimed_empty = claim_next_job(s, worker_id="w-iso", experiment_id=999999)
        assert claimed_empty is None

        # Test 1: Global FIFO (experiment_id=None) still claims oldest queued job (exp_a)
        claimed_global = claim_next_job(s, worker_id="w-global")
        assert claimed_global is not None and claimed_global.id == j_a_id
        s.commit()


def test_cli_worker_experiment_id_parsing_and_validation() -> None:
    """Tests 4-5: Valid --experiment-id propagation and invalid ID rejection."""
    import pytest

    from gamut.cli import main

    parser = build_parser()
    args = parser.parse_args(["worker", "--experiment-id", "9", "--worker-id", "w9", "--once"])
    assert args.experiment_id == 9
    assert args.worker_id == "w9"
    assert args.once is True

    args_default = parser.parse_args(["worker", "--once"])
    assert args_default.experiment_id is None

    for bad in ("0", "-5", "abc"):
        with pytest.raises(SystemExit) as exc_info:
            parser.parse_args(["worker", "--experiment-id", bad])
        assert exc_info.value.code == 2

    captured_cfg: list[WorkerConfig] = []

    def _fake_process(engine, cfg: WorkerConfig) -> bool:
        captured_cfg.append(cfg)
        return False

    with (
        patch("gamut.cli.create_app_engine", return_value=app.state.db_engine)
        if getattr(app.state, "db_engine", None) is not None
        else patch("gamut.cli.create_app_engine")
    ):
        with patch("gamut.cli.process_one_job", side_effect=_fake_process):
            rc = main(["worker", "--experiment-id", "9", "--worker-id", "exp9-exec", "--once"])
            assert rc == 0
    assert len(captured_cfg) == 1
    assert captured_cfg[0].experiment_id == 9
    assert captured_cfg[0].worker_id == "exp9-exec"


def test_worker_once_and_retry_isolation(app_engine, tmp_path: Path) -> None:
    """Tests 6-7: worker --experiment-id --once & retry never claim jobs from another experiment."""
    exp_a, exp_b, j_a_id, j_b_id = _seed_two_experiments(app_engine, tmp_path)
    runs_root = tmp_path / "runs"
    cfg_b = WorkerConfig(
        worker_id="w-exp-b",
        runs_root=runs_root,
        verify_digest=False,
        max_attempts=2,
        experiment_id=exp_b,
    )

    fake_timeout = DockerRunOutput(
        argv=["docker", "run"],
        exit_code=None,
        stdout="",
        stderr="timed out",
        runtime_ms=100,
        started_at=datetime.now(UTC),
        timed_out=True,
        infra_error=None,
    )
    with patch("gamut.scanners.adapters.run_docker_scanner", return_value=fake_timeout):
        # Attempt 1 on exp_b: times out and requeues exp_b
        assert process_one_job(app_engine, cfg_b) is True
        with Session(app_engine) as s:
            _assert_gamut_test(s)
            jb = s.get(Job, j_b_id)
            ja = s.get(Job, j_a_id)
            assert jb is not None and jb.state == "queued" and jb.attempts == 1
            assert ja is not None and ja.state == "queued" and ja.attempts == 0

        # Attempt 2 on exp_b: hits max_attempts=2 and marks exp_b failed
        assert process_one_job(app_engine, cfg_b) is True
        # Subsequent call with experiment_id=exp_b must return False and NEVER touch exp_a
        assert process_one_job(app_engine, cfg_b) is False

    with Session(app_engine) as s:
        _assert_gamut_test(s)
        jb = s.get(Job, j_b_id)
        ja = s.get(Job, j_a_id)
        assert jb is not None and jb.state == "failed" and jb.attempts == 2
        assert ja is not None and ja.state == "queued" and ja.attempts == 0
