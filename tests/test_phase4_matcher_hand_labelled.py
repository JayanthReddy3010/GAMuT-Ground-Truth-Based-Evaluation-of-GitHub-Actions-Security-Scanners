"""Hand-labelled 22-case matcher validation fixture set (§11.1)."""

from __future__ import annotations

import pytest

from gamut.match.matcher import evaluate_match
from gamut.match.models import CaseGroundTruth, FindingRecord, StepBoundaryUnavailableError

BASE_CASE = CaseGroundTruth(
    case_id=1,
    workflow_id=10,
    weakness_class="injection",
    expected_file=".github/workflows/ci.yml",
    line_start=12,
    line_end=14,
    step_line_start=10,
    step_line_end=16,
)


def _f(
    fid: int,
    *,
    cls: str | None = "injection",
    file: str = ".github/workflows/ci.yml",
    ls: int | None = 12,
    le: int | None = 14,
) -> FindingRecord:
    return FindingRecord(id=fid, rule_id="r1", mapped_class=cls, file=file, line_start=ls, line_end=le)


HAND_LABELLED_CASES = [
    # 1. Exact overlap -> correct_detection
    ("exact_overlap", "yes", "overlap", 1, "completed_with_findings", [_f(101)], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "correct_detection"),
    # 2. Correct class & file, wrong line under overlap (line 16 vs 12..14) -> wrong_location
    ("wrong_line_overlap", "yes", "overlap", 1, "completed_with_findings", [_f(102, ls=16, le=16)], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "wrong_location"),
    # 3. Same line 16 under lines_2 (14+2=16) -> correct_detection
    ("within_lines_2", "yes", "lines_2", 1, "completed_with_findings", [_f(103, ls=16, le=16)], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "correct_detection"),
    # 4. Line 19 under lines_5 (14+5=19) -> correct_detection
    ("within_lines_5", "yes", "lines_5", 1, "completed_with_findings", [_f(104, ls=19, le=19)], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "correct_detection"),
    # 5. Line 10 (step start) under whole_step (10..16) -> correct_detection
    ("within_whole_step", "yes", "whole_step", 1, "completed_with_findings", [_f(105, ls=10, le=10)], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "correct_detection"),
    # 6. Correct class, different bundle file -> related_non_matching
    ("different_file", "yes", "overlap", 1, "completed_with_findings", [_f(106, file=".github/actions/build/action.yml")], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "related_non_matching"),
    # 7. Wrong mapped class on mutant -> missed
    ("wrong_mapped_class", "yes", "overlap", 1, "completed_with_findings", [_f(107, cls="unpinned_dependencies")], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "missed"),
    # 8. Unmapped finding (class=None) on mutant -> missed
    ("unmapped_class", "yes", "overlap", 1, "completed_with_findings", [_f(108, cls=None)], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "missed"),
    # 9. Matching finding on both mutant and twin -> spurious_on_twin
    ("mutant_and_twin_match", "yes", "overlap", 1, "completed_with_findings", [_f(109)], 2, "completed_zero_findings", [], 3, "completed_with_findings", [_f(209)], "spurious_on_twin"),
    # 10. Matching finding on hardened base -> missed (baseline conflict)
    ("hardened_base_match", "yes", "overlap", 1, "completed_with_findings", [_f(110)], 2, "completed_with_findings", [_f(310)], 3, "completed_zero_findings", [], "missed"),
    # 11. Unrelated finding (different class) on twin -> correct_detection
    ("unrelated_finding_on_twin", "yes", "overlap", 1, "completed_with_findings", [_f(111)], 2, "completed_zero_findings", [], 3, "completed_with_findings", [_f(211, cls="secrets_exposure")], "correct_detection"),
    # 12. Unrelated location on twin -> correct_detection
    ("different_line_on_twin", "yes", "overlap", 1, "completed_with_findings", [_f(112)], 2, "completed_zero_findings", [], 3, "completed_with_findings", [_f(212, ls=50, le=50)], "correct_detection"),
    # 13. Zero findings on evaluable mutant -> missed
    ("zero_findings_evaluable", "yes", "overlap", 1, "completed_zero_findings", [], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "missed"),
    # 14. Non-evaluable capability 'no' -> unsupported
    ("non_evaluable_capability", "no", "overlap", 1, "completed_zero_findings", [], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "unsupported"),
    # 15. Unsupported execution -> unsupported
    ("unsupported_exec", "yes", "overlap", 1, "unsupported", [], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "unsupported"),
    # 16. Failed execution -> failed_or_timed_out
    ("failed_exec", "yes", "overlap", 1, "failed", [], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "failed_or_timed_out"),
    # 17. Timed-out execution -> failed_or_timed_out
    ("timed_out_exec", "yes", "overlap", 1, "timed_out", [], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "failed_or_timed_out"),
    # 18. Incomplete execution -> failed_or_timed_out
    ("incomplete_exec", "yes", "overlap", 1, "incomplete", [], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "failed_or_timed_out"),
    # 19. Missing execution (None) -> failed_or_timed_out
    ("missing_exec", "yes", "overlap", None, None, [], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "failed_or_timed_out"),
    # 20. Multiple/duplicate findings on mutant (first non-matching, second matching) -> correct_detection
    ("multiple_findings_mutant", "yes", "overlap", 1, "completed_with_findings", [_f(120, ls=2, le=2), _f(121, ls=13, le=13)], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "correct_detection"),
    # 21. Bundle-relative path normalization (/work/ and ./) -> correct_detection
    ("path_normalization", "yes", "overlap", 1, "completed_with_findings", [_f(122, file="/work/./.github/workflows/ci.yml")], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "correct_detection"),
    # 22. Partial capability evaluable -> correct_detection
    ("partial_capability", "partial", "overlap", 1, "completed_with_findings", [_f(123)], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "correct_detection"),
    # 23. Reversed/invalid line range (14..10) must not match -> wrong_location
    ("reversed_line_range", "yes", "overlap", 1, "completed_with_findings", [_f(124, ls=14, le=10)], 2, "completed_zero_findings", [], 3, "completed_zero_findings", [], "wrong_location"),
]


@pytest.mark.parametrize(
    (
        "label", "cap", "tol",
        "m_id", "m_st", "m_f",
        "h_id", "h_st", "h_f",
        "t_id", "t_st", "t_f",
        "expected_outcome",
    ),
    HAND_LABELLED_CASES,
    ids=[c[0] for c in HAND_LABELLED_CASES],
)
def test_hand_labelled_matcher_agreement(
    label: str,
    cap: str,
    tol: str,
    m_id: int | None,
    m_st: str | None,
    m_f: list[FindingRecord],
    h_id: int | None,
    h_st: str | None,
    h_f: list[FindingRecord],
    t_id: int | None,
    t_st: str | None,
    t_f: list[FindingRecord],
    expected_outcome: str,
) -> None:
    decision = evaluate_match(
        case=BASE_CASE,
        scanner_id=1,
        capability_level=cap,
        tolerance=tol,
        mutant_exec_id=m_id,
        mutant_status=m_st,
        mutant_findings=m_f,
        hardened_exec_id=h_id,
        hardened_status=h_st,
        hardened_findings=h_f,
        twin_exec_id=t_id,
        twin_status=t_st,
        twin_findings=t_f,
    )
    assert decision.outcome == expected_outcome, f"{label}: got {decision.outcome} ({decision.reason})"


def test_whole_step_raises_when_boundary_unavailable() -> None:
    no_step_case = CaseGroundTruth(
        case_id=2,
        workflow_id=10,
        weakness_class="excessive_permissions",
        expected_file=".github/workflows/ci.yml",
        line_start=4,
        line_end=4,
        step_line_start=None,
        step_line_end=None,
    )
    with pytest.raises(StepBoundaryUnavailableError):
        evaluate_match(
            case=no_step_case,
            scanner_id=1,
            capability_level="yes",
            tolerance="whole_step",
            mutant_exec_id=1,
            mutant_status="completed_with_findings",
            mutant_findings=[_f(201, cls="excessive_permissions", ls=4, le=4)],
            hardened_exec_id=2,
            hardened_status="completed_zero_findings",
            hardened_findings=[],
            twin_exec_id=3,
            twin_status="completed_zero_findings",
            twin_findings=[],
        )
