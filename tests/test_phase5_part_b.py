"""Phase 5 Checkpoint H — Part B unit, integration, scanner, and E2E tests (gamut_test only)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select, text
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
