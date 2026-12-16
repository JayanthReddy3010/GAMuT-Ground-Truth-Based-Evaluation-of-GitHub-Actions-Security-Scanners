"""Phase 8 Interactive Lab & Secure Workflow Upload tests (strictly isolated to gamut_test)."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from gamut.api import experiments as exp_mod
from gamut.api import uploads as uploads_mod
from gamut.api.app import create_app
from gamut.db.models import Case, Execution, Experiment, Finding, Variant, Workflow
from gamut.part_a.provenance import normalized_yaml_hash, raw_yaml_hash
from gamut.scanners.docker_runner import build_docker_argv
from gamut.scanners.models import ExecutionConfig, ScannerSpec
from gamut.scanners.registry import sync_scanners_to_db
from gamut.validate.schema import MAX_WORKFLOW_BYTES

SAFE_WF_YAML = """\
name: Sample PR Check
on:
  pull_request_target:
    types: [opened, synchronize]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
      - name: Print ok
        run: echo "ok"
"""


def test_phase8_lab_workflow_preview_custom_edit_export_and_promote(
    admin_engine, app_engine, clean_tables, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(exp_mod, "LAB_DATA_ROOT", tmp_path / "lab_data")

    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"
        sync_scanners_to_db(s)

        wf_path = tmp_path / "orig.yml"
        wf_path.write_text(SAFE_WF_YAML, encoding="utf-8")
        wf = Workflow(
            part="B",
            source_repo="acme/ci-repo",
            path=".github/workflows/pr.yml",
            commit_sha="a" * 40,
            licence="MIT",
            file_hash=raw_yaml_hash(SAFE_WF_YAML),
            normalised_hash=normalized_yaml_hash(SAFE_WF_YAML),
            valid=True,
            eligibility={
                "triggers": ["pull_request_target"],
                "job_count": 1,
                "classes": ["injection"],
            },
            categories={"triggers": ["pull_request_target"], "job_count": 1},
            archetype="pr_ci",
            dataset_id="test-p8",
        )
        s.add(wf)
        s.flush()
        v_orig = Variant(
            workflow_id=wf.id,
            kind="original",
            content_hash=raw_yaml_hash(SAFE_WF_YAML),
            storage_path=str(wf_path),
        )
        s.add(v_orig)
        s.commit()
        wf_id = wf.id

    app = create_app()
    app.state.db_engine = app_engine
    client = TestClient(app)

    # 1. Server-side workflow filtering and pagination
    r_wf = client.get(
        "/api/v1/workflows?org=acme&trigger=pull_request_target&size=small&limit=10&offset=0"
    )
    assert r_wf.status_code == 200
    assert r_wf.json()["total"] == 1
    assert r_wf.json()["items"][0]["id"] == wf_id

    r_det = client.get(f"/api/v1/workflows/{wf_id}")
    assert r_det.status_code == 200
    assert r_det.json()["source_repo"] == "acme/ci-repo"

    r_cnt = client.get(f"/api/v1/workflows/{wf_id}/content?variant=original")
    assert r_cnt.status_code == 200
    assert "pull_request_target" in r_cnt.json()["content"]

    # 2. Operator catalogue + target discovery
    r_ops = client.get(f"/api/v1/operators?workflow_id={wf_id}")
    assert r_ops.status_code == 200
    ops = r_ops.json()["items"]
    assert len(ops) == 14
    ineligible = [o for o in ops if not o["eligible"]]
    assert all(o["ineligible_reason"] for o in ineligible)

    r_tgt = client.post(
        "/api/v1/mutations/targets", json={"workflow_id": wf_id, "operator_id": "I1"}
    )
    assert r_tgt.status_code == 200
    targets = r_tgt.json()["targets"]
    assert len(targets) >= 1
    target_path = targets[0]["target_path"]

    # 3. Preview purity (must write 0 Case/Variant/Experiment rows)
    r_prev = client.post(
        "/api/v1/mutations/preview",
        json={"workflow_id": wf_id, "operator_id": "I1", "target": target_path},
    )
    assert r_prev.status_code == 200
    assert "diff_hardened_to_mutant" in r_prev.json()
    with Session(admin_engine) as s:
        assert s.scalar(select(func.count(Case.id))) == 0
        assert s.scalar(select(func.count(Variant.id))) == 1
        assert s.scalar(select(func.count(Experiment.id))) == 0

    # 4. Custom edit validation & exclusion from benchmark metrics
    r_val = client.post(
        "/api/v1/mutations/validate",
        json={
            "content": SAFE_WF_YAML,
            "expected_class": "injection",
            "expected_region": "jobs.build.steps[1].run",
        },
    )
    assert r_val.status_code == 200
    assert r_val.json()["ground_truth_status"] == "custom_unvalidated_ground_truth"

    r_sc = client.get("/api/v1/scanners")
    assert r_sc.status_code == 200
    sc_id = r_sc.json()["items"][0]["id"]

    r_cexp = client.post(
        "/api/v1/experiments",
        json={
            "source": "interactive",
            "workflow_ids": [wf_id],
            "scanner_ids": [sc_id],
            "case_spec": {
                "custom_edit": {
                    "content": SAFE_WF_YAML,
                    "expected_class": "injection",
                    "expected_region": "jobs.build.steps[1].run",
                }
            },
        },
    )
    assert r_cexp.status_code == 202
    custom_exp_id = r_cexp.json()["experiment_id"]
    assert client.post(f"/api/v1/experiments/{custom_exp_id}/promote").status_code == 409

    # Benchmark metrics must exclude interactive experiments
    r_bm = client.get("/api/v1/metrics/benchmark?tolerance=overlap")
    assert r_bm.status_code == 200
    assert r_bm.json()["experiment_id"] is None

    # 5. Operator-generated interactive experiment -> 202, progress, raw, export, promote
    r_exp = client.post(
        "/api/v1/experiments",
        json={
            "source": "interactive",
            "workflow_ids": [wf_id],
            "scanner_ids": [sc_id],
            "case_spec": {"operator_id": "I1", "target": target_path},
        },
    )
    assert r_exp.status_code == 202
    exp_id = r_exp.json()["experiment_id"]
    assert len(r_exp.json()["job_ids"]) == 3  # hardened, mutant, twin

    # Add one canonical execution + finding to verify /results, /raw, and /export
    with Session(admin_engine) as s:
        v_mut = s.scalars(
            select(Variant).where(Variant.workflow_id == wf_id, Variant.kind == "mutant")
        ).first()
        assert v_mut is not None
        ex = Execution(
            experiment_id=exp_id,
            scanner_id=sc_id,
            variant_id=v_mut.id,
            is_canonical=True,
            input_hash="a" * 64,
            config_hash="b" * 64,
            status="completed_with_findings",
            exit_code=0,
            runtime_ms=45,
            files_analysed=1,
            raw_output_hash="c" * 64,
        )
        s.add(ex)
        s.flush()
        f = Finding(
            execution_id=ex.id,
            scanner_id=sc_id,
            rule_id="test-rule",
            mapped_class="injection",
            file=".github/workflows/pr.yml",
            line_start=12,
            line_end=13,
            severity="high",
            message="Simulated finding",
            raw={"rule": "test-rule"},
        )
        s.add(f)
        s.commit()
        exec_id = ex.id

    assert client.get(f"/api/v1/experiments/{exp_id}/progress").status_code == 200
    r_res = client.get(f"/api/v1/experiments/{exp_id}/results")
    assert r_res.status_code == 200
    assert len(r_res.json()["executions"]) == 1

    r_raw = client.get(f"/api/v1/executions/{exec_id}/raw")
    assert r_raw.status_code == 200
    assert r_raw.json()["raw_output_hash"] == "c" * 64

    r_ej = client.get(f"/api/v1/experiments/{exp_id}/export?format=json")
    assert r_ej.status_code == 200
    ej = r_ej.json()
    assert ej["experiment"]["id"] == exp_id
    assert ej["experiment"]["idempotency_hash"] == ej["experiment"]["manifest_hash"]
    assert len(ej["reproducibility_manifest_hash"]) == 64
    ej2 = client.get(f"/api/v1/experiments/{exp_id}/export?format=json").json()
    assert ej["reproducibility_manifest_hash"] == ej2["reproducibility_manifest_hash"]
    r_ec = client.get(f"/api/v1/experiments/{exp_id}/export?format=csv")
    assert r_ec.status_code == 200
    assert "raw_output_hash" in r_ec.text

    # Atomic promotion & DB audit record + duplicate rejection + PUBLIC privilege check
    r_prom = client.post(f"/api/v1/experiments/{exp_id}/promote")
    assert r_prom.status_code == 200
    assert r_prom.json()["promoted"] is True
    assert isinstance(r_prom.json()["audit_id"], int)
    assert client.post(f"/api/v1/experiments/{exp_id}/promote").status_code == 409

    with Session(admin_engine) as s:
        audit_cnt = s.execute(
            text("SELECT COUNT(*) FROM public.promotion_audit_log WHERE experiment_id = :eid"),
            {"eid": exp_id},
        ).scalar_one()
        assert audit_cnt == 1
        pub_del = s.execute(
            text(
                "SELECT has_function_privilege('public', 'public.gamut_delete_upload_workflow(bigint)', 'execute')"
            )
        ).scalar_one()
        pub_prom = s.execute(
            text(
                "SELECT has_function_privilege('public', 'public.gamut_promote_interactive_case(bigint,bigint,text,text)', 'execute')"
            )
        ).scalar_one()
        assert pub_del is False
        assert pub_prom is False


def test_phase8_upload_sandbox_security_and_retention(
    admin_engine, app_engine, clean_tables, tmp_path: Path, monkeypatch, caplog
) -> None:
    monkeypatch.setattr(uploads_mod, "UPLOAD_ROOT", tmp_path / "uploads")

    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"
        sync_scanners_to_db(s)
        s.commit()

    app = create_app()
    app.state.db_engine = app_engine
    client = TestClient(app)

    # 1. Oversize rejection (413)
    big_payload = b"name: big\n" + b"#" * (MAX_WORKFLOW_BYTES + 10)
    r_big = client.post("/api/v1/uploads", files={"file": ("big.yml", big_payload, "text/yaml")})
    assert r_big.status_code == 413

    # 2. Arbitrary YAML tag rejection (400)
    evil_tag = b"name: evil\non: [push]\njobs:\n  x: !!python/object/apply:os.system ['echo pwn']\n"
    r_tag = client.post("/api/v1/uploads", files={"file": ("evil.yml", evil_tag, "text/yaml")})
    assert r_tag.status_code == 400

    # 3. YAML bomb / alias-expansion limit rejection (400)
    aliases = "\n".join(f"  a{i}: *root" for i in range(70))
    bomb_yaml = (
        "name: bomb\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ok\nx-anchors:\n  root: &root 'x'\n"
        + aliases
    ).encode("utf-8")
    r_bomb = client.post("/api/v1/uploads", files={"file": ("bomb.yml", bomb_yaml, "text/yaml")})
    assert r_bomb.status_code == 400
    assert r_bomb.json()["error"]["code"] == "yaml_alias_limit_exceeded"

    # 4. Schema-invalid YAML rejection (422)
    r_inv = client.post(
        "/api/v1/uploads",
        files={"file": ("bad.yml", b"foo: bar\nbaz: 123\n", "text/yaml")},
    )
    assert r_inv.status_code == 422

    # 5. Valid upload + ensure YAML contents never appear in logs
    secret_marker = "FAKE_SECRET_MARKER_DO_NOT_LOG_98765"
    valid_bytes = SAFE_WF_YAML.replace("Sample PR Check", secret_marker).encode("utf-8")
    with caplog.at_level(logging.INFO):
        r_ok = client.post("/api/v1/uploads", files={"file": ("ci.yml", valid_bytes, "text/yaml")})
    assert r_ok.status_code == 201
    up_id = r_ok.json()["upload_id"]
    assert r_ok.json()["ground_truth_status"] == "native_scanner_findings_no_ground_truth"
    assert secret_marker not in caplog.text

    # 6. Upload experiment -> 202 and excluded from Part A benchmark metrics
    sc_id = client.get("/api/v1/scanners").json()["items"][0]["id"]
    r_uexp = client.post(
        "/api/v1/experiments",
        json={"source": "upload", "upload_id": up_id, "scanner_ids": [sc_id], "case_spec": {}},
    )
    assert r_uexp.status_code == 202
    uexp_id = r_uexp.json()["experiment_id"]
    assert client.post(f"/api/v1/experiments/{uexp_id}/promote").status_code == 409
    assert client.get("/api/v1/metrics/benchmark?tolerance=overlap").json()["experiment_id"] is None

    # 7. Delete upload + 404 on missing
    assert client.delete(f"/api/v1/uploads/{up_id}").status_code == 200
    assert client.delete(f"/api/v1/uploads/{up_id}").status_code == 404

    # 8. TTL cleanup removes expired upload
    r_ok2 = client.post(
        "/api/v1/uploads", files={"file": ("exp.yml", SAFE_WF_YAML.encode("utf-8"), "text/yaml")}
    )
    up2 = r_ok2.json()["upload_id"]
    with Session(admin_engine) as s:
        wf2 = s.get(Workflow, up2)
        assert wf2 is not None
        wf2.expires_at = datetime.now(UTC) - timedelta(hours=1)
        s.commit()
    r_cln = client.post("/api/v1/uploads/cleanup")
    assert r_cln.status_code == 200
    assert up2 in r_cln.json()["deleted_upload_ids"]


def test_phase8_docker_sandbox_isolation_flags() -> None:
    spec = ScannerSpec(
        name="zizmor",
        version="1.0.0",
        image="ghcr.io/zizmorcore/zizmor:1.0.0",
        image_digest="sha256:" + "a" * 64,
        adapter_version="1.0",
        input_shape="file",
        tier="core",
        default_invocation=("--format", "json"),
        config_hash="a" * 64,
    )
    cfg = ExecutionConfig(
        network="none",
        cpus="1.0",
        memory="1024m",
        pids_limit=128,
        timeout_seconds=60,
        read_only_root=True,
    )
    argv = build_docker_argv(
        spec=spec,
        cfg=cfg,
        mounts=("/tmp/ws:/workspace:ro",),
        scanner_args=("--format", "json", "/workspace/.github/workflows/ci.yml"),
    )
    assert "--network=none" in argv
    assert "--cap-drop=ALL" in argv
    assert "--security-opt=no-new-privileges" in argv
    assert "--read-only" in argv
    assert "--privileged" not in argv
    assert "/tmp/ws:/workspace:ro" in argv


def test_phase8_docker_timeout_container_cleanup(monkeypatch) -> None:
    import subprocess

    from gamut.scanners import docker_runner

    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        if cmd[:2] == ["docker", "run"]:
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=5, output=b"", stderr=b"hung")
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(docker_runner.subprocess, "run", fake_run)
    spec = ScannerSpec(
        name="zizmor",
        version="1.0.0",
        image="ghcr.io/zizmorcore/zizmor:1.0.0",
        image_digest="sha256:" + "a" * 64,
        adapter_version="1.0",
        input_shape="file",
        tier="core",
        default_invocation=("--format", "json"),
        config_hash="a" * 64,
    )
    cfg = ExecutionConfig(
        network="none",
        cpus="1.0",
        memory="1024m",
        pids_limit=128,
        timeout_seconds=5,
        read_only_root=True,
    )
    out = docker_runner.run_docker_scanner(
        spec=spec,
        cfg=cfg,
        mounts=("/tmp/ws:/workspace:ro",),
        scanner_args=("--format", "json", "/workspace/.github/workflows/ci.yml"),
        verify_digest=False,
    )
    assert out.timed_out is True
    assert out.infra_error == "timeout_after_5s"
    run_cmd = calls[0]
    name_idx = run_cmd.index("--name")
    cname = run_cmd[name_idx + 1]
    assert cname.startswith("gamut-scan-")
    assert ["docker", "stop", "-t", "2", cname] in calls
    assert ["docker", "rm", "-f", cname] in calls

    # Cleanup failure is surfaced in infra_error
    def fake_run_fail_rm(cmd, **kwargs):
        if cmd[:2] == ["docker", "run"]:
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=5)
        if cmd[:2] == ["docker", "rm"]:
            return subprocess.CompletedProcess(
                args=cmd, returncode=1, stdout="", stderr="rm failed"
            )
        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(docker_runner.subprocess, "run", fake_run_fail_rm)
    out2 = docker_runner.run_docker_scanner(
        spec=spec,
        cfg=cfg,
        mounts=("/tmp/ws:/workspace:ro",),
        scanner_args=("--format", "json", "/workspace/.github/workflows/ci.yml"),
        verify_digest=False,
    )
    assert out2.timed_out is True
    assert "cleanup_error:rm:rm failed" in (out2.infra_error or "")


def test_phase8_recursive_yaml_and_depth_rejection(
    admin_engine, app_engine, clean_tables, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(uploads_mod, "UPLOAD_ROOT", tmp_path / "uploads")
    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"

    app = create_app()
    app.state.db_engine = app_engine
    client = TestClient(app)

    # Recursive YAML alias (must return 400, never 500 RecursionError)
    rec_yaml = b"name: rec\non: [push]\njobs:\n  a: &a\n    runs-on: ubuntu-latest\n    self: *a\n"
    r_rec = client.post("/api/v1/uploads", files={"file": ("rec.yml", rec_yaml, "text/yaml")})
    assert r_rec.status_code == 400
    assert r_rec.json()["error"]["code"] == "yaml_recursive_alias_detected"

    # Excessive nesting (> 64 levels)
    deep_yaml = (
        "name: deep\non: [push]\njobs:\n  j:\n"
        + "".join("  " * (i + 2) + "k:\n" for i in range(68))
        + "  " * 70
        + "v: 1\n"
    ).encode("utf-8")
    r_deep = client.post("/api/v1/uploads", files={"file": ("deep.yml", deep_yaml, "text/yaml")})
    assert r_deep.status_code == 400
    assert r_deep.json()["error"]["code"] == "yaml_nesting_depth_exceeded"


def test_phase8_source_separation_and_sql_workflow_pagination(
    admin_engine, app_engine, clean_tables, tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(uploads_mod, "UPLOAD_ROOT", tmp_path / "uploads")
    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"
        sync_scanners_to_db(s)
        wfs = []
        for i in range(5):
            p = tmp_path / f"wf_{i}.yml"
            p.write_text(SAFE_WF_YAML, encoding="utf-8")
            wf = Workflow(
                part="B",
                source_repo=f"org{i % 2}/repo{i}",
                path=f".github/workflows/ci_{i}.yml",
                commit_sha="a" * 40,
                licence="MIT",
                file_hash=raw_yaml_hash(SAFE_WF_YAML),
                normalised_hash=normalized_yaml_hash(SAFE_WF_YAML),
                valid=True,
                eligibility={
                    "triggers": ["pull_request_target"],
                    "job_count": 1,
                    "classes": ["injection"],
                },
                categories={"triggers": ["pull_request_target"], "job_count": 1},
                archetype="pr_ci",
                dataset_id="p8-sql",
            )
            s.add(wf)
            s.flush()
            s.add(
                Variant(
                    workflow_id=wf.id,
                    kind="original",
                    content_hash=wf.file_hash,
                    storage_path=str(p),
                )
            )
            wfs.append(wf)
        s.commit()
        part_b_id = wfs[0].id

    app = create_app()
    app.state.db_engine = app_engine
    client = TestClient(app)

    # SQL pagination, limit cap, SQLi-safe query, and empty result
    assert client.get("/api/v1/workflows?limit=201").status_code == 422
    r_p1 = client.get("/api/v1/workflows?part=B&limit=2&offset=0")
    assert r_p1.status_code == 200
    assert r_p1.json()["total"] == 5
    assert len(r_p1.json()["items"]) == 2
    r_sqli = client.get("/api/v1/workflows?q='; DROP TABLE workflow; --")
    assert r_sqli.status_code == 200
    assert r_sqli.json()["total"] == 0

    # Source separation checks
    sc_id = client.get("/api/v1/scanners").json()["items"][0]["id"]
    r_up = client.post(
        "/api/v1/uploads", files={"file": ("up.yml", SAFE_WF_YAML.encode("utf-8"), "text/yaml")}
    )
    up_id = r_up.json()["upload_id"]

    # benchmark with Part B workflow -> 409
    assert (
        client.post(
            "/api/v1/experiments",
            json={
                "source": "benchmark",
                "workflow_ids": [part_b_id],
                "scanner_ids": [sc_id],
                "case_spec": {},
            },
        ).status_code
        == 409
    )
    # upload_id with source='benchmark' -> 409
    assert (
        client.post(
            "/api/v1/experiments",
            json={
                "source": "benchmark",
                "upload_id": up_id,
                "scanner_ids": [sc_id],
                "case_spec": {},
            },
        ).status_code
        == 409
    )
    # source='upload' with non-upload workflow -> 409
    assert (
        client.post(
            "/api/v1/experiments",
            json={
                "source": "upload",
                "workflow_ids": [part_b_id],
                "scanner_ids": [sc_id],
                "case_spec": {},
            },
        ).status_code
        == 409
    )
    # source='interactive' with upload workflow -> 409
    assert (
        client.post(
            "/api/v1/experiments",
            json={
                "source": "interactive",
                "workflow_ids": [up_id],
                "scanner_ids": [sc_id],
                "case_spec": {},
            },
        ).status_code
        == 409
    )


def test_phase8_lab_async_scan_single_multi_cases_errors_and_worker_lifecycle(
    admin_engine, app_engine, clean_tables, tmp_path: Path, monkeypatch
) -> None:
    """Verify Checkpoint 4.1: single/multi case_ids, invalid input, worker execution, polling & errors."""
    from gamut.db.models import Case
    from gamut.scanners.models import AdapterResult
    from gamut.worker import runner as worker_runner
    from gamut.worker.runner import WorkerConfig, process_one_job

    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"
        sync_scanners_to_db(s)
        wf_path = tmp_path / "orig.yml"
        wf_path.write_text(SAFE_WF_YAML, encoding="utf-8")
        wf1 = Workflow(
            part="B",
            source_repo="acme/ci-repo",
            path=".github/workflows/ci.yml",
            commit_sha="a" * 40,
            licence="MIT",
            file_hash=raw_yaml_hash(SAFE_WF_YAML),
            normalised_hash=normalized_yaml_hash(SAFE_WF_YAML),
            valid=True,
            eligibility={"classes": ["permissions"]},
            categories={"triggers": ["push"], "job_count": 1},
            archetype="simple_ci",
            dataset_id="test-p8-c41",
        )
        wf2 = Workflow(
            part="B",
            source_repo="acme/ci-repo2",
            path=".github/workflows/ci2.yml",
            commit_sha="b" * 40,
            licence="MIT",
            file_hash=raw_yaml_hash(SAFE_WF_YAML),
            normalised_hash=normalized_yaml_hash(SAFE_WF_YAML),
            valid=True,
            eligibility={"classes": ["permissions"]},
            categories={"triggers": ["push"], "job_count": 1},
            archetype="simple_ci",
            dataset_id="test-p8-c41",
        )
        s.add_all([wf1, wf2])
        s.flush()
        wf_id, wf2_id = wf1.id, wf2.id
        v_orig = Variant(workflow_id=wf_id, kind="original", content_hash=raw_yaml_hash(SAFE_WF_YAML), storage_path=str(wf_path))
        s.add(v_orig)
        s.flush()
        # Seed 2 cases with distinct hardened/mutant/twin variants
        c_ids: list[int] = []
        for idx in range(2):
            vh = Variant(workflow_id=wf_id, kind="hardened", parent_id=v_orig.id, content_hash=f"{idx}" * 64, storage_path=v_orig.storage_path)
            vm = Variant(workflow_id=wf_id, kind="mutant", parent_id=v_orig.id, content_hash=f"{idx + 2}" * 64, storage_path=v_orig.storage_path)
            vt = Variant(workflow_id=wf_id, kind="twin", parent_id=v_orig.id, content_hash=f"{idx + 4}" * 64, storage_path=v_orig.storage_path)
            s.add_all([vh, vm, vt])
            s.flush()
            c = Case(
                workflow_id=wf_id,
                weakness_class="permissions",
                operator_id="P1",
                target_path="permissions",
                expected_file=".github/workflows/ci.yml",
                line_start=1,
                line_end=3,
                region="permissions",
                original_value="read-all",
                mutated_value="write-all",
                explanation="test case",
                hardened_variant_id=vh.id,
                mutant_variant_id=vm.id,
                twin_variant_id=vt.id,
                validation={"valid": True, "review_status": "accepted"},
                review_status="accepted",
            )
            s.add(c)
            s.flush()
            c_ids.append(c.id)
        s.commit()

    app = create_app()
    app.state.db_engine = app_engine
    client = TestClient(app)
    sc_rows = client.get("/api/v1/scanners").json()["items"]
    sc_id = sc_rows[0]["id"]
    sc_name = sc_rows[0]["name"]

    # 1. Empty selection -> 422
    assert client.post("/api/v1/experiments", json={"source": "interactive", "workflow_ids": [], "scanner_ids": [sc_id], "case_spec": {}}).status_code == 422
    assert client.post("/api/v1/experiments", json={"source": "interactive", "workflow_ids": [wf_id], "scanner_ids": [], "case_spec": {}}).status_code == 422

    # 2. Invalid case_ids / missing case_id / operator with multiple workflows -> 422/404
    assert client.post("/api/v1/experiments", json={"source": "interactive", "workflow_ids": [], "scanner_ids": [sc_id], "case_spec": {"case_ids": ["bad"]}}).status_code == 422
    assert client.post("/api/v1/experiments", json={"source": "interactive", "workflow_ids": [], "scanner_ids": [sc_id], "case_spec": {"case_ids": [999999]}}).status_code == 404
    assert client.post("/api/v1/experiments", json={"source": "interactive", "workflow_ids": [wf_id, wf2_id], "scanner_ids": [sc_id], "case_spec": {"operator_id": "P1", "target": "permissions"}}).status_code == 422
    assert client.post("/api/v1/experiments", json={"source": "interactive", "workflow_ids": [999999], "scanner_ids": [sc_id], "case_spec": {}}).status_code == 404

    # 3. Single selected case + idempotent replay
    r_one = client.post("/api/v1/experiments", json={"source": "interactive", "workflow_ids": [wf_id], "scanner_ids": [sc_id], "case_spec": {"case_ids": [c_ids[0]]}})
    assert r_one.status_code == 202
    d_one = r_one.json()
    assert len(d_one["job_ids"]) == 3
    r_dup = client.post("/api/v1/experiments", json={"source": "interactive", "workflow_ids": [wf_id], "scanner_ids": [sc_id], "case_spec": {"case_ids": [c_ids[0]]}})
    assert r_dup.status_code == 202
    assert r_dup.json()["experiment_id"] == d_one["experiment_id"]
    assert r_dup.json()["idempotent_replay"] is True

    # Before worker runs: queued_without_worker is True
    p_before = client.get(f"/api/v1/experiments/{d_one['experiment_id']}/progress").json()
    assert p_before["queued_without_worker"] is True
    assert p_before["all_terminal"] is False

    # 4. Multiple selected cases (2 cases * 3 variants = 6 jobs)
    r_multi = client.post("/api/v1/experiments", json={"source": "interactive", "workflow_ids": [], "scanner_ids": [sc_id], "case_spec": {"case_ids": c_ids}})
    assert r_multi.status_code == 202
    d_multi = r_multi.json()
    assert len(d_multi["job_ids"]) == 6

    # 5. Worker execution: success, timeout, malformed/failed
    outcomes = iter([
        ("completed_zero_findings", 0, None, None),
        ("timed_out", -1, "timeout_after_60s", None),
        ("failed", 2, "malformed_json_output", None),
    ])

    def fake_adapter(scanner_name, workspace, config, verify_digest=True):
        st, rc, err, m_out = next(outcomes, ("completed_zero_findings", 0, None, None))
        return AdapterResult(
            scanner_name=sc_name,
            scanner_version="1.0.0",
            image_digest="sha256:" + "a" * 64,
            adapter_version="1.0",
            config_hash="b" * 64,
            argv=("scanner",),
            env={},
            mounts=(),
            timeout_seconds=60,
            cpus="1.0",
            memory="1g",
            network="none",
            output_format="json",
            input_hash=workspace.input_hash,
            started_at=datetime.now(UTC),
            runtime_ms=15,
            exit_code=rc,
            files_analysed=1,
            status=st,
            stdout="{}",
            stderr="",
            machine_output=m_out,
            error=err,
        )

    monkeypatch.setattr(worker_runner, "run_scanner_adapter", fake_adapter)
    cfg = WorkerConfig(worker_id="w-test", runs_root=tmp_path / "runs", verify_digest=False, experiment_id=d_one["experiment_id"], max_attempts=1)
    while process_one_job(admin_engine, cfg):
        pass

    p_after = client.get(f"/api/v1/experiments/{d_one['experiment_id']}/progress").json()
    assert p_after["all_terminal"] is True
    assert p_after["queued_without_worker"] is False
    assert p_after["execution_statuses"].get("completed_zero_findings") == 1
    assert p_after["execution_statuses"].get("timed_out") == 1
    assert p_after["execution_statuses"].get("failed") == 1
    assert len(p_after["job_errors"]) >= 1

    res_after = client.get(f"/api/v1/experiments/{d_one['experiment_id']}/results").json()
    assert len(res_after["executions"]) == 3

    # 6. Multi-case execution + stale-job restart/recovery without duplicate canonical executions
    from gamut.db.models import Execution, Job

    with Session(admin_engine) as s:
        multi_jobs = s.scalars(
            select(Job).where(Job.experiment_id == d_multi["experiment_id"]).order_by(Job.id)
        ).all()
        assert len(multi_jobs) == 6
        # Simulate worker crash mid-job on first job (running + stale updated_at)
        multi_jobs[0].state = "running"
        multi_jobs[0].locked_by = "crashed-worker"
        multi_jobs[0].attempts = 1
        multi_jobs[0].updated_at = datetime.now(UTC) - timedelta(minutes=10)
        s.commit()

    from gamut.worker.runner import run_worker_loop

    cfg_multi = WorkerConfig(
        worker_id="w-restarted",
        runs_root=tmp_path / "runs",
        verify_digest=False,
        experiment_id=d_multi["experiment_id"],
        stale_job_seconds=60,
        max_attempts=3,
    )
    processed_multi = run_worker_loop(admin_engine, cfg_multi, stop_when_empty=True)
    assert processed_multi == 6

    p_multi = client.get(f"/api/v1/experiments/{d_multi['experiment_id']}/progress").json()
    assert p_multi["all_terminal"] is True
    assert p_multi["job_states"] == {"completed": 6}
    res_multi = client.get(f"/api/v1/experiments/{d_multi['experiment_id']}/results").json()
    assert len(res_multi["executions"]) == 6
    with Session(admin_engine) as s:
        canon_multi = s.scalars(
            select(Execution).where(
                Execution.experiment_id == d_multi["experiment_id"],
                Execution.is_canonical.is_(True),
            )
        ).all()
        assert len(canon_multi) == 6


def test_phase8_auto_worker_lifecycle_and_e2e_execution(
    admin_engine, app_engine, tmp_path: Path, monkeypatch
) -> None:
    """Verify FastAPI lifespan starts WorkerManager, auto-claims queued jobs, and stops cleanly."""
    import time

    import gamut.worker.runner as worker_runner
    from gamut.scanners.models import AdapterResult
    from gamut.worker.manager import WorkerManager

    wf_dir = tmp_path / "wf_auto"
    wf_dir.mkdir(parents=True, exist_ok=True)
    wf_p = wf_dir / "ci.yml"
    wf_p.write_text(SAFE_WF_YAML, encoding="utf-8")

    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"
        sync_scanners_to_db(s)
        wf = Workflow(
            part="B",
            source_repo="owner/auto-worker-test",
            commit_sha="b" * 40,
            path=".github/workflows/ci.yml",
            licence="MIT",
            file_hash="1" * 64,
            normalised_hash="2" * 64,
            valid=True,
        )
        s.add(wf)
        s.flush()
        s.add(
            Variant(
                workflow_id=wf.id,
                kind="original",
                content_hash="3" * 64,
                storage_path=str(wf_p),
            )
        )
        s.commit()
        wf_id = wf.id

    def fake_adapter(scanner_name, workspace, config, verify_digest=True):
        return AdapterResult(
            scanner_name=scanner_name,
            scanner_version="1.0.0",
            image_digest="sha256:" + "a" * 64,
            adapter_version="1.0",
            config_hash="b" * 64,
            argv=("scanner",),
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
            files_analysed=1,
            status="completed_zero_findings",
            stdout="{}",
            stderr="",
            machine_output=None,
            error=None,
        )

    monkeypatch.setattr(worker_runner, "run_scanner_adapter", fake_adapter)
    monkeypatch.setenv("GAMUT_AUTO_WORKER", "1")

    app = create_app()
    app.state.db_engine = app_engine
    wm = WorkerManager(engine=app_engine, poll_interval_seconds=0.05, verify_digest=False)
    app.state.worker_manager = wm

    with TestClient(app) as client:
        st_res = client.get("/api/v1/worker/status")
        assert st_res.status_code == 200
        assert st_res.json()["enabled"] is True
        assert st_res.json()["running"] is True
        assert st_res.json()["alive"] is True
        # Idempotent start guard: never spawns a second worker thread
        assert wm.start() is False

        sc_id = client.get("/api/v1/scanners").json()["items"][0]["id"]
        r_exp = client.post(
            "/api/v1/experiments",
            json={
                "source": "interactive",
                "workflow_ids": [wf_id],
                "scanner_ids": [sc_id],
                "case_spec": {"operator_id": "P1", "target": "permissions"},
            },
        )
        assert r_exp.status_code == 202
        exp_id = r_exp.json()["experiment_id"]
        assert len(r_exp.json()["job_ids"]) == 3

        # Wait for the automatic background worker (no manual CLI command)
        deadline = time.monotonic() + 5.0
        prog = None
        while time.monotonic() < deadline:
            prog = client.get(f"/api/v1/experiments/{exp_id}/progress").json()
            if prog.get("all_terminal"):
                break
            time.sleep(0.05)

        assert prog is not None
        assert prog["all_terminal"] is True
        assert prog["queued_without_worker"] is False
        assert prog["job_states"] == {"completed": 3}
        assert prog["worker_status"]["alive"] is True

        res = client.get(f"/api/v1/experiments/{exp_id}/results").json()
        assert len(res["executions"]) == 3

        # Idempotent replay does not duplicate jobs or executions
        r_dup = client.post(
            "/api/v1/experiments",
            json={
                "source": "interactive",
                "workflow_ids": [wf_id],
                "scanner_ids": [sc_id],
                "case_spec": {"operator_id": "P1", "target": "permissions"},
            },
        )
        assert r_dup.status_code == 202
        assert r_dup.json()["idempotent_replay"] is True
        assert len(r_dup.json()["job_ids"]) == 3

    # Graceful shutdown stops the worker thread
    assert wm.is_alive() is False


def test_phase8_auto_worker_error_recovery_and_disabled_mode(
    admin_engine, app_engine, monkeypatch
) -> None:
    """Verify GAMUT_AUTO_WORKER=0 disables the worker and transient errors recover."""
    import time

    import gamut.worker.manager as wm_mod
    from gamut.worker.manager import WorkerManager

    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"

    # 1. Disabled mode via GAMUT_AUTO_WORKER=0
    monkeypatch.setenv("GAMUT_AUTO_WORKER", "0")
    app = create_app()
    app.state.db_engine = app_engine
    with TestClient(app) as client:
        st = client.get("/api/v1/worker/status").json()
        assert st["enabled"] is False
        assert st["alive"] is False

    # 2. Recoverable transient error in worker loop
    calls = {"n": 0}

    def flaky_process_one_job(_engine, _cfg):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("transient_db_glitch")
        return False

    monkeypatch.setattr(wm_mod, "process_one_job", flaky_process_one_job)
    monkeypatch.setenv("GAMUT_AUTO_WORKER", "1")
    wm = WorkerManager(engine=app_engine, poll_interval_seconds=0.05, enabled=True)
    assert wm.start() is True
    try:
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if calls["n"] >= 2 and wm.status()["consecutive_errors"] == 0:
                break
            time.sleep(0.05)
        st = wm.status()
        assert calls["n"] >= 2
        assert st["alive"] is True
        assert st["consecutive_errors"] == 0
        assert st["last_error"] is None
    finally:
        wm.stop(timeout=2.0)
    assert wm.is_alive() is False


