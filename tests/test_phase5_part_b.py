"""Phase 5 Checkpoint H — Part B unit, integration, scanner, and E2E tests (gamut_test only)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from gamut.api.app import create_app
from gamut.db.models import Job, Workflow
from gamut.part_b.batch import (
    BatchItem,
    PartBBatchResult,
    enqueue_part_b_scan,
    process_part_b_job,
    run_scanner_on_part_b_items,
    split_findings_by_workflow,
)
from gamut.part_b.corpus import (
    ingest_corpus_directory,
    parse_and_extract_workflow_metadata,
    redact_secrets,
)
from gamut.part_b.metrics import PART_B_CAPTION, compute_part_b_metrics
from gamut.part_b.sampling import (
    compute_finding_label_summary,
    generate_finding_label_sample,
)
from gamut.scanners.models import NormalisedFinding
from gamut.scanners.registry import load_scanners_lock, sync_scanners_to_db

CLEAN_WF = """\
name: Clean CI
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
      - run: echo "ok"
"""

VULN_WF = """\
name: Vuln CI
on:
  pull_request:
    branches: [main]
permissions: write-all
jobs:
  test:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        node: [18, 20]
    steps:
      - uses: actions/checkout@v4
      - run: echo "${{ github.event.pull_request.title }}"
"""

LOCAL_REF_WF = """\
name: Local Ref CI
on: [push]
jobs:
  call-local:
    uses: ./.github/workflows/reusable.yml
"""

INVALID_YAML = "name: broken\non: [push\n"


def _assert_test_db(db_session) -> None:
    cur = db_session.execute(text("SELECT current_database()")).scalar_one()
    assert cur == "gamut_test", f"Refusing test against non-test DB: {cur}"


def test_part_b_metadata_extraction_and_secret_redaction() -> None:
    meta_ok = parse_and_extract_workflow_metadata(VULN_WF)
    assert meta_ok["valid"] is True
    assert meta_ok["job_count"] == 1
    assert meta_ok["has_matrix"] is True
    assert meta_ok["triggers"] == ["pull_request"]
    assert meta_ok["eligibility"]["injection"] is True

    meta_bad = parse_and_extract_workflow_metadata(INVALID_YAML)
    assert meta_bad["valid"] is False
    assert "invalid_yaml" in meta_bad["unsupported_constructs"]

    meta_local = parse_and_extract_workflow_metadata(LOCAL_REF_WF)
    assert meta_local["has_unresolved_local_refs"] is True
    assert "./.github/workflows/reusable.yml" in meta_local["local_dependencies"]

    redacted = redact_secrets("leaked ghp_AbCdEfGhIjKlMn123456 and Bearer secretTokenValue123456")
    assert "ghp_" not in redacted
    assert "secretTokenValue123456" not in redacted
    assert "[REDACTED_GHP_TOKEN]" in redacted


def test_part_b_split_findings_by_workflow() -> None:
    f1 = NormalisedFinding(
        scanner="zizmor",
        rule_id="excessive-permissions",
        message="write-all",
        severity="high",
        file=".github/workflows/wf_101.yml",
        line_start=4,
        line_end=4,
        mapped_class="excessive_permissions",
        raw_ref="raw",
    )
    f2 = NormalisedFinding(
        scanner="semgrep",
        rule_id="pr-title-inj",
        message="inj",
        severity="high",
        file="wf_102.yml",
        line_start=10,
        line_end=10,
        mapped_class="injection",
        raw_ref="raw",
    )
    grouped = split_findings_by_workflow(
        [f1, f2], {".github/workflows/wf_101.yml": 101, "wf_102.yml": 102}
    )
    assert len(grouped[101]) == 1
    assert len(grouped[102]) == 1


def test_part_b_end_to_end_corpus_metrics_sampling_and_api(
    admin_engine, app_engine, clean_tables, tmp_path: Path
) -> None:
    with Session(admin_engine) as db_session:
        _assert_test_db(db_session)
        sync_scanners_to_db(db_session)

        corpus_dir = tmp_path / "corpus"
        (corpus_dir / "org1" / "repo1").mkdir(parents=True)
        (corpus_dir / "org2" / "repo2").mkdir(parents=True)
        (corpus_dir / "org1" / "repo1" / "clean.yml").write_text(CLEAN_WF, encoding="utf-8")
        (corpus_dir / "org1" / "repo1" / "vuln.yml").write_text(VULN_WF, encoding="utf-8")
        (corpus_dir / "org2" / "repo2" / "vuln_dup.yml").write_text(
            VULN_WF + "\n# trailing comment\n", encoding="utf-8"
        )
        (corpus_dir / "org2" / "repo2" / "local_ref.yml").write_text(LOCAL_REF_WF, encoding="utf-8")
        (corpus_dir / "org2" / "repo2" / "broken.yml").write_text(INVALID_YAML, encoding="utf-8")

        ingest = ingest_corpus_directory(
            db_session,
            corpus_dir,
            dataset_id="test-corpus-v1",
            source_metadata_map={
                "org1/repo1/clean.yml": {"source_repo": "org1/repo1", "licence": "MIT"},
                "org1/repo1/vuln.yml": {"source_repo": "org1/repo1", "licence": "MIT"},
                "org2/repo2/vuln_dup.yml": {"source_repo": "org2/repo2", "licence": "Apache-2.0"},
                "org2/repo2/local_ref.yml": {"source_repo": "org2/repo2", "licence": "MIT"},
                "org2/repo2/broken.yml": {"source_repo": "org2/repo2", "licence": "MIT"},
            },
        )
        assert ingest["total_files"] == 5
        assert ingest["unique_workflows"] == 3
        assert ingest["duplicate_workflows"] == 1
        assert ingest["invalid_workflows"] == 1
        assert ingest["unresolved_local_refs_workflows"] == 1

        enq = enqueue_part_b_scan(
            db_session,
            experiment_name="part-b-test",
            dataset_id="test-corpus-v1",
            scanner_names=["zizmor", "semgrep"],
            batch_size=10,
        )
        assert enq["workflow_count"] == 3
        assert enq["jobs_created"] == 2
        exp_id = enq["experiment_id"]

        vuln_wf = db_session.execute(
            select(Workflow).where(Workflow.path == "org1/repo1/vuln.yml")
        ).scalar_one()
        vuln_wf_id = vuln_wf.id

        def fake_scan(spec, items: list[BatchItem], out_dir: Path):
            out_dir.mkdir(parents=True, exist_ok=True)
            raw_p = out_dir / f"{spec.name}.json"
            raw_p.write_text("{}", encoding="utf-8")
            grouped: dict[int, list[NormalisedFinding]] = {}
            for it in items:
                if it.workflow_id == vuln_wf.id:
                    if spec.name == "zizmor":
                        grouped[it.workflow_id] = [
                            NormalisedFinding(
                                scanner="zizmor",
                                rule_id="excessive-permissions",
                                message="write-all",
                                severity="high",
                                file=it.expected_file,
                                line_start=5,
                                line_end=5,
                                mapped_class="excessive_permissions",
                                raw_ref=str(raw_p),
                            ),
                            NormalisedFinding(
                                scanner="zizmor",
                                rule_id="template-injection",
                                message="PR title",
                                severity="high",
                                file=it.expected_file,
                                line_start=13,
                                line_end=13,
                                mapped_class="injection",
                                raw_ref=str(raw_p),
                            ),
                        ]
                    else:
                        grouped[it.workflow_id] = [
                            NormalisedFinding(
                                scanner="semgrep",
                                rule_id="pr-title-run",
                                message="PR title",
                                severity="high",
                                file=it.expected_file,
                                line_start=13,
                                line_end=13,
                                mapped_class="injection",
                                raw_ref=str(raw_p),
                            ),
                        ]
            return (
                PartBBatchResult(
                    scanner=spec.name,
                    scanner_version=spec.version,
                    image_digest=spec.image_digest,
                    config_hash=spec.config_hash,
                    status="completed_with_findings",
                    exit_code=0,
                    runtime_ms=100 if spec.name == "zizmor" else 200,
                    files_analysed=len(items),
                    raw_output_hash="a" * 64,
                    findings=tuple(f for fl in grouped.values() for f in fl),
                    error=None,
                ),
                grouped,
                raw_p,
            )

        jobs = (
            db_session.execute(select(Job).where(Job.type == "part_b_scan").order_by(Job.id))
            .scalars()
            .all()
        )
        for jb in jobs:
            res = process_part_b_job(
                db_session, jb, raw_output_root=tmp_path / "runs", scan_fn=fake_scan
            )
            assert res["executed"] == 3

        # Idempotency / resume check: re-running completed job skips all 3 without creating duplicates
        res_again = process_part_b_job(
            db_session, jobs[0], raw_output_root=tmp_path / "runs", scan_fn=fake_scan
        )
        assert res_again["executed"] == 0
        assert res_again["skipped_existing"] == 3

        # Hand-computed Part B metrics & Jaccard verification:
        # zizmor hit {vuln_wf.id} -> 1 workflow; semgrep hit {vuln_wf.id} -> 1 workflow -> workflow Jaccard = 1/1 = 1.0
        # class pairs: zizmor={(vuln, excessive_permissions), (vuln, injection)}, semgrep={(vuln, injection)} -> class Jaccard = 1/2 = 0.5
        metrics = compute_part_b_metrics(
            db_session, experiment_id=exp_id, dataset_id="test-corpus-v1"
        )
        assert metrics["caption"] == PART_B_CAPTION
        assert metrics["scanners"]["zizmor"]["finding_count"] == 2
        assert metrics["scanners"]["semgrep"]["finding_count"] == 1
        pair = next(
            p
            for p in metrics["pairwise_workflow_jaccard"]
            if {p["scanner_a"], p["scanner_b"]} == {"zizmor", "semgrep"}
        )
        assert pair["jaccard"] == 1.0
        cpair = next(
            p
            for p in metrics["pairwise_class_jaccard"]
            if {p["scanner_a"], p["scanner_b"]} == {"zizmor", "semgrep"}
        )
        assert cpair["jaccard"] == 0.5

        # Finding-label sampling (unlabelled initially)
        samp = generate_finding_label_sample(
            db_session, experiment_id=exp_id, seed=42, target_per_scanner=30
        )
        assert samp["total_sampled"] == 3
        assert samp["human_labels_present"] is False
        summ0 = compute_finding_label_summary(db_session, sample_id=samp["sample_id"])
        assert summ0["human_labels_present"] is False
        assert summ0["by_scanner"]["zizmor"]["precision_excluding_unclear"] is None

        # Commit seeded data so app_engine TestClient sees it, then close admin session before clean_tables
        db_session.commit()

    app = create_app()
    app.state.db_engine = app_engine
    client = TestClient(app)

    r_ov = client.get(f"/api/v1/corpus/overview?experiment_id={exp_id}&dataset_id=test-corpus-v1")
    assert r_ov.status_code == 200
    assert r_ov.json()["caption"] == PART_B_CAPTION

    r_wf = client.get(
        "/api/v1/corpus/workflows?dataset_id=test-corpus-v1&dedup_status=unique&page=1&page_size=2"
    )
    assert r_wf.status_code == 200
    assert r_wf.json()["total"] == 3
    assert len(r_wf.json()["items"]) == 2

    r_det = client.get(f"/api/v1/corpus/workflows/{vuln_wf_id}")
    assert r_det.status_code == 200
    assert len(r_det.json()["native_findings"]) == 3

    r_exp = client.get(
        f"/api/v1/corpus/exports/json?experiment_id={exp_id}&dataset_id=test-corpus-v1"
    )
    assert r_exp.status_code == 200
    assert "Section 26 compliant" in r_exp.json()["export_policy"]

    r_csv = client.get(
        f"/api/v1/corpus/exports/csv?experiment_id={exp_id}&dataset_id=test-corpus-v1"
    )
    assert r_csv.status_code == 200
    assert "zizmor" in r_csv.text

    r_q = client.get(f"/api/v1/finding-labels/queue?sample_id={samp['sample_id']}&blinded=true")
    assert r_q.status_code == 200
    assert r_q.json()["total"] == 3
    assert r_q.json()["items"][0]["scanner"] is None


def test_part_b_real_zizmor_probe_batch(tmp_path: Path) -> None:
    """Run real pinned zizmor container on clean + vulnerable probes to verify batch splitting."""
    specs = load_scanners_lock()
    zizmor = specs["zizmor"]
    c_path = tmp_path / "clean.yml"
    v_path = tmp_path / "vuln.yml"
    c_path.write_text(CLEAN_WF, encoding="utf-8")
    v_path.write_text(VULN_WF, encoding="utf-8")

    items = [
        BatchItem(
            workflow_id=1,
            variant_id=1,
            input_hash="1" * 64,
            storage_path=c_path,
            expected_file=".github/workflows/clean.yml",
        ),
        BatchItem(
            workflow_id=2,
            variant_id=2,
            input_hash="2" * 64,
            storage_path=v_path,
            expected_file=".github/workflows/vuln.yml",
        ),
    ]
    res, grouped, raw_path = run_scanner_on_part_b_items(
        zizmor, items, raw_output_dir=tmp_path / "raw"
    )
    assert res.status in {"completed_with_findings", "completed_zero_findings"}
    assert raw_path.is_file()
    assert len(grouped.get(2, [])) >= 1


def test_part_b_licence_verification_and_pinned_fetch(tmp_path: Path) -> None:
    """Verify SPDX licence checks, root LICENSE verification, and commit-pinned fetch."""
    from gamut.part_b.fetch import fetch_verified_workflows, verify_repo_licence_and_commit

    sha = "a" * 40

    def fake_json(url: str) -> dict[str, Any]:
        if "org/mit-ok" in url:
            return {"license": {"spdx_id": "MIT"}, "default_branch": "main"}
        if "org/gpl-bad" in url:
            return {"license": {"spdx_id": "GPL-3.0"}, "default_branch": "main"}
        if "org/no-lic" in url:
            return {"license": None, "default_branch": "main"}
        return {"license": {"spdx_id": "NOASSERTION"}, "default_branch": "main"}

    def fake_text(url: str) -> tuple[int, str]:
        if url.endswith("/LICENSE") and "org/mit-ok" in url:
            return 200, "MIT License"
        if url.endswith("/ci.yml") and f"org/mit-ok/{sha}/" in url:
            return 200, CLEAN_WF
        raise FileNotFoundError(url)

    def fake_git(repo: str, branch: str) -> str | None:
        return sha if repo == "org/mit-ok" else None

    r_ok = verify_repo_licence_and_commit(
        "org/mit-ok", http_json_fn=fake_json, http_text_fn=fake_text, git_ls_remote_fn=fake_git
    )
    r_gpl = verify_repo_licence_and_commit(
        "org/gpl-bad", http_json_fn=fake_json, http_text_fn=fake_text, git_ls_remote_fn=fake_git
    )
    r_none = verify_repo_licence_and_commit(
        "org/no-lic", http_json_fn=fake_json, http_text_fn=fake_text, git_ls_remote_fn=fake_git
    )
    r_ambig = verify_repo_licence_and_commit(
        "org/ambig", http_json_fn=fake_json, http_text_fn=fake_text, git_ls_remote_fn=fake_git
    )

    assert r_ok.eligible is True and r_ok.commit_sha == sha and r_ok.spdx_license == "MIT"
    assert r_gpl.eligible is False and "non_permissive_license" in r_gpl.reason
    assert r_none.eligible is False and "unverified_or_missing_license" in r_none.reason
    assert r_ambig.eligible is False and "NOASSERTION" in r_ambig.reason

    csv_path = tmp_path / "catalog.csv"
    csv_path.write_text(
        "repo,workflow_file\n"
        "org/mit-ok,.github/workflows/ci.yml\n"
        "org/mit-ok,.github/workflows/missing.yml\n"
        "org/gpl-bad,.github/workflows/ci.yml\n",
        encoding="utf-8",
    )
    res = fetch_verified_workflows(
        csv_path,
        [r_ok, r_gpl, r_none, r_ambig],
        tmp_path / "out",
        http_text_fn=fake_text,
    )
    assert res["fetched_count"] == 1
    assert res["skipped_count"] == 1
    assert (tmp_path / "out" / "org/mit-ok/.github/workflows/ci.yml").is_file()


def test_part_b_scoped_queue_isolation(admin_engine: Engine) -> None:
    """Verify claim_next_part_b_job only claims type='part_b_scan' and never touches scan_variant."""
    from gamut.db.models import Experiment, Job
    from gamut.jobs.queue import claim_next_part_b_job

    with Session(admin_engine) as session:
        exp_a = Experiment(source="interactive", manifest={"x": 1}, manifest_hash="a" * 64)
        session.add(exp_a)
        session.flush()
        exp_b_id = session.execute(
            text("SELECT public.gamut_create_benchmark_experiment('{\"x\": 2}'::jsonb, :h)"),
            {"h": "b" * 64},
        ).scalar_one()

        j_lab = Job(experiment_id=exp_a.id, type="scan_variant", payload={"scanner_id": 1}, state="queued")
        j_partb = Job(experiment_id=exp_b_id, type="part_b_scan", payload={"experiment_id": exp_b_id}, state="queued")
        session.add_all([j_lab, j_partb])
        session.flush()

        claimed1 = claim_next_part_b_job(session, worker_id="partb-worker")
        assert claimed1 is not None and claimed1.id == j_partb.id
        claimed2 = claim_next_part_b_job(session, worker_id="partb-worker")
        assert claimed2 is None

        session.refresh(j_lab)
        assert j_lab.state == "queued" and j_lab.attempts == 0
        session.commit()


def test_part_b_normalise_redacts_secrets_before_db_persistence() -> None:
    from gamut.scanners.normalise import normalise_scanner_output

    fake_ghp = "ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456"
    fake_aws = "AKIA1234567890ABCDEF"
    raw = (
        f'[{{"RuleID":"github-pat","Description":"leaked {fake_ghp}","Secret":"{fake_aws}",'
        f'"File":".github/workflows/ci.yml","StartLine":4,"EndLine":4}}]'
    )
    findings = normalise_scanner_output(
        scanner_name="gitleaks",
        machine_output=raw,
        raw_ref="c" * 64,
    )
    assert len(findings) == 1
    assert fake_ghp not in findings[0].message
    assert fake_aws not in str(findings[0].raw_json)
    assert "[REDACTED_SECRET]" in findings[0].message


def test_part_b_ingestion_enforces_licence_and_is_idempotent(
    admin_engine: Engine, tmp_path: Path
) -> None:
    from gamut.db.models import Workflow
    from gamut.part_b.corpus import ingest_corpus_directory

    cdir = tmp_path / "corpus"
    (cdir / "org1/r1/.github/workflows").mkdir(parents=True)
    wf1 = cdir / "org1/r1/.github/workflows/ok.yml"
    wf1.write_text("name: OK\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n", encoding="utf-8")
    wf2 = cdir / "org1/r1/.github/workflows/unverified.yml"
    wf2.write_text("name: BadLic\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi2\n", encoding="utf-8")

    prov = {
        "org1/r1/.github/workflows/ok.yml": {
            "source_repo": "org1/r1",
            "path": ".github/workflows/ok.yml",
            "commit_sha": "a" * 40,
            "licence": "MIT",
            "license_file_ref": "LICENSE",
            "source_url": "https://github.com/org1/r1",
        },
        # unverified.yml intentionally has no licence -> must be marked valid=False
    }

    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"
        res1 = ingest_corpus_directory(s, cdir, dataset_id="test_lic", source_metadata_map=prov)
        res2 = ingest_corpus_directory(s, cdir, dataset_id="test_lic", source_metadata_map=prov)
        s.commit()
        assert len(res1["workflow_ids"]) == 2
        assert res2["workflow_ids"] == res1["workflow_ids"]
        w_ok = s.get(Workflow, res1["workflow_ids"][0])
        w_bad = s.get(Workflow, res1["workflow_ids"][1])
        assert w_ok is not None and w_ok.valid is True
        assert w_ok.categories["provenance_details"]["license_file_ref"] == "LICENSE"
        assert w_bad is not None and w_bad.valid is False
        assert w_bad.categories["dedup_status"] == "ineligible_license"


def test_part_b_repo_grouped_batching_idempotent_enqueue_and_hash_cache(
    admin_engine: Engine, tmp_path: Path
) -> None:
    from gamut.db.models import Execution, Job
    from gamut.part_b.batch import PartBBatchResult, enqueue_part_b_scan, process_part_b_job
    from gamut.part_b.corpus import ingest_corpus_directory
    from gamut.scanners.models import NormalisedFinding
    from gamut.scanners.registry import sync_scanners_to_db

    cdir = tmp_path / "corpus"
    (cdir / "org1/repoA/.github/workflows").mkdir(parents=True)
    (cdir / "org1/repoA/.github/workflows/w1.yml").write_text(
        "name: W1\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo 1\n",
        encoding="utf-8",
    )
    (cdir / "org1/repoA/.github/workflows/w2.yml").write_text(
        "name: W2\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo 2\n",
        encoding="utf-8",
    )
    prov = {
        "org1/repoA/.github/workflows/w1.yml": {"source_repo": "org1/repoA", "licence": "MIT", "commit_sha": "1" * 40},
        "org1/repoA/.github/workflows/w2.yml": {"source_repo": "org1/repoA", "licence": "MIT", "commit_sha": "1" * 40},
    }

    calls = 0

    def fake_scan(spec, items, out_dir):
        nonlocal calls
        calls += 1
        nf = NormalisedFinding(
            scanner=spec.name,
            rule_id="rule-1",
            message="m",
            severity="LOW",
            file=items[0].expected_file,
            line_start=1,
            line_end=1,
            mapped_class="injection",
            raw_ref="a" * 64,
            raw_json={},
        )
        res = PartBBatchResult(
            scanner=spec.name,
            scanner_version=spec.version,
            image_digest=spec.image_digest,
            config_hash=spec.config_hash,
            status="completed_with_findings",
            exit_code=0,
            runtime_ms=10,
            files_analysed=len(items),
            raw_output_hash="a" * 64,
            findings=(nf,),
            error=None,
        )
        return res, {items[0].workflow_id: [nf]}, tmp_path / "a.json"

    with Session(admin_engine) as s:
        sync_scanners_to_db(s)
        ingest_corpus_directory(s, cdir, dataset_id="repo_grp", source_metadata_map=prov)
        e1 = enqueue_part_b_scan(s, experiment_name="expA", dataset_id="repo_grp", scanner_names=["poutine"], batch_size=10)
        e1_dup = enqueue_part_b_scan(s, experiment_name="expA", dataset_id="repo_grp", scanner_names=["poutine"], batch_size=10)
        # Repo-grouped: 2 workflows in same source_repo -> 1 batch job; duplicate enqueue -> 0 new jobs
        assert e1["jobs_created"] == 1
        assert e1_dup["experiment_id"] == e1["experiment_id"]
        assert e1_dup["jobs_created"] == 0

        j1 = s.execute(select(Job).where(Job.experiment_id == e1["experiment_id"])).scalar_one()
        process_part_b_job(s, j1, raw_output_root=tmp_path / "runs", scan_fn=fake_scan)
        assert calls == 1

        # Second distinct experiment with same inputs reuses cached execution (0 new Docker calls)
        e2 = enqueue_part_b_scan(s, experiment_name="expB", dataset_id="repo_grp", scanner_names=["poutine"], batch_size=10)
        j2 = s.execute(select(Job).where(Job.experiment_id == e2["experiment_id"])).scalar_one()
        out2 = process_part_b_job(s, j2, raw_output_root=tmp_path / "runs", scan_fn=fake_scan)
        assert calls == 1
        assert out2["reused_cached"] == 2
        assert s.execute(select(Execution).where(Execution.experiment_id == e2["experiment_id"])).scalars().all().__len__() == 2
        s.commit()


def test_part_b_section23_endpoints_two_reviewer_kappa_and_queue_pagination(
    admin_engine: Engine, app_engine: Engine, tmp_path: Path
) -> None:
    from fastapi.testclient import TestClient

    from gamut.api.app import create_app
    from gamut.api.deps import get_db
    from gamut.db.models import Finding
    from gamut.part_b.batch import PartBBatchResult, enqueue_part_b_scan, process_part_b_job
    from gamut.part_b.corpus import ingest_corpus_directory
    from gamut.part_b.sampling import generate_finding_label_sample
    from gamut.scanners.models import NormalisedFinding
    from gamut.scanners.registry import sync_scanners_to_db

    cdir = tmp_path / "corpus"
    (cdir / "org/repo/.github/workflows").mkdir(parents=True)
    (cdir / "org/repo/.github/workflows/ci.yml").write_text(
        "name: CI\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n",
        encoding="utf-8",
    )
    prov = {"org/repo/.github/workflows/ci.yml": {"source_repo": "org/repo", "licence": "MIT", "commit_sha": "2" * 40}}

    def fake_scan(spec, items, out_dir):
        nfs = [
            NormalisedFinding(
                scanner=spec.name,
                rule_id=f"r-{i}",
                message="m",
                severity="HIGH",
                file=items[0].expected_file,
                line_start=i,
                line_end=i,
                mapped_class="injection",
                raw_ref="d" * 64,
                raw_json={},
            )
            for i in (1, 2)
        ]
        res = PartBBatchResult(
            scanner=spec.name,
            scanner_version=spec.version,
            image_digest=spec.image_digest,
            config_hash=spec.config_hash,
            status="completed_with_findings",
            exit_code=0,
            runtime_ms=15,
            files_analysed=len(items),
            raw_output_hash="d" * 64,
            findings=tuple(nfs),
            error=None,
        )
        return res, {items[0].workflow_id: nfs}, tmp_path / "d.json"

    with Session(admin_engine) as s:
        sync_scanners_to_db(s)
        ing = ingest_corpus_directory(s, cdir, dataset_id="api_test", source_metadata_map=prov)
        wf_id = ing["workflow_ids"][0]
        enq = enqueue_part_b_scan(s, experiment_name="expAPI", dataset_id="api_test", scanner_names=["zizmor"])
        from gamut.db.models import Job
        job = s.execute(select(Job).where(Job.experiment_id == enq["experiment_id"])).scalar_one()
        process_part_b_job(s, job, raw_output_root=tmp_path / "runs", scan_fn=fake_scan)
        generate_finding_label_sample(s, experiment_id=enq["experiment_id"], sample_id="s-api", seed=42, target_per_scanner=10)
        fids = [f.id for f in s.execute(select(Finding).order_by(Finding.id)).scalars().all()]
        s.commit()

    app = create_app()
    def _override_db():
        with Session(app_engine) as s:
            yield s
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)

    # §23.2 routes
    for path in (
        "/api/v1/metrics/corpus/coverage",
        "/api/v1/metrics/corpus/agreement",
        "/api/v1/metrics/corpus/runtime",
        "/api/v1/metrics/corpus/reliability",
        "/api/v1/capability",
        f"/api/v1/corpus/workflows/{wf_id}/findings",
    ):
        r = client.get(path)
        assert r.status_code == 200, f"{path} returned {r.status_code}: {r.text}"

    # Paginated & reviewer-scoped queue
    q = client.get("/api/v1/finding-labels/queue?sample_id=s-api&reviewer=R1&limit=1&offset=0").json()
    assert q["total"] == 2 and q["limit"] == 1 and len(q["items"]) == 1

    # R1 & R2 labels + duplicate 409 check + R3 adjudication + kappa
    assert client.post("/api/v1/finding-labels", json={"finding_id": fids[0], "reviewer": "R1", "label": "true_positive", "sample_id": "s-api"}).status_code == 201
    assert client.post("/api/v1/finding-labels", json={"finding_id": fids[0], "reviewer": "R1", "label": "true_positive", "sample_id": "s-api"}).status_code == 409
    assert client.post("/api/v1/finding-labels", json={"finding_id": fids[0], "reviewer": "R2", "label": "true_positive", "sample_id": "s-api"}).status_code == 201
    assert client.post("/api/v1/finding-labels", json={"finding_id": fids[1], "reviewer": "R1", "label": "false_alarm", "false_alarm_reason": "other", "sample_id": "s-api"}).status_code == 201
    assert client.post("/api/v1/finding-labels", json={"finding_id": fids[1], "reviewer": "R2", "label": "true_positive", "sample_id": "s-api"}).status_code == 201
    assert client.post("/api/v1/finding-labels/adjudicate", json={"finding_id": fids[1], "adjudicated_by": "R3", "final_label": "false_alarm", "false_alarm_reason": "other"}).status_code == 200

    summary = client.get("/api/v1/finding-labels/summary?sample_id=s-api").json()
    assert summary["two_reviewer_complete"] is True
    assert summary["disagreement_count"] == 1
    assert summary["agreement_kappa_all"] is not None
    assert "injection" in summary["by_class"]


def test_part_b_cross_repo_normalised_dup_and_concurrent_ingestion(
    admin_engine: Engine, tmp_path: Path
) -> None:
    import threading

    cdir = tmp_path / "corpus"
    (cdir / "orgA/repo1/.github/workflows").mkdir(parents=True)
    (cdir / "orgB/repo2/.github/workflows").mkdir(parents=True)
    (cdir / "orgA/repo1/.github/workflows/ci.yml").write_text(
        "name: CI\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n",
        encoding="utf-8",
    )
    # Different whitespace & comment, identical normalised YAML
    (cdir / "orgB/repo2/.github/workflows/ci.yml").write_text(
        "# comment\nname: CI\non:\n  - push\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n",
        encoding="utf-8",
    )
    prov = {
        "orgA/repo1/.github/workflows/ci.yml": {"source_repo": "orgA/repo1", "licence": "MIT", "commit_sha": "1" * 40},
        "orgB/repo2/.github/workflows/ci.yml": {"source_repo": "orgB/repo2", "licence": "Apache-2.0", "commit_sha": "2" * 40},
    }

    errors: list[Exception] = []

    def worker() -> None:
        try:
            with Session(admin_engine) as s:
                ingest_corpus_directory(s, cdir, dataset_id="concurrent_ds", source_metadata_map=prov)
                s.commit()
        except Exception as exc:
            errors.append(exc)

    t1 = threading.Thread(target=worker)
    t2 = threading.Thread(target=worker)
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    assert not errors

    with Session(admin_engine) as s:
        wfs = s.execute(select(Workflow).where(Workflow.dataset_id == "concurrent_ds").order_by(Workflow.id)).scalars().all()
        assert len(wfs) == 2  # Both provenances preserved
        assert {w.source_repo for w in wfs} == {"orgA/repo1", "orgB/repo2"}
        assert wfs[0].normalised_hash == wfs[1].normalised_hash
        assert wfs[0].duplicate_of_workflow_id is None
        assert wfs[1].duplicate_of_workflow_id == wfs[0].id


def test_part_b_worker_resumption_malformed_and_timeout_reliability(
    admin_engine: Engine, tmp_path: Path
) -> None:
    from gamut.db.models import Execution
    from gamut.scanners.registry import sync_scanners_to_db

    cdir = tmp_path / "corpus"
    (cdir / "org/repo/.github/workflows").mkdir(parents=True)
    (cdir / "org/repo/.github/workflows/ci.yml").write_text(
        "name: CI\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n",
        encoding="utf-8",
    )
    prov = {"org/repo/.github/workflows/ci.yml": {"source_repo": "org/repo", "licence": "MIT", "commit_sha": "3" * 40}}

    def scan_timed_out(spec, items, out_dir):
        res = PartBBatchResult(
            scanner=spec.name,
            scanner_version=spec.version,
            image_digest=spec.image_digest,
            config_hash=spec.config_hash,
            status="timed_out",
            exit_code=-1,
            runtime_ms=60000,
            files_analysed=len(items),
            raw_output_hash="e" * 64,
            findings=(),
            error="scanner timed out after 60s",
        )
        return res, {}, tmp_path / "t.json"

    def scan_malformed(spec, items, out_dir):
        res = PartBBatchResult(
            scanner=spec.name,
            scanner_version=spec.version,
            image_digest=spec.image_digest,
            config_hash=spec.config_hash,
            status="failed",
            exit_code=2,
            runtime_ms=25,
            files_analysed=len(items),
            raw_output_hash="f" * 64,
            findings=(),
            error="malformed json output",
        )
        return res, {}, tmp_path / "m.json"

    with Session(admin_engine) as s:
        sync_scanners_to_db(s)
        ingest_corpus_directory(s, cdir, dataset_id="rel_ds", source_metadata_map=prov)
        e_to = enqueue_part_b_scan(s, experiment_name="expTO", dataset_id="rel_ds", scanner_names=["actionlint"])
        j_to = s.execute(select(Job).where(Job.experiment_id == e_to["experiment_id"])).scalar_one()
        out_to = process_part_b_job(s, j_to, raw_output_root=tmp_path / "runs", scan_fn=scan_timed_out)
        assert out_to["executed"] == 1
        assert out_to["status"] == "timed_out"
        assert j_to.state == "failed"

        e_mal = enqueue_part_b_scan(s, experiment_name="expMAL", dataset_id="rel_ds", scanner_names=["semgrep"])
        j_mal = s.execute(select(Job).where(Job.experiment_id == e_mal["experiment_id"])).scalar_one()
        out_mal = process_part_b_job(s, j_mal, raw_output_root=tmp_path / "runs", scan_fn=scan_malformed)
        assert out_mal["executed"] == 1
        assert out_mal["status"] == "failed"
        assert j_mal.state == "failed"

        execs = s.execute(select(Execution).where(Execution.is_canonical.is_(True))).scalars().all()
        statuses = {ex.status for ex in execs}
        assert "timed_out" in statuses
        assert "failed" in statuses
        assert "completed_zero_findings" not in statuses  # Never conflated with zero findings


def test_part_b_dry_run_preview_classification_and_zero_db_writes(
    admin_engine: Engine, tmp_path: Path
) -> None:
    from gamut.part_b.corpus import preview_corpus_directory_dry_run

    existing_dir = tmp_path / "existing"
    (existing_dir / "org0/repo0/.github/workflows").mkdir(parents=True)
    (existing_dir / "org0/repo0/.github/workflows/base.yml").write_text(
        "name: Base\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo base\n",
        encoding="utf-8",
    )
    existing_prov = {
        "org0/repo0/.github/workflows/base.yml": {
            "source_repo": "org0/repo0",
            "licence": "MIT",
            "commit_sha": "0" * 40,
        }
    }

    cand_dir = tmp_path / "candidates"
    (cand_dir / "org1/r1/.github/workflows").mkdir(parents=True)
    (cand_dir / "org1/r1/.github/workflows/new.yml").write_text(
        "name: New\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: ./.github/actions/local\n      - run: echo new\n",
        encoding="utf-8",
    )
    (cand_dir / "org1/r1/.github/workflows/exact.yml").write_text(
        "name: Base\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo base\n",
        encoding="utf-8",
    )
    (cand_dir / "org1/r1/.github/workflows/norm.yml").write_text(
        "# comment\nname: Base\non:\n  - push\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo base\n",
        encoding="utf-8",
    )
    (cand_dir / "org1/r1/.github/workflows/bad_yaml.yml").write_text("::::\n  - [unclosed", encoding="utf-8")
    (cand_dir / "org1/r1/.github/workflows/bad_schema.yml").write_text("foo: bar\n", encoding="utf-8")
    (cand_dir / "org1/r1/.github/workflows/gpl.yml").write_text(
        "name: GPL\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo gpl\n",
        encoding="utf-8",
    )
    (cand_dir / "org1/r1/.github/workflows/unknown_lic.yml").write_text(
        "name: Unk\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo unk\n",
        encoding="utf-8",
    )
    cand_prov = {
        "org1/r1/.github/workflows/new.yml": {"source_repo": "org1/r1", "licence": "MIT", "commit_sha": "1" * 40},
        "org1/r1/.github/workflows/exact.yml": {"source_repo": "org1/r1", "licence": "MIT", "commit_sha": "1" * 40},
        "org1/r1/.github/workflows/norm.yml": {"source_repo": "org1/r1", "licence": "MIT", "commit_sha": "1" * 40},
        "org1/r1/.github/workflows/bad_yaml.yml": {"source_repo": "org1/r1", "licence": "MIT", "commit_sha": "1" * 40},
        "org1/r1/.github/workflows/bad_schema.yml": {"source_repo": "org1/r1", "licence": "MIT", "commit_sha": "1" * 40},
        "org1/r1/.github/workflows/gpl.yml": {"source_repo": "org1/r1", "licence": "GPL-3.0", "commit_sha": "1" * 40},
        "org1/r1/.github/workflows/unknown_lic.yml": {"source_repo": "org1/r1", "licence": "NOASSERTION", "commit_sha": "1" * 40},
    }

    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"
        ingest_corpus_directory(s, existing_dir, dataset_id="base_ds", source_metadata_map=existing_prov)
        s.commit()
        before_cnt = len(s.execute(select(Workflow)).scalars().all())

        dry = preview_corpus_directory_dry_run(
            s,
            cand_dir,
            dataset_id="dry_ds",
            source_metadata_map=cand_prov,
            fetch_skipped=[{"repo": "org1/r1", "path": ".github/workflows/missing.yml", "reason": "empty_or_status_404"}],
        )
        after_cnt = len(s.execute(select(Workflow)).scalars().all())
        assert before_cnt == after_cnt  # Zero DB writes

    assert dry["total_candidates"] == 8
    assert dry["counts_by_classification"] == {
        "new_eligible_unique": 1,
        "exact_duplicate": 1,
        "normalised_duplicate": 1,
        "invalid_yaml": 1,
        "schema_invalid": 1,
        "licence_excluded": 1,
        "licence_unverified": 1,
        "fetch_failure": 1,
    }
    assert dry["unresolved_local_refs_count"] == 1
    assert dry["proposed_db_writes"] == 0

