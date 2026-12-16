"""PostgreSQL 16 integration tests for Phase 4 matching persistence, metrics, API, and CLI."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from gamut.api.app import app
from gamut.cli import build_parser
from gamut.db.models.execution import Match
from gamut.match.persistence import extract_step_range_from_yaml, run_matching_for_experiment

SAMPLE_MUTANT_YAML = """\
name: CI
on: [pull_request]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
      - name: Run script
        run: |
          echo "${{ github.event.pull_request.title }}"
"""


def _seed_benchmark_case_and_execs(
    admin_engine,
    tmp_path: Path,
    *,
    source: str = "benchmark",
    part: str = "A",
    review_status: str = "accepted",
    finding_line: int = 12,
) -> tuple[int, int, int]:
    """Seed Workflow, 3 Variants, Case, Scanner, Capability, Experiment, 3 Executions, 1 Finding."""
    mut_file = tmp_path / "mutant.yml"
    mut_file.write_text(SAMPLE_MUTANT_YAML, encoding="utf-8")
    h = "a" * 64
    with admin_engine.begin() as conn:
        wf_id = conn.execute(
            text(
                "INSERT INTO public.workflow (part, licence, file_hash, normalised_hash, valid) "
                "VALUES (:part, 'MIT', :h, :h, true) RETURNING id"
            ),
            {"part": part, "h": h},
        ).scalar_one()
        vh = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, content_hash, storage_path) "
                "VALUES (:wf, 'hardened', :h, 'h.yml') RETURNING id"
            ),
            {"wf": wf_id, "h": h},
        ).scalar_one()
        vm = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, parent_id, content_hash, storage_path) "
                "VALUES (:wf, 'mutant', :p, :h, :sp) RETURNING id"
            ),
            {"wf": wf_id, "p": vh, "h": h, "sp": str(mut_file)},
        ).scalar_one()
        vt = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, parent_id, content_hash, storage_path) "
                "VALUES (:wf, 'twin', :p, :h, 't.yml') RETURNING id"
            ),
            {"wf": wf_id, "p": vh, "h": h},
        ).scalar_one()
        case_id = conn.execute(
            text(
                'INSERT INTO public."case" '
                "(workflow_id, class, operator_id, target_path, expected_file, line_start, line_end, "
                "region, original_value, mutated_value, explanation, mutant_variant_id, twin_variant_id, "
                "hardened_variant_id, validation, review_status) "
                "VALUES (:wf, 'injection', 'I1', 'jobs.build.steps[1]', '.github/workflows/ci.yml', "
                "12, 12, 'jobs.build.steps[1].run', 'echo hi', 'echo title', 'exp', :vm, :vt, :vh, "
                "jsonb_build_object('valid', true, 'step_range', jsonb_build_object('start', 10, 'end', 12)), "
                ":rs) RETURNING id"
            ),
            {"wf": wf_id, "vm": vm, "vt": vt, "vh": vh, "rs": review_status},
        ).scalar_one()
        sid = conn.execute(
            text(
                "INSERT INTO public.scanner (name, version, image_digest, config_hash, adapter_version) "
                "VALUES ('zizmor', '1.33.1', 'sha256:1', :h, '1.0.0') RETURNING id"
            ),
            {"h": h},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO public.capability (scanner_id, class, level, rule_ids, evidence_ref) "
                "VALUES (:s, 'injection', 'yes', '[\"template-injection\"]'::jsonb, 'probe')"
            ),
            {"s": sid},
        )
        if source == "benchmark":
            conn.execute(text("SET LOCAL ROLE gamut_owner"))
        exp_id = conn.execute(
            text(
                "INSERT INTO public.experiment (source, manifest, manifest_hash) "
                "VALUES (:src, CAST(:m AS jsonb), :h) RETURNING id"
            ),
            {
                "src": source,
                "m": f'{{"workflow_ids":[{wf_id}],"case_ids":[{case_id}],"scanner_ids":[{sid}]}}',
                "h": h,
            },
        ).scalar_one()
        if source == "benchmark":
            conn.execute(text("RESET ROLE"))
        em = conn.execute(
            text(
                "INSERT INTO public.execution "
                "(experiment_id, scanner_id, variant_id, is_canonical, input_hash, config_hash, "
                "status, raw_output_hash, runtime_ms) "
                "VALUES (:e, :s, :v, true, :h, :h, 'completed_with_findings', :h, 40) RETURNING id"
            ),
            {"e": exp_id, "s": sid, "v": vm, "h": h},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO public.execution "
                "(experiment_id, scanner_id, variant_id, is_canonical, input_hash, config_hash, "
                "status, raw_output_hash, runtime_ms) "
                "VALUES (:e, :s, :v, true, :h, :h, 'completed_zero_findings', :h, 30)"
            ),
            {"e": exp_id, "s": sid, "v": vh, "h": h},
        )
        conn.execute(
            text(
                "INSERT INTO public.execution "
                "(experiment_id, scanner_id, variant_id, is_canonical, input_hash, config_hash, "
                "status, raw_output_hash, runtime_ms) "
                "VALUES (:e, :s, :v, true, :h, :h, 'completed_zero_findings', :h, 35)"
            ),
            {"e": exp_id, "s": sid, "v": vt, "h": h},
        )
        conn.execute(
            text(
                "INSERT INTO public.finding "
                "(execution_id, scanner_id, rule_id, mapped_class, file, line_start, line_end, message, raw) "
                "VALUES (:ex, :s, 'template-injection', 'injection', '.github/workflows/ci.yml', :ln, :ln, "
                "'injection', '{}'::jsonb)"
            ),
            {"ex": em, "s": sid, "ln": finding_line},
        )
    return exp_id, case_id, sid


def test_match_persistence_idempotent_multi_tolerance_and_api(
    admin_engine, app_engine, tmp_path: Path
) -> None:
    # Seed finding at line 10 -> outside line 12..12 under 'overlap', inside step_range 10..12 under 'whole_step' and 'lines_2'
    exp_id, case_id, sid = _seed_benchmark_case_and_execs(admin_engine, tmp_path, finding_line=10)

    with Session(app_engine) as session:
        d1 = run_matching_for_experiment(session, experiment_id=exp_id)
        session.commit()
        assert len(d1) == 4
        by_tol = {d.tolerance_used: d.outcome for d in d1}
        assert by_tol == {
            "overlap": "wrong_location",
            "lines_2": "correct_detection",
            "lines_5": "correct_detection",
            "whole_step": "correct_detection",
        }

        # Re-running matching is idempotent (still 4 rows)
        run_matching_for_experiment(session, experiment_id=exp_id)
        session.commit()
        assert session.scalar(select(func.count()).select_from(Match)) == 4

    app.state.db_engine = app_engine
    client = TestClient(app)

    eval_resp = client.get(f"/api/v1/cases/{case_id}/evaluation?scanner_id={sid}&tolerance=overlap")
    assert eval_resp.status_code == 200
    eval_body = eval_resp.json()
    assert eval_body["matches"][0]["outcome"] == "wrong_location"
    assert eval_body["matches"][0]["capability_level"] == "yes"
    assert eval_body["matches"][0]["evaluable"] is True
    assert eval_body["matches"][0]["mutant_status"] == "completed_with_findings"

    missing_case = client.get("/api/v1/cases/999999/evaluation")
    assert missing_case.status_code == 404
    assert missing_case.json()["error"]["code"] == "case_not_found"

    met_primary = client.get("/api/v1/metrics/benchmark?tolerance=overlap&replicates=200&seed=42")
    assert met_primary.status_code == 200
    mbody = met_primary.json()
    assert mbody["part"] == "A"
    assert mbody["recall"][0]["tp"] == 0 and mbody["recall"][0]["denominator"] == 1
    assert mbody["sensitivity"][0]["tolerances"][1]["recall"]["tp"] == 1

    bad_tol = client.get(f"/api/v1/cases/{case_id}/evaluation?tolerance=bogus")
    assert bad_tol.status_code == 400
    assert bad_tol.json()["error"]["code"] == "invalid_tolerance"


def test_interactive_experiment_excluded_from_benchmark_metrics_and_invalid_outcome_rejected(
    admin_engine, app_engine, tmp_path: Path
) -> None:
    exp_id, case_id, sid = _seed_benchmark_case_and_execs(
        admin_engine, tmp_path, source="interactive", finding_line=12
    )
    with Session(app_engine) as session:
        run_matching_for_experiment(session, experiment_id=exp_id)
        session.commit()
        assert session.scalar(select(func.count()).select_from(Match)) == 4

        # Invalid outcome rejected by PostgreSQL check constraint / trigger
        with pytest.raises(DBAPIError):
            session.add(
                Match(
                    experiment_id=exp_id,
                    case_id=case_id,
                    scanner_id=sid,
                    outcome="invented_outcome",
                    tolerance_used="overlap",
                )
            )
            session.flush()
        session.rollback()

    app.state.db_engine = app_engine
    client = TestClient(app)
    met = client.get("/api/v1/metrics/benchmark?tolerance=overlap")
    assert met.status_code == 200
    # Interactive experiment must NOT enter Part A benchmark metrics
    assert met.json()["recall"] == []
    assert met.json()["execution"]["attempted"] == 0


def test_phase4_cli_subcommands_present() -> None:
    parser = build_parser()
    m_args = parser.parse_args(["match", "--experiment-id", "1", "--tolerance", "overlap"])
    assert m_args.command == "match" and m_args.experiment_id == 1
    met_args = parser.parse_args(["metrics", "--tolerance", "lines_2", "--seed", "42"])
    assert met_args.command == "metrics" and met_args.tolerance == "lines_2"


def test_extract_step_range_from_yaml_multi_step_and_invalid(tmp_path: Path) -> None:
    wf = tmp_path / "multi.yml"
    wf.write_text(
        "name: Multi\n"
        "on: [pull_request]\n"
        "jobs:\n"
        "  build:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - name: Step zero\n"
        "        uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11\n"
        "      - name: Step one\n"
        "        run: |\n"
        "          echo a\n"
        "          echo b\n"
        "  deploy:\n"
        "    runs-on: ubuntu-latest\n"
        "    steps:\n"
        "      - run: echo deploy\n",
        encoding="utf-8",
    )
    assert extract_step_range_from_yaml(wf, "jobs.build.steps[0]") == (7, 8)
    s1_start, s1_end = extract_step_range_from_yaml(wf, "jobs.build.steps[1]")
    assert s1_start == 9 and s1_end is not None and 12 <= s1_end <= 13
    assert extract_step_range_from_yaml(wf, "permissions") == (None, None)

    bad = tmp_path / "bad.yml"
    bad.write_text("not: [valid: yaml", encoding="utf-8")
    assert extract_step_range_from_yaml(bad, "jobs.build.steps[0]") == (None, None)


def _create_bench_exp(session: Session, manifest: dict[str, object], mhash: str) -> int:
    import json

    db_name = session.execute(text("SELECT current_database()")).scalar_one()
    assert db_name == "gamut_test", f"Refusing non-test database: {db_name!r}"
    return int(
        session.execute(
            text("SELECT public.gamut_create_benchmark_experiment(CAST(:m AS jsonb), :h)"),
            {"m": json.dumps(manifest), "h": mhash},
        ).scalar_one()
    )


def test_part_a_benchmark_selection_excludes_part_b_and_preserves_ambiguity(
    app_engine,
) -> None:
    """Tests 1-7: Part A metrics & exports exclude Part B (manifest.part='B') and preserve ambiguity."""
    with Session(app_engine) as s:
        exp_part_a = _create_bench_exp(s, {"name": "part-a-historical"}, "a" * 64)
        exp_part_b = _create_bench_exp(s, {"name": "part-b-corpus", "part": "B"}, "b" * 64)
        s.commit()

    app.state.db_engine = app_engine
    client = TestClient(app)

    # Test 1 & 7: Default /metrics/benchmark selects historical Part A (no 'part' key), not Part B
    r_def = client.get("/api/v1/metrics/benchmark?tolerance=overlap&replicates=200")
    assert r_def.status_code == 200
    assert r_def.json()["experiment_id"] == exp_part_a

    # Test 2: Explicit experiment_id continues working
    r_exp = client.get(
        f"/api/v1/metrics/benchmark?tolerance=overlap&replicates=200&experiment_id={exp_part_a}"
    )
    assert r_exp.status_code == 200
    assert r_exp.json()["experiment_id"] == exp_part_a

    # Test 5 & 6: Part A JSON and CSV exports select Part A, never Part B
    r_json = client.get("/api/v1/part-a/exports/json?tolerance=overlap")
    assert r_json.status_code == 200
    assert r_json.json()["experiment_id"] == exp_part_a

    r_csv = client.get("/api/v1/part-a/exports/csv?tolerance=overlap")
    assert r_csv.status_code == 200
    assert f"part_a_exp_{exp_part_a}_overlap.csv" in r_csv.headers["content-disposition"]
    assert r_csv.text.startswith("experiment_id,tolerance,scanner,")
    assert exp_part_b != exp_part_a

    # Test 8: Part B overview still works with Part B experiment present
    r_partb = client.get(f"/api/v1/corpus/overview?experiment_id={exp_part_b}")
    assert r_partb.status_code == 200

    # Test 4: Genuine Part A ambiguity (two Part A benchmark experiments -> HTTP 400)
    with Session(app_engine) as s:
        exp_part_a2 = _create_bench_exp(s, {"name": "part-a-second", "part": "A"}, "c" * 64)
        s.commit()

    r_amb = client.get("/api/v1/metrics/benchmark?tolerance=overlap&replicates=200")
    assert r_amb.status_code == 400
    err = r_amb.json()["error"]
    assert err["code"] == "ambiguous_benchmark_experiment"
    assert sorted(err["details"]["available_experiment_ids"]) == sorted([exp_part_a, exp_part_a2])


def test_part_a_metrics_never_selects_part_b_when_only_part_b_exists(app_engine) -> None:
    """Test 3: With only a Part B benchmark experiment, Part A metrics/exports never select it."""
    with Session(app_engine) as s:
        _create_bench_exp(s, {"name": "part-b-only", "part": "B"}, "d" * 64)
        s.commit()

    app.state.db_engine = app_engine
    client = TestClient(app)

    r_json = client.get("/api/v1/part-a/exports/json?tolerance=overlap")
    assert r_json.status_code == 404
    assert r_json.json()["error"]["code"] == "experiment_not_found"

    r_csv = client.get("/api/v1/part-a/exports/csv?tolerance=overlap")
    assert r_csv.status_code == 404
    assert r_csv.json()["error"]["code"] == "experiment_not_found"

    r_met = client.get("/api/v1/metrics/benchmark?tolerance=overlap&replicates=200")
    assert r_met.status_code == 200
    assert r_met.json()["experiment_id"] is None


def test_sql_trigger_parity_with_python_matcher(admin_engine, app_engine, tmp_path: Path) -> None:
    """DEF-01: SQL trigger matches Python matcher on path normalization, whole_step, and skipped."""
    from gamut.db.models.execution import Finding

    triggers_sql = (
        Path(__file__).resolve().parents[1] / "src" / "gamut" / "db" / "sql" / "triggers.sql"
    ).read_text(encoding="utf-8")
    # Extract only the section 6 functions/trigger so we can CREATE OR REPLACE safely on gamut_test
    sec6 = triggers_sql[triggers_sql.index("-- 6. match:") :]
    sec6_funcs_only = sec6[: sec6.index("CREATE TRIGGER trg_match_validate_differential")].strip()

    with admin_engine.begin() as conn:
        db_name = conn.execute(text("SELECT current_database()")).scalar_one()
        assert db_name == "gamut_test"
        conn.connection.driver_connection.execute(sec6_funcs_only)

    exp_id, case_id, sc_id = _seed_benchmark_case_and_execs(admin_engine, tmp_path)

    with Session(admin_engine) as s:
        # 1. Verify _gamut_normalise_match_path equivalence
        for raw_p, expected in [
            ("/work/.github/workflows/ci.yml", ".github/workflows/ci.yml"),
            ("./.github/workflows/ci.yml", ".github/workflows/ci.yml"),
            (r".\.github\workflows\ci.yml", ".github/workflows/ci.yml"),
            (".github/workflows/other.yml", ".github/workflows/other.yml"),
        ]:
            got = s.execute(
                text("SELECT public._gamut_normalise_match_path(:p)"), {"p": raw_p}
            ).scalar_one()
            assert got == expected

        # 2. Verify _gamut_finding_matches_case accepts whole_step with step_range, rejects without it
        from gamut.db.models.workflow import Case

        f_id = s.scalars(select(Finding.id).limit(1)).first()
        assert f_id is not None
        assert (
            s.execute(
                text("SELECT public._gamut_finding_matches_case(:f, :c, 'overlap')"),
                {"f": f_id, "c": case_id},
            ).scalar_one()
            is True
        )
        c_row = s.get(Case, case_id)
        assert c_row is not None
        c_no_step = Case(
            workflow_id=c_row.workflow_id,
            weakness_class=c_row.weakness_class,
            operator_id=c_row.operator_id,
            target_path=c_row.target_path,
            expected_file=c_row.expected_file,
            line_start=c_row.line_start,
            line_end=c_row.line_end,
            region=c_row.region,
            original_value=c_row.original_value,
            mutated_value=c_row.mutated_value,
            explanation=c_row.explanation,
            mutant_variant_id=c_row.mutant_variant_id,
            twin_variant_id=c_row.twin_variant_id,
            hardened_variant_id=c_row.hardened_variant_id,
            validation={},
            review_status="needs_review",
        )
        s.add(c_no_step)
        s.flush()
        assert (
            s.execute(
                text("SELECT public._gamut_finding_matches_case(:f, :c, 'whole_step')"),
                {"f": f_id, "c": c_no_step.id},
            ).scalar_one()
            is False
        )

        # 3. Verify skipped execution is accepted as failed_or_timed_out by trigger
        from gamut.db.models.scanner import Capability, Scanner

        sc2 = Scanner(
            name="skip-test-scanner",
            version="1.0",
            image_digest="sha256:" + "9" * 64,
            config_hash="9" * 64,
            adapter_version="1.0.0",
        )
        s.add(sc2)
        s.flush()
        sc2_id = sc2.id
        s.add(
            Capability(
                scanner_id=sc2_id,
                weakness_class=c_row.weakness_class,
                level="yes",
                rule_ids=["r1"],
                evidence_ref="test",
            )
        )
        # Create a second experiment authorizing sc2 in its manifest
        s.execute(text("SET LOCAL ROLE gamut_owner"))
        exp2_id = s.execute(
            text(
                "INSERT INTO public.experiment (source, manifest, manifest_hash) "
                "VALUES ('benchmark', CAST(:m AS jsonb), :h) RETURNING id"
            ),
            {
                "m": f'{{"workflow_ids":[{c_row.workflow_id}],"case_ids":[{case_id}],"scanner_ids":[{sc2_id}]}}',
                "h": "s" * 64,
            },
        ).scalar_one()
        new_ex_id = s.execute(
            text("SELECT public.gamut_claim_execution(:e, :sc, :v, :h, :h, 'w-skip', 60, NULL)"),
            {"e": exp2_id, "sc": sc2_id, "v": c_row.mutant_variant_id, "h": "s" * 64},
        ).scalar_one()
        s.execute(
            text(
                "SELECT public.gamut_complete_execution(:ex, 'w-skip', 'skipped', 0, 1, 0, :h, NULL, 'skip')"
            ),
            {"ex": new_ex_id, "h": "s" * 64},
        )
        ex_h_id = s.execute(
            text("SELECT public.gamut_claim_execution(:e, :sc, :v, :h, :h, 'w-skip', 60, NULL)"),
            {"e": exp2_id, "sc": sc2_id, "v": c_row.hardened_variant_id, "h": "s" * 64},
        ).scalar_one()
        s.execute(
            text(
                "SELECT public.gamut_complete_execution(:ex, 'w-skip', 'completed_zero_findings', 0, 1, 0, :h, NULL, NULL)"
            ),
            {"ex": ex_h_id, "h": "s" * 64},
        )
        ex_t_id = s.execute(
            text("SELECT public.gamut_claim_execution(:e, :sc, :v, :h, :h, 'w-skip', 60, NULL)"),
            {"e": exp2_id, "sc": sc2_id, "v": c_row.twin_variant_id, "h": "s" * 64},
        ).scalar_one()
        s.execute(
            text(
                "SELECT public.gamut_complete_execution(:ex, 'w-skip', 'completed_zero_findings', 0, 1, 0, :h, NULL, NULL)"
            ),
            {"ex": ex_t_id, "h": "s" * 64},
        )
        s.commit()

    with Session(app_engine) as s:
        res = run_matching_for_experiment(s, experiment_id=exp2_id, tolerances=("overlap",))
        s.commit()
        assert len(res) >= 1
        m = s.scalars(
            select(Match).where(
                Match.experiment_id == exp2_id,
                Match.case_id == case_id,
                Match.scanner_id == sc2_id,
                Match.tolerance_used == "overlap",
            )
        ).one()
        assert m.outcome == "failed_or_timed_out"
