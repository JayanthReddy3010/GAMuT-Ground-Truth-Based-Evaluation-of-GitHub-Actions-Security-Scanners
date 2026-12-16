"""Hand-calculated unit tests for all Phase 4 metrics, intervals, and sensitivity (§6.9)."""

from __future__ import annotations

import pytest

from gamut.match.models import FindingRecord
from gamut.metrics.agreement import compute_audit_summary, compute_cohens_kappa
from gamut.metrics.bootstrap import cluster_bootstrap_recall
from gamut.metrics.controls import compute_spurious_delta, compute_twin_control_pass
from gamut.metrics.execution import ExecutionObservation, compute_execution_stats
from gamut.metrics.intervals import wilson_interval
from gamut.metrics.overlap import compute_jaccard_overlap
from gamut.metrics.recall import MatchObservation, compute_class_recall
from gamut.metrics.sensitivity import compare_tolerances


def test_wilson_interval_hand_calculated_and_edge_cases() -> None:
    # 0/0 -> None
    w0 = wilson_interval(0, 0)
    assert w0.estimate is None and w0.lower is None and w0.upper is None

    # 17/21: hand-calculated z=1.96 -> p=0.8095238, lower~0.6000, upper~0.9233
    w = wilson_interval(17, 21, z=1.96)
    assert w.numerator == 17 and w.denominator == 21
    assert w.estimate == pytest.approx(17 / 21, abs=1e-6)
    assert w.lower == pytest.approx(0.6000, abs=1e-3)
    assert w.upper == pytest.approx(0.9233, abs=1e-3)

    # 0/10 and 10/10 boundary checks
    w_all0 = wilson_interval(0, 10)
    assert w_all0.lower == pytest.approx(0.0, abs=1e-9)
    assert 0.0 < w_all0.upper < 0.35

    w_all1 = wilson_interval(10, 10)
    assert w_all1.upper == pytest.approx(1.0, abs=1e-9)
    assert 0.65 < w_all1.lower < 1.0


def test_cluster_bootstrap_reproducibility_and_edge_cases() -> None:
    assert cluster_bootstrap_recall([]).estimate is None

    obs = [
        (1, True), (1, True),   # cluster 1: 2/2
        (2, False), (2, False), # cluster 2: 0/2
        (3, True), (3, False),  # cluster 3: 1/2
    ]
    b1 = cluster_bootstrap_recall(obs, replicates=500, seed=42)
    b2 = cluster_bootstrap_recall(obs, replicates=500, seed=42)
    assert b1 == b2
    assert b1.clusters == 3 and b1.observations == 6
    assert b1.estimate == pytest.approx(0.5, abs=1e-9)
    assert 0.0 <= b1.lower <= b1.estimate <= b1.upper <= 1.0


def test_recall_exclusions_and_non_evaluable() -> None:
    obs = [
        MatchObservation(1, 10, 1, "injection", "overlap", "correct_detection"),
        MatchObservation(2, 10, 1, "injection", "overlap", "missed"),
        MatchObservation(3, 11, 1, "injection", "overlap", "unsupported"),
        MatchObservation(4, 12, 1, "injection", "overlap", "failed_or_timed_out"),
    ]
    rec = compute_class_recall(obs, scanner_id=1, weakness_class="injection", tolerance="overlap")
    assert rec.tp == 1 and rec.fn == 1 and rec.denominator == 2
    assert rec.excluded_unsupported == 1
    assert rec.excluded_failed_or_timed_out == 1
    assert rec.display == "1/2 (50.0%)"

    na = compute_class_recall(
        obs, scanner_id=1, weakness_class="injection", tolerance="overlap", evaluable=False
    )
    assert na.evaluable is False and na.recall is None and na.display == "N/A"


def test_twin_control_and_spurious_delta() -> None:
    obs = [
        MatchObservation(1, 10, 1, "injection", "overlap", "correct_detection"),
        MatchObservation(2, 11, 1, "injection", "overlap", "spurious_on_twin"),
        MatchObservation(3, 12, 1, "injection", "overlap", "failed_or_timed_out"),
    ]
    tc = compute_twin_control_pass(obs, scanner_id=1, weakness_class="injection", tolerance="overlap")
    assert tc.passed == 1 and tc.denominator == 2
    assert tc.pass_rate == pytest.approx(0.5)

    twin_f = [
        FindingRecord(1, "r1", "injection", "/work/ci.yml", 10, 10),
        FindingRecord(2, "r2", None, "ci.yml", 2, 2),
    ]
    hard_f = [FindingRecord(3, "r2", None, ".github/workflows/ci.yml" if False else "ci.yml", 2, 2)]
    sd = compute_spurious_delta(scanner_id=1, case_id=2, twin_findings=twin_f, hardened_findings=hard_f)
    assert sd.delta_count == 1
    assert sd.delta_keys[0][0] == "r1"


def test_jaccard_overlap_and_empty_union() -> None:
    obs = [
        MatchObservation(1, 10, 1, "injection", "overlap", "correct_detection"),
        MatchObservation(2, 11, 1, "injection", "overlap", "missed"),
        MatchObservation(1, 10, 2, "injection", "overlap", "correct_detection"),
        MatchObservation(2, 11, 2, "injection", "overlap", "correct_detection"),
        # Case 3 unsupported on scanner 2 -> excluded from shared evaluable universe
        MatchObservation(3, 12, 1, "injection", "overlap", "correct_detection"),
        MatchObservation(3, 12, 2, "injection", "overlap", "unsupported"),
    ]
    ov = compute_jaccard_overlap(
        obs, scanner_a_id=1, scanner_b_id=2, weakness_class="injection", tolerance="overlap"
    )
    assert ov.shared_evaluable_cases == 2
    assert ov.intersection_count == 1
    assert ov.union_count == 2
    assert ov.jaccard == pytest.approx(0.5)

    empty_ov = compute_jaccard_overlap(
        [], scanner_a_id=1, scanner_b_id=2, weakness_class="injection", tolerance="overlap"
    )
    assert empty_ov.jaccard is None


def test_cohens_kappa_with_and_without_unsure() -> None:
    # 4 cases: (yes, yes), (yes, yes), (no, no), (yes, unsure)
    pairs = [("yes", "yes"), ("yes", "yes"), ("no", "no"), ("yes", "unsure")]
    res = compute_cohens_kappa(question="realistic", pairs=pairs)
    assert res.reviewed_count == 4 and res.disagreements == 1
    assert res.unsure_share == pytest.approx(0.25)
    assert res.reviewed_without_unsure == 3 and res.disagreements_without_unsure == 0
    assert res.kappa_without_unsure == pytest.approx(1.0)
    assert res.kappa_with_unsure is not None and res.kappa_with_unsure < 1.0

    # Degenerate all-identical ratings -> p_e == 1.0 -> kappa undefined (None)
    deg = compute_cohens_kappa(question="twin_clean", pairs=[("yes", "yes"), ("yes", "yes")])
    assert deg.kappa_with_unsure is None

    # Incomplete audit sample must remain locked
    pending = compute_audit_summary(
        paired_by_question={"realistic": pairs, "weakness_present": pairs, "twin_clean": pairs},
        required_cases=10,
    )
    assert pending.status == "unavailable_pending_reviews"
    assert pending.questions == {}

    done = compute_audit_summary(
        paired_by_question={"realistic": pairs, "weakness_present": pairs, "twin_clean": pairs},
        required_cases=4,
    )
    assert done.status == "completed"
    assert done.questions["realistic"].kappa_without_unsure == pytest.approx(1.0)


def test_execution_stats_and_sensitivity_analysis() -> None:
    execs = [
        ExecutionObservation("completed_with_findings", 100),
        ExecutionObservation("completed_zero_findings", 200),
        ExecutionObservation("completed_zero_findings", 300),
        ExecutionObservation("failed", 50),
        ExecutionObservation("timed_out", 60000),
    ]
    st = compute_execution_stats(execs)
    assert st.attempted == 5 and st.completed == 3
    assert st.success_rate == pytest.approx(0.6)
    assert st.median_runtime_ms == pytest.approx(200.0)
    assert st.p95_runtime_ms == pytest.approx(290.0)

    obs = [
        MatchObservation(1, 10, 1, "injection", "overlap", "wrong_location"),
        MatchObservation(1, 10, 1, "injection", "lines_2", "correct_detection"),
        MatchObservation(1, 10, 1, "injection", "lines_5", "correct_detection"),
        MatchObservation(1, 10, 1, "injection", "whole_step", "correct_detection"),
    ]
    sens = compare_tolerances(obs, scanner_id=1, weakness_class="injection")
    assert [e.tolerance for e in sens] == ["overlap", "lines_2", "lines_5", "whole_step"]
    assert sens[0].is_primary is True and sens[0].recall.tp == 0
    assert sens[1].is_primary is False and sens[1].recall.tp == 1
