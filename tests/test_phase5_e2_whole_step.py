"""Regression tests for Checkpoint E.2 whole-step matching remediation (Approach D)."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from gamut.db.models.execution import Execution, Finding, Match
from gamut.db.models.ops import Experiment
from gamut.db.models.scanner import Capability, Scanner
from gamut.db.models.workflow import Case, Variant, Workflow
from gamut.match.persistence import resolve_whole_step_range, run_matching_for_experiment

BASE_WF = """\
name: CI
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
      - name: Run script
        run: |
          echo "hello"
          echo "world"
      - name: Cleanup
        run: echo "done"
"""


def test_valid_replacement_and_diff_context_beyond_step(tmp_path: Path) -> None:
    # Step 0 spans lines 11..12; ±3 unified-diff context would be 8..15 (outside step),
    # while the actual replacement is only line 12 (strictly inside 11..12).
    mut = BASE_WF.replace(
        "actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11",
        "actions/checkout@v4",
    )
    hp = tmp_path / "hardened.yml"
    mp = tmp_path / "mutant.yml"
    hp.write_text(BASE_WF, encoding="utf-8")
    mp.write_text(mut, encoding="utf-8")

    s_start, s_end = resolve_whole_step_range(
        weakness_class="unpinned_dependencies",
        region="jobs.build.steps[0].uses",
        target_path="jobs.build.steps[0]",
        hardened_yaml_path=hp,
        mutant_yaml_path=mp,
    )
    assert (s_start, s_end) == (11, 12)


def test_valid_insertion_inside_step() -> None:
    mut = BASE_WF.replace(
        '          echo "world"',
        '          echo "world"\n          echo "${{ github.event.pull_request.title }}"',
    )
    s_start, s_end = resolve_whole_step_range(
        weakness_class="injection",
        region="jobs.build.steps[1].run",
        target_path="jobs.build.steps[1]",
        hardened_text=BASE_WF,
        mutant_text=mut,
    )
    assert (s_start, s_end) == (13, 17)


def test_valid_deletion_inside_step() -> None:
    mut = BASE_WF.replace('          echo "world"\n', "")
    s_start, s_end = resolve_whole_step_range(
        weakness_class="injection",
        region="jobs.build.steps[1].run",
        target_path="jobs.build.steps[1]",
        hardened_text=BASE_WF,
        mutant_text=mut,
    )
    assert (s_start, s_end) == (13, 15)


def test_non_step_and_cross_region_t1_t2_rejected() -> None:
    mut_perm = BASE_WF.replace("contents: read", "write-all")
    assert resolve_whole_step_range(
        weakness_class="excessive_permissions",
        region="permissions",
        target_path="permissions",
        hardened_text=BASE_WF,
        mutant_text=mut_perm,
    ) == (None, None)

    mut_t1 = BASE_WF.replace("pull_request:", "pull_request_target:").replace(
        "actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11",
        "actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11\n        with:\n          ref: ${{ github.event.pull_request.head.sha }}",
    )
    assert resolve_whole_step_range(
        weakness_class="privileged_triggers",
        region="on / jobs.build.steps[0]",
        target_path="jobs.build.steps[0]",
        hardened_text=BASE_WF,
        mutant_text=mut_t1,
    ) == (None, None)

    assert resolve_whole_step_range(
        weakness_class="privileged_triggers",
        region="on / jobs.build.steps[0]",
        target_path="jobs.build.steps[0]",
        hardened_text=BASE_WF,
        mutant_text=mut_t1,
    ) == (None, None)


def test_disjoint_regions_same_step_vs_cross_step() -> None:
    # Two disjoint edits both inside steps[1] -> valid
    mut_same = BASE_WF.replace('echo "hello"', 'echo "HELLO"').replace(
        'echo "world"', 'echo "WORLD"'
    )
    assert resolve_whole_step_range(
        weakness_class="injection",
        region="jobs.build.steps[1].run",
        target_path="jobs.build.steps[1]",
        hardened_text=BASE_WF,
        mutant_text=mut_same,
    ) == (13, 16)

    # Disjoint edits spanning steps[1] and steps[2] -> unavailable (None, None)
    mut_cross = BASE_WF.replace('echo "hello"', 'echo "HELLO"').replace(
        'echo "done"', 'echo "DONE"'
    )
    assert resolve_whole_step_range(
        weakness_class="injection",
        region="jobs.build.steps[1].run",
        target_path="jobs.build.steps[1]",
        hardened_text=BASE_WF,
        mutant_text=mut_cross,
    ) == (None, None)


def test_python_and_sql_trigger_whole_step_consistency(admin_engine, tmp_path: Path) -> None:
    with Session(admin_engine) as session:
        cur_db = session.execute(text("SELECT current_database()")).scalar_one()
        assert cur_db == "gamut_test"

        mut_wf = BASE_WF.replace(
            '          echo "world"',
            '          echo "world"\n          echo "${{ github.event.pull_request.title }}"',
        )
        hp = tmp_path / "hard.yml"
        mp = tmp_path / "mut.yml"
        hp.write_text(BASE_WF, encoding="utf-8")
        mp.write_text(mut_wf, encoding="utf-8")

        s_start, s_end = resolve_whole_step_range(
            weakness_class="injection",
            region="jobs.build.steps[1].run",
            target_path="jobs.build.steps[1]",
            hardened_yaml_path=hp,
            mutant_yaml_path=mp,
        )
        assert (s_start, s_end) == (13, 17)

        sc = Scanner(
            name="zizmor",
            version="1.33.1",
            image_digest="sha256:" + "1" * 64,
            config_hash="2" * 64,
            adapter_version="1.0.0",
        )
        session.add(sc)
        session.flush()
        session.add(
            Capability(
                scanner_id=sc.id,
                weakness_class="injection",
                level="yes",
                rule_ids=["template-injection"],
                evidence_ref="probe",
            )
        )

        wf = Workflow(
            part="A",
            source_repo="org/repo",
            path=".github/workflows/ci.yml",
            file_hash="a" * 64,
            normalised_hash="b" * 64,
            valid=True,
            eligibility={},
            categories={},
        )
        session.add(wf)
        session.flush()

        vh = Variant(
            workflow_id=wf.id,
            kind="hardened",
            content_hash="h" * 64,
            storage_path=str(hp),
        )
        vm = Variant(
            workflow_id=wf.id,
            kind="mutant",
            content_hash="m" * 64,
            storage_path=str(mp),
        )
        vt = Variant(
            workflow_id=wf.id,
            kind="twin",
            content_hash="t" * 64,
            storage_path=str(hp),
        )
        session.add_all([vh, vm, vt])
        session.flush()

        case = Case(
            workflow_id=wf.id,
            weakness_class="injection",
            operator_id="I1",
            target_path="jobs.build.steps[1]",
            expected_file=".github/workflows/ci.yml",
            line_start=17,
            line_end=17,
            region="jobs.build.steps[1].run",
            original_value="echo",
            mutated_value="echo ${{ github.event.pull_request.title }}",
            explanation="test",
            mutant_variant_id=vm.id,
            twin_variant_id=vt.id,
            hardened_variant_id=vh.id,
            validation={"valid": True, "step_range": {"start": s_start, "end": s_end}},
            review_status="accepted",
        )
        session.add(case)
        session.flush()

        session.execute(text("SET LOCAL ROLE gamut_owner"))
        exp = Experiment(
            source="benchmark",
            manifest={"case_ids": [case.id], "scanner_ids": [sc.id]},
            manifest_hash="e" * 64,
        )
        session.add(exp)
        session.flush()

        ex_m = Execution(
            experiment_id=exp.id,
            scanner_id=sc.id,
            variant_id=vm.id,
            attempt_number=1,
            is_canonical=True,
            input_hash="m" * 64,
            config_hash="2" * 64,
            status="completed_with_findings",
            raw_output_hash="r" * 64,
        )
        ex_h = Execution(
            experiment_id=exp.id,
            scanner_id=sc.id,
            variant_id=vh.id,
            attempt_number=1,
            is_canonical=True,
            input_hash="h" * 64,
            config_hash="2" * 64,
            status="completed_zero_findings",
            raw_output_hash="r" * 64,
        )
        ex_t = Execution(
            experiment_id=exp.id,
            scanner_id=sc.id,
            variant_id=vt.id,
            attempt_number=1,
            is_canonical=True,
            input_hash="t" * 64,
            config_hash="2" * 64,
            status="completed_zero_findings",
            raw_output_hash="r" * 64,
        )
        session.add_all([ex_m, ex_h, ex_t])
        session.flush()

        # Finding at line 13 (top of step, outside overlap 17..17, inside whole_step 13..17)
        session.add(
            Finding(
                execution_id=ex_m.id,
                scanner_id=sc.id,
                rule_id="template-injection",
                mapped_class="injection",
                file=".github/workflows/ci.yml",
                line_start=13,
                line_end=13,
                message="inj",
                raw={},
            )
        )
        session.flush()

        decisions = run_matching_for_experiment(session, experiment_id=exp.id)
        by_tol = {d.tolerance_used: d.outcome for d in decisions}
        assert by_tol == {
            "overlap": "wrong_location",
            "lines_2": "wrong_location",
            "lines_5": "correct_detection",
            "whole_step": "correct_detection",
        }
        persisted = (
            session.query(Match).filter_by(experiment_id=exp.id, tolerance_used="whole_step").one()
        )
        assert persisted.outcome == "correct_detection"
