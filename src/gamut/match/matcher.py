"""Deterministic §6.8 matching logic and differential detection."""

from __future__ import annotations

from gamut.match.models import (
    ALLOWED_TOLERANCES,
    CaseGroundTruth,
    FindingRecord,
    MatchDecision,
    StepBoundaryUnavailableError,
)

COMPLETED_EXEC_STATUSES = frozenset({"completed_with_findings", "completed_zero_findings"})
FAILED_EXEC_STATUSES = frozenset({"failed", "timed_out", "incomplete", "skipped"})


def normalise_match_path(path: str) -> str:
    """Normalise a bundle-relative path for deterministic comparison."""
    p = path.strip().replace("\\", "/")
    if p.startswith("/work/"):
        p = p[len("/work/") :]
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def _effective_range(case: CaseGroundTruth, tolerance: str) -> tuple[int, int, int]:
    if tolerance not in ALLOWED_TOLERANCES:
        raise ValueError(f"Unsupported tolerance: {tolerance}")
    if tolerance == "whole_step":
        if case.step_line_start is not None and case.step_line_end is not None:
            return case.step_line_start, case.step_line_end, 0
        raise StepBoundaryUnavailableError(
            f"Whole-step YAML boundary unavailable for case {case.case_id}"
        )
    pad = {"overlap": 0, "lines_2": 2, "lines_5": 5}[tolerance]
    return case.line_start, case.line_end, pad


def lines_overlap(
    f_start: int | None,
    f_end: int | None,
    c_start: int,
    c_end: int,
    pad: int = 0,
) -> bool:
    """Return True iff valid finding [f_start, f_end] overlaps [c_start - pad, c_end + pad]."""
    if f_start is None or f_end is None or f_start < 1 or f_end < f_start:
        return False
    return f_start <= (c_end + pad) and f_end >= (c_start - pad)


def finding_matches_case(
    finding: FindingRecord,
    case: CaseGroundTruth,
    tolerance: str = "overlap",
) -> bool:
    """Evaluate Match(f, c) = class(f)==class(c) AND file(f)==file(c) AND line overlap."""
    if finding.mapped_class != case.weakness_class:
        return False
    if normalise_match_path(finding.file) != normalise_match_path(case.expected_file):
        return False
    c_start, c_end, pad = _effective_range(case, tolerance)
    return lines_overlap(finding.line_start, finding.line_end, c_start, c_end, pad)


def _find_first_match(
    findings: list[FindingRecord], case: CaseGroundTruth, tolerance: str
) -> FindingRecord | None:
    for f in findings:
        if finding_matches_case(f, case, tolerance):
            return f
    return None


def _find_wrong_location(
    findings: list[FindingRecord], case: CaseGroundTruth, tolerance: str
) -> FindingRecord | None:
    expected = normalise_match_path(case.expected_file)
    for f in findings:
        if (
            f.mapped_class == case.weakness_class
            and normalise_match_path(f.file) == expected
            and not finding_matches_case(f, case, tolerance)
        ):
            return f
    return None


def _find_related_non_matching(
    findings: list[FindingRecord], case: CaseGroundTruth
) -> FindingRecord | None:
    expected = normalise_match_path(case.expected_file)
    for f in findings:
        if (
            f.mapped_class == case.weakness_class
            and normalise_match_path(f.file) != expected
        ):
            return f
    return None


def evaluate_match(
    *,
    case: CaseGroundTruth,
    scanner_id: int,
    capability_level: str | None,
    tolerance: str = "overlap",
    mutant_exec_id: int | None,
    mutant_status: str | None,
    mutant_findings: list[FindingRecord],
    hardened_exec_id: int | None,
    hardened_status: str | None,
    hardened_findings: list[FindingRecord],
    twin_exec_id: int | None,
    twin_status: str | None,
    twin_findings: list[FindingRecord],
) -> MatchDecision:
    """Deterministically classify one (case, scanner, tolerance) triple (§6.8)."""
    if tolerance not in ALLOWED_TOLERANCES:
        raise ValueError(f"Unsupported tolerance: {tolerance}")

    statuses = (mutant_status, hardened_status, twin_status)

    # 1. Capability or explicit unsupported execution -> unsupported
    if capability_level in (None, "no") or "unsupported" in statuses:
        reason = (
            "non_evaluable_capability"
            if capability_level in (None, "no")
            else "scanner_reported_unsupported"
        )
        return MatchDecision(
            case_id=case.case_id,
            scanner_id=scanner_id,
            tolerance_used=tolerance,
            outcome="unsupported",
            reason=reason,
            mutant_execution_id=mutant_exec_id,
            hardened_execution_id=hardened_exec_id,
            twin_execution_id=twin_exec_id,
            matched_finding_id=None,
            hardened_matching_finding_id=None,
            twin_matching_finding_id=None,
        )

    # 2. Missing execution or failed/timed_out/incomplete/skipped -> failed_or_timed_out
    if (
        mutant_exec_id is None
        or hardened_exec_id is None
        or twin_exec_id is None
        or any(st in FAILED_EXEC_STATUSES or st not in COMPLETED_EXEC_STATUSES for st in statuses)
    ):
        return MatchDecision(
            case_id=case.case_id,
            scanner_id=scanner_id,
            tolerance_used=tolerance,
            outcome="failed_or_timed_out",
            reason=f"incomplete_or_failed_execution:{statuses}",
            mutant_execution_id=mutant_exec_id,
            hardened_execution_id=hardened_exec_id,
            twin_execution_id=twin_exec_id,
            matched_finding_id=None,
            hardened_matching_finding_id=None,
            twin_matching_finding_id=None,
        )

    # 3. Differential checks on completed executions
    if tolerance == "whole_step":
        _effective_range(case, tolerance)
    h_match = _find_first_match(hardened_findings, case, tolerance)
    t_match = _find_first_match(twin_findings, case, tolerance)
    m_match = _find_first_match(mutant_findings, case, tolerance)

    # Hardened-base conflict invalidates differential detection without inflating recall
    if h_match is not None:
        return MatchDecision(
            case_id=case.case_id,
            scanner_id=scanner_id,
            tolerance_used=tolerance,
            outcome="missed",
            reason="baseline_conflict_hardened_match",
            mutant_execution_id=mutant_exec_id,
            hardened_execution_id=hardened_exec_id,
            twin_execution_id=twin_exec_id,
            matched_finding_id=m_match.id if m_match is not None else None,
            hardened_matching_finding_id=h_match.id,
            twin_matching_finding_id=t_match.id if t_match is not None else None,
        )

    # Safe-twin spurious finding invalidates differential detection
    if t_match is not None:
        return MatchDecision(
            case_id=case.case_id,
            scanner_id=scanner_id,
            tolerance_used=tolerance,
            outcome="spurious_on_twin",
            reason="twin_matched_seeded_class_and_region",
            mutant_execution_id=mutant_exec_id,
            hardened_execution_id=hardened_exec_id,
            twin_execution_id=twin_exec_id,
            matched_finding_id=m_match.id if m_match is not None else None,
            hardened_matching_finding_id=None,
            twin_matching_finding_id=t_match.id,
        )

    # 4. Mutant-only evaluation when hardened & twin are clean
    if m_match is not None:
        return MatchDecision(
            case_id=case.case_id,
            scanner_id=scanner_id,
            tolerance_used=tolerance,
            outcome="correct_detection",
            reason="differential_detection_passed",
            mutant_execution_id=mutant_exec_id,
            hardened_execution_id=hardened_exec_id,
            twin_execution_id=twin_exec_id,
            matched_finding_id=m_match.id,
            hardened_matching_finding_id=None,
            twin_matching_finding_id=None,
        )

    wrong_loc = _find_wrong_location(mutant_findings, case, tolerance)
    if wrong_loc is not None:
        return MatchDecision(
            case_id=case.case_id,
            scanner_id=scanner_id,
            tolerance_used=tolerance,
            outcome="wrong_location",
            reason="same_class_and_file_outside_tolerance",
            mutant_execution_id=mutant_exec_id,
            hardened_execution_id=hardened_exec_id,
            twin_execution_id=twin_exec_id,
            matched_finding_id=wrong_loc.id,
            hardened_matching_finding_id=None,
            twin_matching_finding_id=None,
        )

    related = _find_related_non_matching(mutant_findings, case)
    if related is not None:
        return MatchDecision(
            case_id=case.case_id,
            scanner_id=scanner_id,
            tolerance_used=tolerance,
            outcome="related_non_matching",
            reason="same_class_in_other_bundle_file",
            mutant_execution_id=mutant_exec_id,
            hardened_execution_id=hardened_exec_id,
            twin_execution_id=twin_exec_id,
            matched_finding_id=related.id,
            hardened_matching_finding_id=None,
            twin_matching_finding_id=None,
        )

    return MatchDecision(
        case_id=case.case_id,
        scanner_id=scanner_id,
        tolerance_used=tolerance,
        outcome="missed",
        reason="no_matching_finding_on_evaluable_mutant",
        mutant_execution_id=mutant_exec_id,
        hardened_execution_id=hardened_exec_id,
        twin_execution_id=twin_exec_id,
        matched_finding_id=None,
        hardened_matching_finding_id=None,
        twin_matching_finding_id=None,
    )
