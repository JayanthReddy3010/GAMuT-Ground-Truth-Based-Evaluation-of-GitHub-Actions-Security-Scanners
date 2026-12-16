"""Wilson 95% score confidence interval (§6.9)."""

from __future__ import annotations

import math

from gamut.metrics.models import WilsonInterval


def wilson_interval(tp: int, n: int, z: float = 1.96) -> WilsonInterval:
    """Compute exact Wilson score interval for tp/n; returns None bounds when n == 0."""
    if tp < 0 or n < 0 or tp > n:
        raise ValueError(f"Invalid binomial counts: tp={tp}, n={n}")
    if n == 0:
        return WilsonInterval(
            numerator=0,
            denominator=0,
            estimate=None,
            lower=None,
            upper=None,
            z=z,
        )

    p = tp / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = p + z2 / (2.0 * n)
    margin = z * math.sqrt((p * (1.0 - p)) / n + z2 / (4.0 * n * n))
    low = max(0.0, (center - margin) / denom)
    high = min(1.0, (center + margin) / denom)
    return WilsonInterval(
        numerator=tp,
        denominator=n,
        estimate=p,
        lower=low,
        upper=high,
        z=z,
    )
