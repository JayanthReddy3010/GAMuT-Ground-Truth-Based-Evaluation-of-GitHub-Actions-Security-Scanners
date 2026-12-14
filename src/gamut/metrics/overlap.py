"""Pairwise Jaccard overlap over the shared evaluable case universe (§6.9)."""

from __future__ import annotations

from gamut.metrics.models import JaccardOverlapMetric
from gamut.metrics.recall import EVALUABLE_OUTCOMES, MatchObservation


def compute_jaccard_overlap(
    observations: list[MatchObservation],
    *,
    scanner_a_id: int,
    scanner_b_id: int,
    weakness_class: str,
    tolerance: str,
) -> JaccardOverlapMetric:
    """Compute Jaccard(A, B) = |D_A ∩ D_B| / |D_A ∪ D_B| over shared evaluable cases."""
    by_a = {
        o.case_id: o.outcome
        for o in observations
        if o.scanner_id == scanner_a_id
        and o.weakness_class == weakness_class
        and o.tolerance == tolerance
        and o.outcome in EVALUABLE_OUTCOMES
    }
    by_b = {
        o.case_id: o.outcome
        for o in observations
        if o.scanner_id == scanner_b_id
        and o.weakness_class == weakness_class
        and o.tolerance == tolerance
        and o.outcome in EVALUABLE_OUTCOMES
    }

    shared_cases = set(by_a.keys()) & set(by_b.keys())
    det_a = {cid for cid in shared_cases if by_a[cid] == "correct_detection"}
    det_b = {cid for cid in shared_cases if by_b[cid] == "correct_detection"}

    inter = len(det_a & det_b)
    union = len(det_a | det_b)
    jaccard = (inter / union) if union > 0 else None

    return JaccardOverlapMetric(
        scanner_a_id=scanner_a_id,
        scanner_b_id=scanner_b_id,
        weakness_class=weakness_class,
        tolerance=tolerance,
        shared_evaluable_cases=len(shared_cases),
        intersection_count=inter,
        union_count=union,
        jaccard=jaccard,
    )
