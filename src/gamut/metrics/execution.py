"""Execution success rate and runtime distribution (§6.9)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from gamut.metrics.models import ExecutionStatsMetric


@dataclass(frozen=True)
class ExecutionObservation:
    """Minimal execution record for reliability and runtime metrics."""

    status: str
    runtime_ms: int


def _percentile(sorted_vals: list[int], q: float) -> float:
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = q * (len(sorted_vals) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return float(sorted_vals[lo])
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def compute_execution_stats(observations: list[ExecutionObservation]) -> ExecutionStatsMetric:
    """Compute execution_success = completed / attempted plus median & p95 runtime."""
    attempted = len(observations)
    c_find = sum(1 for o in observations if o.status == "completed_with_findings")
    c_zero = sum(1 for o in observations if o.status == "completed_zero_findings")
    completed = c_find + c_zero
    unsup = sum(1 for o in observations if o.status == "unsupported")
    skipped = sum(1 for o in observations if o.status == "skipped")
    failed = sum(1 for o in observations if o.status == "failed")
    timed_out = sum(1 for o in observations if o.status == "timed_out")
    incomplete = sum(1 for o in observations if o.status == "incomplete")

    success_rate = (completed / attempted) if attempted > 0 else None
    completed_runtimes = sorted(
        o.runtime_ms
        for o in observations
        if o.status in ("completed_with_findings", "completed_zero_findings")
    )
    med = _percentile(completed_runtimes, 0.50) if completed_runtimes else None
    p95 = _percentile(completed_runtimes, 0.95) if completed_runtimes else None

    return ExecutionStatsMetric(
        attempted=attempted,
        completed=completed,
        completed_with_findings=c_find,
        completed_zero_findings=c_zero,
        unsupported=unsup,
        skipped=skipped,
        failed=failed,
        timed_out=timed_out,
        incomplete=incomplete,
        success_rate=success_rate,
        median_runtime_ms=med,
        p95_runtime_ms=p95,
    )
