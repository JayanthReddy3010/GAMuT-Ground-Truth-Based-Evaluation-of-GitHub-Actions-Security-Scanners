"""Typed data models for the Phase 4 matching engine (§6.8)."""

from __future__ import annotations

from dataclasses import dataclass

ALLOWED_MATCH_OUTCOMES: frozenset[str] = frozenset(
    {
        "correct_detection",
        "wrong_location",
        "related_non_matching",
        "missed",
        "spurious_on_twin",
        "unsupported",
        "failed_or_timed_out",
    }
)

ALLOWED_TOLERANCES: tuple[str, ...] = ("overlap", "lines_2", "lines_5", "whole_step")


class StepBoundaryUnavailableError(ValueError):
    """Raised when whole_step tolerance is requested without valid YAML step boundaries."""


@dataclass(frozen=True)
class FindingRecord:
    """Persisted or fixture normalised finding input to the matcher."""

    id: int | None
    rule_id: str
    mapped_class: str | None
    file: str
    line_start: int | None
    line_end: int | None
    message: str = ""
    raw_ref: str = ""


@dataclass(frozen=True)
class CaseGroundTruth:
    """Ground-truth case metadata used by the deterministic matcher."""

    case_id: int
    workflow_id: int
    weakness_class: str
    expected_file: str
    line_start: int
    line_end: int
    step_line_start: int | None = None
    step_line_end: int | None = None


@dataclass(frozen=True)
class MatchDecision:
    """Deterministic outcome of matching one (case, scanner, tolerance) triple."""

    case_id: int
    scanner_id: int
    tolerance_used: str
    outcome: str
    reason: str
    mutant_execution_id: int | None
    hardened_execution_id: int | None
    twin_execution_id: int | None
    matched_finding_id: int | None
    hardened_matching_finding_id: int | None
    twin_matching_finding_id: int | None
