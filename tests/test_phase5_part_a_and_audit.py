"""Phase 5 tests: licensing, Part A selection/generation, bundle forwarding, and human audit."""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.engine import Engine

from gamut.api.app import create_app
from gamut.api.deps import get_db
from gamut.audit.service import (
    adjudicate_audit_case,
    build_stratified_audit_sample,
    get_audit_summary,
    get_blinded_audit_queue,
    submit_audit_label,
)
from gamut.db.engine import make_session_factory
from gamut.db.models.workflow import Case, Variant, Workflow
from gamut.jobs.queue import enqueue_scan_jobs, recover_stale_jobs
from gamut.part_a.benchmark import (
    create_or_get_benchmark_experiment,
    enqueue_missing_part_a_jobs,
    format_progress_snapshot,
    run_part_a_benchmark_and_eval,
    verify_frozen_capability_and_lock,
)
from gamut.part_a.pipeline import run_part_a_generation
from gamut.part_a.provenance import (
    evaluate_repository_license,
    normalized_yaml_hash,
    raw_yaml_hash,
)
from gamut.part_a.selection import select_part_a_bases
from gamut.scanners.models import AdapterResult
from gamut.scanners.registry import sync_scanners_to_db
from gamut.worker.runner import WorkerConfig, process_one_job, run_worker_loop


def _sample_real_candidates() -> list[dict]:
    base_yaml = """name: Sample CI
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
      - name: Test
        run: echo "ok"
"""
    # Near-duplicate with comment and reordered keys
    dup_yaml = """# comment that should normalize away
permissions:
  contents: read
on:
  pull_request:
    branches: [main]
name: Sample CI
jobs:
  test:
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
      - run: echo "ok"
        name: Test
    runs-on: ubuntu-latest
"""
    unresolved_yaml = """name: Local Ref
on: [push]
jobs:
  local:
    uses: ./.github/workflows/reusable.yml
"""
    return [
        {
            "repo": "org/mit-repo",
            "workflow_file": ".github/workflows/ci.yml",
            "spdx_license": "MIT",
            "commit_sha": "a" * 40,
            "archetype": "simple_ci",
            "content": base_yaml,
        },
        {
            "repo": "org/apache-dup",
            "workflow_file": ".github/workflows/ci.yml",
            "spdx_license": "Apache-2.0",
            "commit_sha": "b" * 40,
            "archetype": "simple_ci",
            "content": dup_yaml,
        },
        {
            "repo": "org/gpl-repo",
            "workflow_file": ".github/workflows/ci.yml",
            "spdx_license": "GPL-3.0",
            "commit_sha": "c" * 40,
            "archetype": "simple_ci",
            "content": base_yaml,
        },
        {
            "repo": "org/unverified-repo",
            "workflow_file": ".github/workflows/ci.yml",
            "spdx_license": "NOASSERTION",
            "commit_sha": "d" * 40,
            "archetype": "simple_ci",
            "content": base_yaml,
        },
        {
            "repo": "org/bsd-unresolved",
            "workflow_file": ".github/workflows/local.yml",
            "spdx_license": "BSD-3-Clause",
            "commit_sha": "e" * 40,
            "archetype": "reusable_workflow",
            "content": unresolved_yaml,
        },
    ]


def test_license_evaluation_and_dedup() -> None:
    assert evaluate_repository_license("org/a", "MIT").eligible is True
    assert evaluate_repository_license("org/a", "Apache-2.0").eligible is True
    assert evaluate_repository_license("org/a", "BSD-3-Clause").eligible is True
    assert evaluate_repository_license("org/a", "GPL-3.0").eligible is False
    assert evaluate_repository_license("org/a", "NOASSERTION").eligible is False
    assert evaluate_repository_license("org/a", None).eligible is False

    cands = _sample_real_candidates()
    assert raw_yaml_hash(cands[0]["content"]) != raw_yaml_hash(cands[1]["content"])
    assert normalized_yaml_hash(cands[0]["content"]) == normalized_yaml_hash(cands[1]["content"])

    sel1 = select_part_a_bases(cands, include_synthetic=True, seed=42)
    sel2 = select_part_a_bases(cands, include_synthetic=True, seed=42)
    assert [s.provenance.original_hash for s in sel1.selected] == [
        s.provenance.original_hash for s in sel2.selected
    ]
    assert sel1.duplicate_count == 1
    reasons = {ex.source_repo: ex.exclusion_reason for ex in sel1.excluded}
    assert reasons["org/apache-dup"] == "duplicate_normalised_yaml"
    assert reasons["org/gpl-repo"] == "non_permissive_license:GPL-3.0"
    assert reasons["org/unverified-repo"] == "unverified_or_missing_license:NOASSERTION"
    assert reasons["org/bsd-unresolved"].startswith("ineligible_unresolved_dependency")


def test_capability_and_lock_verification() -> None:
    res = verify_frozen_capability_and_lock()
    assert res.ok is True, f"Errors: {res.errors}"
    assert len(res.scanners) == 8


def test_part_a_generation_idempotency_and_audit_flow(
    app_engine: Engine, admin_engine: Engine, tmp_path: Path
) -> None:
    factory = make_session_factory(app_engine)
    sel = select_part_a_bases(_sample_real_candidates()[:1], include_synthetic=True, seed=42)
    cases_dir = tmp_path / "cases"
    manifest_file = tmp_path / "part_a_manifest.json"

    with factory.begin() as session:
        s1 = run_part_a_generation(
            session,
            sel,
            max_cases_per_base=4,
            cases_root=cases_dir,
            manifest_path=manifest_file,
        )
        assert s1.accepted_cases > 0
        assert (cases_dir / "README.md").is_file()
        assert manifest_file.is_file()
        assert len(s1.cases_by_class) == 5

    # Re-running must be strictly idempotent (no duplicate workflows or cases)
    with factory.begin() as session:
        s2 = run_part_a_generation(
            session,
            sel,
            max_cases_per_base=4,
            cases_root=cases_dir,
            manifest_path=manifest_file,
        )
        assert s2.accepted_cases == s1.accepted_cases
        wf_count = session.scalar(select(func.count()).select_from(Workflow))
        case_count = session.scalar(select(func.count()).select_from(Case))
        assert wf_count == s1.total_bases
        assert case_count == s1.accepted_cases

    # Human audit sample, blinding, completion lock, and R3 adjudication
    sample_path = tmp_path / "audit_sample.json"
    with factory.begin() as session:
        sample = build_stratified_audit_sample(
            session, sample_size=4, seed=42, output_path=sample_path
        )
        assert sample["actual_sample_size"] == 4
        case_ids = sample["case_ids"]

        q_r1 = get_blinded_audit_queue(session, reviewer="R1", sample_path=sample_path)
        assert q_r1["total_cases"] == 4
        item0 = q_r1["items"][0]
        assert "scanner_id" not in item0
        assert "findings" not in item0
        assert "R2" not in json.dumps(item0)

        # Submit R1 for all 4, R2 for only 3 -> completion lock MUST remain active
        for cid in case_ids:
            submit_audit_label(
                session,
                case_id=cid,
                reviewer="R1",
                realistic="yes",
                weakness_present="yes",
                twin_clean="yes",
            )
        for cid in case_ids[:3]:
            submit_audit_label(
                session,
                case_id=cid,
                reviewer="R2",
                realistic="yes",
                weakness_present="yes",
                twin_clean="yes",
            )
        locked = get_audit_summary(session, sample_path=sample_path)
        assert locked["completion_lock_active"] is True
        assert locked["status"] == "pending_human_review"
        assert locked["questions"] == {}

        # Complete R2 on 4th case with a disagreement -> kappa unlocks
        submit_audit_label(
            session,
            case_id=case_ids[3],
            reviewer="R2",
            realistic="no",
            weakness_present="yes",
            twin_clean="yes",
        )
        # Re-submit R1 edit -> revision increments without overwriting rev 1
        edit_row = submit_audit_label(
            session,
            case_id=case_ids[0],
            reviewer="R1",
            realistic="yes",
            weakness_present="yes",
            twin_clean="yes",
            notes="revised note",
        )
        assert edit_row.revision == 2

        unlocked = get_audit_summary(session, sample_path=sample_path)
        assert unlocked["completion_lock_active"] is False
        assert unlocked["status"] == "completed"
        assert unlocked["completed_paired_cases"] == 4
        assert unlocked["disagreement_cases"] == 1
        assert "realistic" in unlocked["questions"]

        # R3 adjudicates disagreed case as 'no' -> moved to needs_review
        adj = adjudicate_audit_case(
            session,
            case_id=case_ids[3],
            adjudicated_by="R3",
            final_realistic="no",
            final_weakness_present="yes",
            final_twin_clean="yes",
            reason="Contrived context in synthetic test",
            admin_engine=admin_engine,
        )
        assert adj["excluded_from_primary_metrics"] is True
        assert adj["case_review_status"] == "needs_review"

    # Verify FastAPI audit endpoints
    app = create_app()

    def _override_db():
        with factory() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        resp = client.get("/api/v1/audit/queue?reviewer=R1")
        # Default audit sample path may exist in repo or not; test summary error shape if missing
        assert resp.status_code in (200, 404)


def test_worker_forwards_bundle_sibling_files(
    app_engine: Engine, admin_engine: Engine, tmp_path: Path
) -> None:
    factory = make_session_factory(app_engine)
    wf_dir = tmp_path / "bundle_case"
    wf_dir.mkdir(parents=True)
    primary = wf_dir / "mutant.yml"
    primary.write_text("name: Bundle\non: [push]\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: ./actions/helper\n", encoding="utf-8")
    bundle_dir = wf_dir / "bundle" / "actions" / "helper"
    bundle_dir.mkdir(parents=True)
    (bundle_dir / "action.yml").write_text("name: Helper\nruns:\n  using: composite\n  steps: []\n", encoding="utf-8")

    with factory.begin() as session:
        scanners = sync_scanners_to_db(session)
        poutine_id = scanners["poutine"].id
        wf = Workflow(
            part="A",
            source_repo="org/bundle-test",
            path=".github/workflows/ci.yml",
            file_hash="a" * 64,
            normalised_hash="b" * 64,
            valid=True,
        )
        session.add(wf)
        session.flush()
        var = Variant(
            workflow_id=wf.id,
            kind="mutant",
            storage_path=str(primary),
            content_hash="c" * 64,
            bundle_hash="d" * 64,
        )
        session.add(var)
        session.flush()

        with admin_engine.begin() as conn:
            exp_id = int(
                conn.execute(
                    __import__("sqlalchemy").text(
                        "INSERT INTO experiment (source, manifest, manifest_hash) "
                        "VALUES ('interactive', '{}'::jsonb, :mh) RETURNING id"
                    ),
                    {"mh": "e" * 64},
                ).scalar_one()
            )
        enqueue_scan_jobs(
            session,
            experiment_id=exp_id,
            tasks=[{"experiment_id": exp_id, "scanner_id": poutine_id, "variant_id": var.id}],
        )

    captured_files: list[int] = []

    def _fake_adapter(*, scanner_name, workspace, config, verify_digest=True):
        captured_files.append(workspace.files_count)
        assert (workspace.root / "actions" / "helper" / "action.yml").is_file()
        return AdapterResult(
            scanner_name=scanner_name,
            scanner_version="1.1.6",
            image_digest="sha256:" + "0" * 64,
            adapter_version="1.0.0",
            config_hash="0" * 64,
            argv=("poutine",),
            env={},
            mounts=(),
            timeout_seconds=60,
            cpus="1.0",
            memory="1g",
            network="none",
            output_format="json",
            input_hash=workspace.input_hash,
            started_at=datetime.now(UTC),
            runtime_ms=10,
            exit_code=0,
            files_analysed=workspace.files_count,
            status="completed_zero_findings",
            stdout="[]",
            stderr="",
            machine_output="[]",
        )

    with patch("gamut.worker.runner.run_scanner_adapter", side_effect=_fake_adapter):
        processed = process_one_job(
            app_engine, WorkerConfig(worker_id="test-bundle-worker", runs_root=tmp_path / "runs")
        )
    assert processed is True
    assert captured_files == [2]


def test_graceful_shutdown_recovery_logging_and_idempotency(
    app_engine: Engine, admin_engine: Engine, tmp_path: Path
) -> None:
    factory = make_session_factory(app_engine)
    sel = select_part_a_bases(_sample_real_candidates()[:1], include_synthetic=False, seed=42)
    cases_dir = tmp_path / "cases"
    manifest_file = tmp_path / "manifest.json"

    with factory.begin() as session:
        summary = run_part_a_generation(
            session,
            sel,
            max_cases_per_base=1,
            cases_root=cases_dir,
            manifest_path=manifest_file,
        )
        assert summary.accepted_cases == 1
        scanners = sync_scanners_to_db(session)
        scanner_ids = [s.id for s in scanners.values()]
        case_row = session.scalars(select(Case)).first()
        assert case_row is not None
        exp = create_or_get_benchmark_experiment(
            session,
            admin_engine=admin_engine,
            name="test-recovery-exp",
            case_ids=[case_row.id],
            workflow_ids=[case_row.workflow_id],
            scanner_ids=scanner_ids,
        )
        queued = enqueue_missing_part_a_jobs(
            session,
            experiment_id=exp.id,
            case_ids=[case_row.id],
            scanner_ids=scanner_ids,
        )
        assert queued == 24
        # Re-enqueuing while queued must add 0 duplicates
        assert (
            enqueue_missing_part_a_jobs(
                session,
                experiment_id=exp.id,
                case_ids=[case_row.id],
                scanner_ids=scanner_ids,
            )
            == 0
        )

    # Simulate graceful stop after 1 job
    stop_event = threading.Event()
    calls = 0

    def _adapter_stop_after_one(*, scanner_name, workspace, config, verify_digest=True):
        nonlocal calls
        calls += 1
        stop_event.set()
        if calls == 1:
            return AdapterResult(
                scanner_name=scanner_name,
                scanner_version="1.0.0",
                image_digest="sha256:" + "0" * 64,
                adapter_version="1.0.0",
                config_hash="0" * 64,
                argv=(scanner_name,),
                env={},
                mounts=(),
                timeout_seconds=60,
                cpus="1.0",
                memory="1g",
                network="none",
                output_format="json",
                input_hash=workspace.input_hash,
                started_at=datetime.now(UTC),
                runtime_ms=5,
                exit_code=0,
                files_analysed=workspace.files_count,
                status="completed_zero_findings",
                stdout="[]",
                stderr="",
                machine_output="[]",
            )
        return AdapterResult(
            scanner_name=scanner_name,
            scanner_version="1.0.0",
            image_digest="sha256:" + "0" * 64,
            adapter_version="1.0.0",
            config_hash="0" * 64,
            argv=(scanner_name,),
            env={},
            mounts=(),
            timeout_seconds=60,
            cpus="1.0",
            memory="1g",
            network="none",
            output_format="json",
            input_hash=workspace.input_hash,
            started_at=datetime.now(UTC),
            runtime_ms=10,
            exit_code=-1,
            files_analysed=0,
            status="timed_out",
            stdout="",
            stderr="timeout",
            machine_output=None,
            error="timeout",
        )

    with patch("gamut.worker.runner.run_scanner_adapter", side_effect=_adapter_stop_after_one):
        processed = run_worker_loop(
            app_engine,
            WorkerConfig(worker_id="graceful-w1", runs_root=tmp_path / "runs"),
            stop_when_empty=True,
            stop_event=stop_event,
        )
    assert processed == 1

    # Progress snapshot reflects 1 completed / 24 total
    line, snap = format_progress_snapshot(app_engine, experiment_id=exp.id, workers=1)
    assert snap["completed"] == 1
    assert snap["queued"] == 23
    assert "progress=1/24" in line

    # Simulate an abandoned running job and recover it
    with admin_engine.begin() as conn:
        conn.execute(
            __import__("sqlalchemy").text(
                "UPDATE job SET state = 'running', locked_by = 'dead-w' "
                "WHERE id = (SELECT id FROM job WHERE state = 'queued' ORDER BY id LIMIT 1)"
            )
        )
    with factory.begin() as session:
        rec = recover_stale_jobs(session, stale_after_seconds=0, max_attempts=3)
        assert rec == 1

    # Complete remaining 23 jobs via run_part_a_benchmark_and_eval with log file
    log_path = tmp_path / "bench.log"
    results_dir = tmp_path / "results"
    with patch("gamut.worker.runner.run_scanner_adapter", side_effect=_adapter_stop_after_one):
        res = run_part_a_benchmark_and_eval(
            factory,
            app_engine=app_engine,
            admin_engine=admin_engine,
            experiment_name="test-recovery-exp",
            workers=1,
            results_dir=results_dir,
            log_file=log_path,
            progress_interval_seconds=0.5,
            verify_digest=False,
        )
    assert res["status"] == "completed"
    assert log_path.is_file()
    assert "progress=" in log_path.read_text(encoding="utf-8")
    assert (results_dir / "part_a_metrics.json").is_file()
    assert (results_dir / "part_a_execution_summary.json").is_file()


def test_manifest_scope_isolation_in_benchmark_matching_and_metrics(
    app_engine: Engine, admin_engine: Engine, tmp_path: Path
) -> None:
    from sqlalchemy import text as sa_text

    from gamut.db.models.execution import Match
    from gamut.match.persistence import run_matching_for_experiment
    from gamut.metrics.service import compute_benchmark_metrics

    factory = make_session_factory(app_engine)
    cands = _sample_real_candidates()[:1]
    sel = select_part_a_bases(cands, include_synthetic=True, seed=42)
    cases_dir = tmp_path / "cases"
    manifest_file = tmp_path / "part_a_manifest.json"

    with factory.begin() as session:
        run_part_a_generation(
            session,
            sel,
            max_cases_per_base=1,
            cases_root=cases_dir,
            manifest_path=manifest_file,
        )
        all_cases = list(session.scalars(select(Case).order_by(Case.id.asc())).all())
        assert len(all_cases) >= 2

    # Restrict authoritative manifest to ONLY the first case; leave others 'accepted' in DB
    manifest_data = json.loads(manifest_file.read_text(encoding="utf-8"))
    kept_case = all_cases[0]
    manifest_data["cases"] = [c for c in manifest_data["cases"] if int(c["case_id"]) == kept_case.id]
    manifest_file.write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")

    # Seed an experiment containing ALL cases in exp.manifest, then run scoped benchmark/eval
    with factory.begin() as session:
        scanners = sync_scanners_to_db(session)
        scanner_ids = [s.id for s in scanners.values()]
        exp = create_or_get_benchmark_experiment(
            session,
            admin_engine=admin_engine,
            name="test-scope-exp",
            case_ids=[c.id for c in all_cases],
            workflow_ids=sorted({c.workflow_id for c in all_cases}),
            scanner_ids=scanner_ids,
        )
        non_manifest_case = all_cases[1]
        exp_id = exp.id
        first_scanner_id = scanner_ids[0]

    with admin_engine.begin() as conn:
        conn.execute(
            sa_text(
                "INSERT INTO execution "
                "(experiment_id, scanner_id, variant_id, attempt_number, is_canonical, "
                "status, input_hash, config_hash, raw_output_hash, runtime_ms, files_analysed) "
                "VALUES (:eid, :sid, :vid, 1, true, 'completed_zero_findings', "
                "'0', '0', '0', 10, 1)"
            ),
            {
                "eid": exp_id,
                "sid": first_scanner_id,
                "vid": non_manifest_case.mutant_variant_id,
            },
        )

    def _zero_adapter(*, scanner_name, workspace, config, verify_digest=True):
        return AdapterResult(
            scanner_name=scanner_name,
            scanner_version="1.0.0",
            image_digest="sha256:" + "0" * 64,
            adapter_version="1.0.0",
            config_hash="0" * 64,
            argv=(scanner_name,),
            env={},
            mounts=(),
            timeout_seconds=60,
            cpus="1.0",
            memory="1g",
            network="none",
            output_format="json",
            input_hash=workspace.input_hash,
            started_at=datetime.now(UTC),
            runtime_ms=5,
            exit_code=0,
            files_analysed=workspace.files_count,
            status="completed_zero_findings",
            stdout="[]",
            stderr="",
            machine_output="[]",
        )

    results_dir = tmp_path / "results"
    log_path = tmp_path / "scope.log"
    with patch("gamut.worker.runner.run_scanner_adapter", side_effect=_zero_adapter):
        res = run_part_a_benchmark_and_eval(
            factory,
            app_engine=app_engine,
            admin_engine=admin_engine,
            experiment_name="test-scope-exp",
            workers=1,
            manifest_path=manifest_file,
            results_dir=results_dir,
            log_file=log_path,
            verify_digest=False,
        )

    assert res["status"] == "completed"
    # Only 1 manifest case * 3 variants * 8 scanners = 24 jobs (NOT the other cases)
    assert res["newly_queued"] == 24
    assert res["exec_summary"]["total_canonical_executions"] == 24

    metrics = json.loads((results_dir / "part_a_metrics.json").read_text(encoding="utf-8"))
    overlap_metrics = metrics["metrics_by_tolerance"]["overlap"]
    assert overlap_metrics["execution"]["attempted"] == 24
    # No Match rows exist for the non-manifest accepted case, and rerunning matching is idempotent
    with factory.begin() as session:
        matched_cids = set(session.scalars(select(Match.case_id)).all())
        assert matched_cids == {kept_case.id}
        before_count = session.scalar(select(func.count()).select_from(Match))
        run_matching_for_experiment(
            session, experiment_id=res["experiment_id"], allowed_case_ids=[kept_case.id]
        )
        after_count = session.scalar(select(func.count()).select_from(Match))
        assert after_count == before_count
        # Direct metrics call with case_ids excludes non-manifest case
        direct = compute_benchmark_metrics(session, case_ids=[kept_case.id])
        assert direct["execution"]["attempted"] == 24
        # Historical case row still preserved in DB
        assert session.get(Case, non_manifest_case.id) is not None


def test_file_path_preservation_and_separate_corrected_experiment(
    app_engine: Engine, admin_engine: Engine, tmp_path: Path
) -> None:
    from gamut.match.matcher import evaluate_match
    from gamut.match.models import ALLOWED_TOLERANCES, CaseGroundTruth, FindingRecord
    from gamut.scanners.adapters import _scanner_invocation
    from gamut.scanners.registry import DEFAULT_SEMGREP_RULES_DIR, load_scanners_lock
    from gamut.scanners.workspace import prepare_workspace

    wf_yaml = "name: CI\non: [push]\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ok\n"
    ws_file = prepare_workspace(
        workflow_yaml=wf_yaml,
        input_shape="file",
        primary_rel_path=".github/workflows/deploy.yml",
        base_tmp_dir=tmp_path,
    )
    try:
        assert ws_file.is_repo is False
        assert ws_file.files_count == 1
        assert ws_file.primary_rel_path == ".github/workflows/deploy.yml"
        assert ws_file.primary_host_path == ws_file.root / ".github/workflows/deploy.yml"
        assert ws_file.primary_host_path.is_file()

        specs = load_scanners_lock()
        for sc_name in ("zizmor", "semgrep", "actionlint", "gitleaks", "octoscan"):
            _mounts, argv = _scanner_invocation(specs[sc_name], ws_file, DEFAULT_SEMGREP_RULES_DIR)
            assert "/work/.github/workflows/deploy.yml" in argv
    finally:
        ws_file.cleanup()

    ws_repo = prepare_workspace(
        workflow_yaml=wf_yaml,
        input_shape="repo",
        primary_rel_path=".github/workflows/deploy.yml",
        base_tmp_dir=tmp_path,
    )
    try:
        assert ws_repo.is_repo is True
        assert ws_repo.primary_rel_path == ".github/workflows/deploy.yml"
        assert (ws_repo.root / ".git").is_dir()
    finally:
        ws_repo.cleanup()

    # Matching accepts full relative path across all 4 tolerances, rejects basename-only & unrelated files
    gt = CaseGroundTruth(
        case_id=1,
        workflow_id=1,
        weakness_class="injection",
        expected_file=".github/workflows/deploy.yml",
        line_start=7,
        line_end=7,
        step_line_start=6,
        step_line_end=7,
    )
    for tol in ALLOWED_TOLERANCES:
        ok_dec = evaluate_match(
            case=gt,
            scanner_id=1,
            capability_level="yes",
            tolerance=tol,
            mutant_exec_id=1,
            mutant_status="completed_with_findings",
            mutant_findings=[
                FindingRecord(1, "rule", "injection", ".github/workflows/deploy.yml", 7, 7, "msg")
            ],
            hardened_exec_id=2,
            hardened_status="completed_zero_findings",
            hardened_findings=[],
            twin_exec_id=3,
            twin_status="completed_zero_findings",
            twin_findings=[],
        )
        assert ok_dec.outcome == "correct_detection"

        for bad_path in ("deploy.yml", ".github/workflows/other.yml"):
            bad_dec = evaluate_match(
                case=gt,
                scanner_id=1,
                capability_level="yes",
                tolerance=tol,
                mutant_exec_id=1,
                mutant_status="completed_with_findings",
                mutant_findings=[
                    FindingRecord(1, "rule", "injection", bad_path, 7, 7, "msg")
                ],
                hardened_exec_id=2,
                hardened_status="completed_zero_findings",
                hardened_findings=[],
                twin_exec_id=3,
                twin_status="completed_zero_findings",
                twin_findings=[],
            )
            assert bad_dec.outcome == "related_non_matching"

    # Separate corrected experiment preserves baseline experiment intact
    factory = make_session_factory(app_engine)
    sel = select_part_a_bases(_sample_real_candidates()[:1], include_synthetic=False, seed=42)
    manifest_file = tmp_path / "manifest.json"
    with factory.begin() as session:
        run_part_a_generation(
            session, sel, max_cases_per_base=1, cases_root=tmp_path / "cases", manifest_path=manifest_file
        )

    def _zero_adapter(*, scanner_name, workspace, config, verify_digest=True):
        return AdapterResult(
            scanner_name=scanner_name,
            scanner_version="1.0.0",
            image_digest="sha256:" + "0" * 64,
            adapter_version="1.0.0",
            config_hash="0" * 64,
            argv=(scanner_name,),
            env={},
            mounts=(),
            timeout_seconds=60,
            cpus="1.0",
            memory="1g",
            network="none",
            output_format="json",
            input_hash=workspace.input_hash,
            started_at=datetime.now(UTC),
            runtime_ms=5,
            exit_code=0,
            files_analysed=workspace.files_count,
            status="completed_zero_findings",
            stdout="[]",
            stderr="",
            machine_output="[]",
        )

    res_dir = tmp_path / "results"
    with patch("gamut.worker.runner.run_scanner_adapter", side_effect=_zero_adapter):
        r1 = run_part_a_benchmark_and_eval(
            factory,
            app_engine=app_engine,
            admin_engine=admin_engine,
            experiment_name="baseline-v1",
            workers=1,
            manifest_path=manifest_file,
            results_dir=res_dir,
            log_file=tmp_path / "b1.log",
            verify_digest=False,
        )
        r2 = run_part_a_benchmark_and_eval(
            factory,
            app_engine=app_engine,
            admin_engine=admin_engine,
            experiment_name="corrected-v2",
            workers=1,
            manifest_path=manifest_file,
            scanner_names=["zizmor", "semgrep"],
            output_suffix="_corrected",
            results_dir=res_dir,
            log_file=tmp_path / "b2.log",
            verify_digest=False,
        )
    assert r1["experiment_id"] != r2["experiment_id"]
    assert r2["newly_queued"] == 6  # 1 case * 3 variants * 2 scanners
    assert (res_dir / "part_a_metrics.json").is_file()
    assert (res_dir / "part_a_metrics_corrected.json").is_file()


def test_metrics_evaluability_and_api_experiment_isolation(
    app_engine: Engine, admin_engine: Engine, tmp_path: Path
) -> None:
    from sqlalchemy import text as sa_text

    from gamut.match.models import ALLOWED_TOLERANCES
    from gamut.metrics.service import compute_benchmark_metrics

    factory = make_session_factory(app_engine)
    sel = select_part_a_bases(_sample_real_candidates()[:1], include_synthetic=False, seed=42)
    manifest_file = tmp_path / "manifest.json"
    with factory.begin() as session:
        run_part_a_generation(
            session, sel, max_cases_per_base=1, cases_root=tmp_path / "cases", manifest_path=manifest_file
        )
        scanners = sync_scanners_to_db(session)
        all_sids = [s.id for s in scanners.values()]
        subset_names = ["zizmor", "semgrep"]
        subset_sids = [scanners[n].id for n in subset_names]
        inter_exp_id = None

    with admin_engine.begin() as conn:
        inter_exp_id = int(
            conn.execute(
                sa_text(
                    "INSERT INTO experiment (source, manifest, manifest_hash) "
                    "VALUES ('interactive', '{}'::jsonb, :mh) RETURNING id"
                ),
                {"mh": "f" * 64},
            ).scalar_one()
        )

    def _zero_adapter(*, scanner_name, workspace, config, verify_digest=True):
        return AdapterResult(
            scanner_name=scanner_name,
            scanner_version="1.0.0",
            image_digest="sha256:" + "0" * 64,
            adapter_version="1.0.0",
            config_hash="0" * 64,
            argv=(scanner_name,),
            env={},
            mounts=(),
            timeout_seconds=60,
            cpus="1.0",
            memory="1g",
            network="none",
            output_format="json",
            input_hash=workspace.input_hash,
            started_at=datetime.now(UTC),
            runtime_ms=5,
            exit_code=0,
            files_analysed=workspace.files_count,
            status="completed_zero_findings",
            stdout="[]",
            stderr="",
            machine_output="[]",
        )

    res_dir = tmp_path / "results"
    with patch("gamut.worker.runner.run_scanner_adapter", side_effect=_zero_adapter):
        r1 = run_part_a_benchmark_and_eval(
            factory,
            app_engine=app_engine,
            admin_engine=admin_engine,
            experiment_name="iso-exp-1",
            workers=1,
            manifest_path=manifest_file,
            results_dir=res_dir,
            log_file=tmp_path / "e1.log",
            verify_digest=False,
        )
        r2 = run_part_a_benchmark_and_eval(
            factory,
            app_engine=app_engine,
            admin_engine=admin_engine,
            experiment_name="iso-exp-2",
            workers=1,
            manifest_path=manifest_file,
            scanner_names=subset_names,
            output_suffix="_corrected",
            results_dir=res_dir,
            log_file=tmp_path / "e2.log",
            verify_digest=False,
        )

    # Unexecuted scanners must NOT appear as evaluable=True 0/0 in Experiment 2 metrics
    with factory.begin() as session:
        m2 = compute_benchmark_metrics(session, experiment_id=r2["experiment_id"], tolerance="overlap")
        recall_scanners = {row["scanner_name"] for row in m2["recall"]}
        assert recall_scanners == set(subset_names)
        assert len(m2["unexecuted_scanners"]) == len(all_sids) - len(subset_sids)
        assert all(u["status"] == "not_run" for u in m2["unexecuted_scanners"])
        assert m2["execution"]["attempted"] == 6

    app = create_app()

    def _override_db():
        with factory() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        # Omitted experiment_id when 2 benchmark experiments exist -> 400 ambiguous
        amb = client.get("/api/v1/metrics/benchmark")
        assert amb.status_code == 400
        assert amb.json()["error"]["code"] == "ambiguous_benchmark_experiment"

        # Explicit exp1 vs exp2 isolation across all tolerances
        for tol in ALLOWED_TOLERANCES:
            resp1 = client.get(f"/api/v1/metrics/benchmark?experiment_id={r1['experiment_id']}&tolerance={tol}")
            resp2 = client.get(f"/api/v1/metrics/benchmark?experiment_id={r2['experiment_id']}&tolerance={tol}")
            assert resp1.status_code == 200
            assert resp2.status_code == 200
            assert resp1.json()["execution"]["attempted"] == 24
            assert resp2.json()["execution"]["attempted"] == 6
            assert {r["scanner_name"] for r in resp2.json()["recall"]} == set(subset_names)

        # Scanner not in exp2 returns empty recall & 0 attempted (no exp1 leakage)
        excluded_sid = scanners["poutine"].id
        excl = client.get(
            f"/api/v1/metrics/benchmark?experiment_id={r2['experiment_id']}&scanner_id={excluded_sid}"
        )
        assert excl.status_code == 200
        assert excl.json()["recall"] == []
        assert excl.json()["execution"]["attempted"] == 0

        # Unknown and invalid-source experiments
        assert client.get("/api/v1/metrics/benchmark?experiment_id=999999").status_code == 404
        assert client.get(f"/api/v1/metrics/benchmark?experiment_id={inter_exp_id}").status_code == 400


def test_permission_predicates_comprehensive() -> None:
    from gamut.validate.predicates import evaluate_semantic_predicate

    # 1. Workflow-level write-all
    wf_write_all = "name: P1\non: [push]\npermissions: write-all\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ok\n"
    assert evaluate_semantic_predicate(wf_write_all, "P1", "permissions")[0] is True
    # Missing job permissions inherits workflow write-all
    assert evaluate_semantic_predicate(wf_write_all, "P2", "jobs.b")[0] is True

    # 2. Workflow-level read-all & job override
    wf_read_all = "name: P\non: [push]\npermissions: read-all\njobs:\n  b:\n    runs-on: ubuntu-latest\n    permissions:\n      contents: write\n    steps:\n      - run: echo ok\n"
    assert evaluate_semantic_predicate(wf_read_all, "P1", "permissions")[0] is False
    assert evaluate_semantic_predicate(wf_read_all, "P2", "jobs.b")[0] is True

    # 3. Empty job-level permissions {} overrides workflow write-all -> safe
    wf_empty_override = "name: P\non: [push]\npermissions: write-all\njobs:\n  b:\n    runs-on: ubuntu-latest\n    permissions: {}\n    steps:\n      - run: echo ok\n"
    assert evaluate_semantic_predicate(wf_empty_override, "P2", "jobs.b")[0] is False
    assert evaluate_semantic_predicate(wf_empty_override, "P3", "jobs.b")[0] is False

    # 4. Individual high-risk write scopes & least privilege
    wf_high = "name: P3\non: [push]\npermissions:\n  contents: read\njobs:\n  b:\n    runs-on: ubuntu-latest\n    permissions:\n      id-token: write\n    steps:\n      - run: echo ok\n"
    assert evaluate_semantic_predicate(wf_high, "P3", "jobs.b")[0] is True
    assert evaluate_semantic_predicate(wf_high, "P2", "jobs.b")[0] is False
