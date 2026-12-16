"""Phase 4 evaluation metrics, intervals, bootstrap, sensitivity, and agreement."""

from gamut.metrics.agreement import compute_cohens_kappa
from gamut.metrics.bootstrap import (
    DEFAULT_BOOTSTRAP_REPLICATES,
    DEFAULT_BOOTSTRAP_SEED,
    cluster_bootstrap_recall,
)
from gamut.metrics.controls import compute_spurious_delta, compute_twin_control_pass
from gamut.metrics.execution import ExecutionObservation, compute_execution_stats
from gamut.metrics.intervals import wilson_interval
from gamut.metrics.overlap import compute_jaccard_overlap
from gamut.metrics.recall import MatchObservation, compute_class_recall
from gamut.metrics.sensitivity import compare_tolerances
from gamut.metrics.service import compute_benchmark_metrics, get_case_evaluation

__all__ = [
    "DEFAULT_BOOTSTRAP_REPLICATES",
    "DEFAULT_BOOTSTRAP_SEED",
    "ExecutionObservation",
    "MatchObservation",
    "cluster_bootstrap_recall",
    "compute_benchmark_metrics",
    "compute_class_recall",
    "compute_cohens_kappa",
    "compute_execution_stats",
    "compute_jaccard_overlap",
    "compute_spurious_delta",
    "compute_twin_control_pass",
    "compare_tolerances",
    "get_case_evaluation",
    "wilson_interval",
]
