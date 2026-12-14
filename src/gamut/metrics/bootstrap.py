"""Base-workflow cluster-bootstrap 95% confidence interval (§6.9)."""

from __future__ import annotations

import math
import random
from collections import defaultdict

from gamut.metrics.models import BootstrapInterval

DEFAULT_BOOTSTRAP_REPLICATES = 1000
DEFAULT_BOOTSTRAP_SEED = 42


def _percentile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        raise ValueError("Cannot compute percentile of empty list")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def cluster_bootstrap_recall(
    observations: list[tuple[int, bool]],
    *,
    replicates: int = DEFAULT_BOOTSTRAP_REPLICATES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> BootstrapInterval:
    """Resample base-workflow clusters with replacement and compute 95% percentile interval."""
    if replicates < 1:
        raise ValueError("replicates must be >= 1")
    if not observations:
        return BootstrapInterval(
            clusters=0,
            observations=0,
            replicates=replicates,
            seed=seed,
            method="cluster_percentile_95",
            estimate=None,
            lower=None,
            upper=None,
        )

    clusters_map: dict[int, list[bool]] = defaultdict(list)
    for wf_id, detected in observations:
        clusters_map[wf_id].append(detected)

    cluster_ids = sorted(clusters_map.keys())
    k = len(cluster_ids)
    total_obs = len(observations)
    point = sum(1 for _, d in observations if d) / total_obs

    rng = random.Random(seed)
    boot_rates: list[float] = []
    for _ in range(replicates):
        sampled_ids = rng.choices(cluster_ids, k=k)
        tp = 0
        n = 0
        for cid in sampled_ids:
            outcomes = clusters_map[cid]
            n += len(outcomes)
            tp += sum(1 for d in outcomes if d)
        if n > 0:
            boot_rates.append(tp / n)

    boot_rates.sort()
    return BootstrapInterval(
        clusters=k,
        observations=total_obs,
        replicates=replicates,
        seed=seed,
        method="cluster_percentile_95",
        estimate=point,
        lower=_percentile(boot_rates, 0.025),
        upper=_percentile(boot_rates, 0.975),
    )
