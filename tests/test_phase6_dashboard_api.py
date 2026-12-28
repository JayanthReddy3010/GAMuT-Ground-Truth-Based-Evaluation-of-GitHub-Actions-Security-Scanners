"""Phase 6 Dashboard Core API tests (strictly isolated to gamut_test)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from gamut.api.app import create_app
from gamut.db.models import Case, Execution, Finding, Match, Scanner, Variant, Workflow
from gamut.part_a.provenance import normalized_yaml_hash, raw_yaml_hash
from gamut.scanners.registry import sync_scanners_to_db

WF_YAML = """\
name: Sample CI
on: [pull_request]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo "ok"
"""

MUT_YAML = """\
name: Sample CI
on: [pull_request]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo "${{ github.event.pull_request.title }}"
"""


def test_phase6_part_a_master_detail_guide_and_exports(
    admin_engine, app_engine, clean_tables, tmp_path: Path
) -> None:
    with Session(admin_engine) as s:
        cur = s.execute(text("SELECT current_database()")).scalar_one()
        assert cur == "gamut_test"
        sync_scanners_to_db(s)

        orig_p = tmp_path / "original.yml"
        hard_p = tmp_path / "hardened.yml"
        mut_p = tmp_path / "mutant.yml"
        twin_p = tmp_path / "twin.yml"
        for p, txt in [(orig_p, WF_YAML), (hard_p, WF_YAML), (mut_p, MUT_YAML), (twin_p, WF_YAML)]:
            p.write_text(txt, encoding="utf-8")

        wf = Workflow(
            part="A",
            source_repo="org/repo",
            path=".github/workflows/ci.yml",
            commit_sha="a" * 40,
            licence="MIT",
            file_hash=raw_yaml_hash(WF_YAML),
            normalised_hash=normalized_yaml_hash(WF_YAML),
            valid=True,
            archetype="pr_ci",
            dataset_id="test-p6",
        )
        s.add(wf)
        s.flush()

        v_orig = Variant(
            workflow_id=wf.id,
            kind="original",
            content_hash=raw_yaml_hash(WF_YAML),
            storage_path=str(orig_p),
        )
        v_hard = Variant(
            workflow_id=wf.id,
            kind="hardened",
            content_hash=raw_yaml_hash(WF_YAML),
            storage_path=str(hard_p),
        )
        v_mut = Variant(
            workflow_id=wf.id,
            kind="mutant",
            content_hash=raw_yaml_hash(MUT_YAML),
            storage_path=str(mut_p),
        )
        v_twin = Variant(
            workflow_id=wf.id,
            kind="twin",
            content_hash=raw_yaml_hash(WF_YAML),
            storage_path=str(twin_p),
        )
        s.add_all([v_orig, v_hard, v_mut, v_twin])
        s.flush()

        c = Case(
            workflow_id=wf.id,
            weakness_class="injection",
            operator_id="I1",
            target_path="jobs.test.steps[0]",
            expected_file=".github/workflows/ci.yml",
            line_start=7,
            line_end=10,
            region="jobs.test.steps[0].run",
            original_value='echo "ok"',
            mutated_value='echo "${{ github.event.pull_request.title }}"',
            explanation="PR title injection",
            hardened_variant_id=v_hard.id,
            mutant_variant_id=v_mut.id,
            twin_variant_id=v_twin.id,
            validation={
                "valid": True,
                "checks": [{"name": "safe_yaml", "passed": True, "reason": "ok"}],
                "reasons": [],
            },
            review_status="accepted",
        )
        s.add(c)
        s.flush()

        exp_id = s.execute(
            text("SELECT public.gamut_create_benchmark_experiment(CAST(:m AS jsonb), :h)"),
            {"m": '{"name":"p6-test","part":"A"}', "h": "b" * 64},
        ).scalar_one()

        scanner = s.query(Scanner).filter(Scanner.name == "zizmor").one()
        exe_hard = Execution(
            experiment_id=exp_id,
            variant_id=v_hard.id,
            scanner_id=scanner.id,
            is_canonical=True,
            input_hash="d" * 64,
            config_hash="e" * 64,
            status="completed_zero_findings",
            runtime_ms=80,
            files_analysed=1,
            raw_output_hash="f" * 64,
        )
        exe_mut = Execution(
            experiment_id=exp_id,
            variant_id=v_mut.id,
            scanner_id=scanner.id,
            is_canonical=True,
            input_hash="a" * 64,
            config_hash="e" * 64,
            status="completed_with_findings",
            runtime_ms=120,
            files_analysed=1,
            raw_output_hash="c" * 64,
        )
        exe_twin = Execution(
            experiment_id=exp_id,
            variant_id=v_twin.id,
            scanner_id=scanner.id,
            is_canonical=True,
            input_hash="b" * 64,
            config_hash="e" * 64,
            status="completed_zero_findings",
            runtime_ms=90,
            files_analysed=1,
            raw_output_hash="0" * 64,
        )
        s.add_all([exe_hard, exe_mut, exe_twin])
        s.flush()

        finding = Finding(
            execution_id=exe_mut.id,
            scanner_id=scanner.id,
            rule_id="template-injection",
            mapped_class="injection",
            file=".github/workflows/ci.yml",
            line_start=8,
            line_end=9,
            message="Untrusted PR title in run step",
            severity="high",
            raw={"rule": "template-injection"},
        )
        s.add(finding)
        s.flush()

        match_row = Match(
            experiment_id=exp_id,
            case_id=c.id,
            scanner_id=scanner.id,
            tolerance_used="overlap",
            outcome="correct_detection",
            mutant_execution_id=exe_mut.id,
            hardened_execution_id=exe_hard.id,
            twin_execution_id=exe_twin.id,
            matched_finding_id=finding.id,
        )
        s.add(match_row)

        wf_id = wf.id
        case_id = c.id
        finding_id = finding.id
        s.commit()

    app = create_app()
    app.state.db_engine = app_engine
    client = TestClient(app)

    r_g = client.get("/api/v1/part-a/guide-summary")
    assert r_g.status_code == 200
    assert r_g.json()["experiment"]["id"] == exp_id
    assert r_g.json()["accepted_case_count"] == 1

    r_wfs = client.get("/api/v1/part-a/workflows?class=injection&source=real")
    assert r_wfs.status_code == 200
    assert r_wfs.json()["total"] == 1
    assert r_wfs.json()["items"][0]["id"] == wf_id

    r_cases = client.get(f"/api/v1/part-a/workflows/{wf_id}/cases")
    assert r_cases.status_code == 200
    assert "yaml" not in r_cases.text.lower()
    assert r_cases.json()["cases"][0]["case_id"] == case_id

    for tab in ["diff", "ground_truth", "validation", "scanners", "evaluation"]:
        r_det = client.get(f"/api/v1/part-a/cases/{case_id}/detail?tab={tab}")
        assert r_det.status_code == 200
        assert r_det.json()["tab"] == tab

    r_ej = client.get(f"/api/v1/part-a/exports/json?experiment_id={exp_id}")
    assert r_ej.status_code == 200
    r_ec = client.get(f"/api/v1/part-a/exports/csv?experiment_id={exp_id}")
    assert r_ec.status_code == 200
    assert "scanner,weakness_class" in r_ec.text

    # Stage 2: Raw-finding modal drill-down
    r_f = client.get(f"/api/v1/part-a/findings/{finding_id}")
    assert r_f.status_code == 200
    f_json = r_f.json()
    assert f_json["finding"]["id"] == finding_id
    assert f_json["finding"]["rule_id"] == "template-injection"
    assert f_json["finding"]["scanner_name"] == "zizmor"
    assert f_json["execution"]["raw_output_hash"] == "c" * 64
    assert client.get("/api/v1/part-a/findings/9999999").status_code == 404

    # Stage 3: Audit & Data Quality
    r_aq = client.get("/api/v1/part-a/audit-quality")
    assert r_aq.status_code == 200
    aq = r_aq.json()
    assert aq["human_review"]["two_independent_human_reviewers_established"] is False
    assert aq["human_review"]["cohens_kappa_established"] is False

    # Stage 4: v1 vs v2 comparison
    r_v12 = client.get("/api/v1/part-a/v1-vs-v2?tolerance=overlap")
    assert r_v12.status_code == 200
    v12 = r_v12.json()
    assert "v2_e2" in v12["versions"]
    if v12["versions"]["v2_e2"].get("available"):
        assert len(v12["versions"]["v2_e2"]["recall"]) > 0

    # Stage 5: Reproducibility manifest
    r_rep = client.get("/api/v1/part-a/reproducibility-manifest")
    assert r_rep.status_code == 200
    rep = r_rep.json()
    assert rep["experiment"]["id"] == exp_id
    assert len(rep["scanners"]) == 8

    # Stage 6: Disagreement explorer & scanner execution stats
    r_dis = client.get("/api/v1/part-a/disagreements?tolerance=overlap")
    assert r_dis.status_code == 200
    assert r_dis.json()["experiment_id"] == exp_id

    r_stats = client.get("/api/v1/part-a/scanner-execution-stats")
    assert r_stats.status_code == 200
    assert len(r_stats.json()["by_scanner"]) == 8
