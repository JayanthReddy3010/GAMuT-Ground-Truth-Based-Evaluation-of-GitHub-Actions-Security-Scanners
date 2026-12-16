"""Phase 4 deterministic matching engine and idempotent persistence."""

from gamut.match.matcher import evaluate_match, lines_overlap, normalise_match_path
from gamut.match.models import (
    ALLOWED_MATCH_OUTCOMES,
    ALLOWED_TOLERANCES,
    CaseGroundTruth,
    FindingRecord,
    MatchDecision,
    StepBoundaryUnavailableError,
)
from gamut.match.persistence import run_matching_for_experiment

__all__ = [
    "ALLOWED_MATCH_OUTCOMES",
    "ALLOWED_TOLERANCES",
    "CaseGroundTruth",
    "FindingRecord",
    "MatchDecision",
    "StepBoundaryUnavailableError",
    "evaluate_match",
    "lines_overlap",
    "normalise_match_path",
    "run_matching_for_experiment",
]
