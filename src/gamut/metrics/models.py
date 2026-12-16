"""Typed result models for Phase 4 evaluation metrics (§6.9)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WilsonInterval:
    """Wilson 95% score interval for a binomial proportion."""

    numerator: int
    denominator: int
    estimate: float | None
    lower: float | None
    upper: float | None
    z: float = 1.96


@dataclass(frozen=True)
class BootstrapInterval:
    """Base-workflow cluster-bootstrap 95% interval."""

    clusters: int
    observations: int
    replicates: int
    seed: int
    method: str
    estimate: float | None
    lower: float | None
    upper: float | None


@dataclass(frozen=True)
class RecallMetric:
    """Class-specific recall with denominators, exclusions, and intervals."""

    scanner_id: int
    weakness_class: str
    tolerance: str
    evaluable: bool
    tp: int
    fn: int
    denominator: int
    recall: float | None
    display: str
    excluded_unsupported: int
    excluded_failed_or_timed_out: int
    wilson_95: WilsonInterval
    cluster_bootstrap_95: BootstrapInterval


@dataclass(frozen=True)
class TwinControlMetric:
    """Twin-control pass rate (evaluable twins clean for seeded class/region)."""

    scanner_id: int
    weakness_class: str
    tolerance: str
    passed: int
    denominator: int
    pass_rate: float | None
    display: str
    excluded_unsupported: int
    excluded_failed_or_timed_out: int


@dataclass(frozen=True)
class SpuriousDeltaMetric:
    """Twin findings absent from the hardened base."""

    scanner_id: int
    case_id: int
    delta_count: int
    delta_keys: tuple[tuple[str, str | None, str, int | None, int | None], ...]


@dataclass(frozen=True)
class JaccardOverlapMetric:
    """Pairwise Jaccard overlap over the shared evaluable case universe."""

    scanner_a_id: int
    scanner_b_id: int
    weakness_class: str
    tolerance: str
    shared_evaluable_cases: int
    intersection_count: int
    union_count: int
    jaccard: float | None


@dataclass(frozen=True)
class KappaQuestionResult:
    """Cohen's kappa for one audit question, with and without 'unsure'."""

    question: str
    reviewed_count: int
    disagreements: int
    kappa_with_unsure: float | None
    unsure_share: float | None
    reviewed_without_unsure: int
    disagreements_without_unsure: int
    kappa_without_unsure: float | None


@dataclass(frozen=True)
class ExecutionStatsMetric:
    """Execution reliability and runtime distribution across all 7 §6.7 statuses."""

    attempted: int
    completed: int
    completed_with_findings: int
    completed_zero_findings: int
    unsupported: int
    skipped: int
    failed: int
    timed_out: int
    incomplete: int
    success_rate: float | None
    median_runtime_ms: float | None
    p95_runtime_ms: float | None


@dataclass(frozen=True)
class SensitivityEntry:
    """Single tolerance slice in sensitivity analysis."""

    tolerance: str
    is_primary: bool
    recall: RecallMetric
    twin_control: TwinControlMetric
