"""Class-specific recall calculation (§6.9)."""

from __future__ import annotations

from dataclasses import dataclass

from gamut.metrics.bootstrap import (
    DEFAULT_BOOTSTRAP_REPLICATES,
    DEFAULT_BOOTSTRAP_SEED,
    cluster_bootstrap_recall,
)
from gamut.metrics.intervals import wilson_interval
from gamut.metrics.models import RecallMetric

EVALUABLE_OUTCOMES = frozenset(
    {"correct_detection", "wrong_location", "related_non_matching", "missed", "spurious_on_twin"}
)


@dataclass(frozen=True)
class MatchObservation:
    """Minimal match observation joined with its base workflow_id for cluster bootstrap."""

    case_id: int
    workflow_id: int
    scanner_id: int
    weakness_class: str
    tolerance: str
    outcome: str


def compute_class_recall(
    observations: list[MatchObservation],
    *,
    scanner_id: int,
    weakness_class: str,
    tolerance: str,
    evaluable: bool = True,
    replicates: int = DEFAULT_BOOTSTRAP_REPLICATES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> RecallMetric:
    """Compute Recall(scanner, class) = TP / (TP + FN) with Wilson & cluster-bootstrap CIs."""
    filtered = [
        o
        for o in observations
        if o.scanner_id == scanner_id
        and o.weakness_class == weakness_class
        and o.tolerance == tolerance
    ]

    excl_unsup = sum(1 for o in filtered if o.outcome == "unsupported")
    excl_fail = sum(1 for o in filtered if o.outcome == "failed_or_timed_out")

    if not evaluable:
        return RecallMetric(
            scanner_id=scanner_id,
            weakness_class=weakness_class,
            tolerance=tolerance,
            evaluable=False,
            tp=0,
            fn=0,
            denominator=0,
            recall=None,
            display="N/A",
            excluded_unsupported=excl_unsup,
            excluded_failed_or_timed_out=excl_fail,
            wilson_95=wilson_interval(0, 0),
            cluster_bootstrap_95=cluster_bootstrap_recall([], replicates=replicates, seed=seed),
        )

    eval_obs = [o for o in filtered if o.outcome in EVALUABLE_OUTCOMES]
    tp = sum(1 for o in eval_obs if o.outcome == "correct_detection")
    denom = len(eval_obs)
    fn = denom - tp
    rate = (tp / denom) if denom > 0 else None
    display = f"{tp}/{denom} ({rate * 100:.1f}%)" if rate is not None else "0/0 (N/A)"

    boot_pairs = [(o.workflow_id, o.outcome == "correct_detection") for o in eval_obs]
    return RecallMetric(
        scanner_id=scanner_id,
        weakness_class=weakness_class,
        tolerance=tolerance,
        evaluable=True,
        tp=tp,
        fn=fn,
        denominator=denom,
        recall=rate,
        display=display,
        excluded_unsupported=excl_unsup,
        excluded_failed_or_timed_out=excl_fail,
        wilson_95=wilson_interval(tp, denom),
        cluster_bootstrap_95=cluster_bootstrap_recall(
            boot_pairs, replicates=replicates, seed=seed
        ),
    )
