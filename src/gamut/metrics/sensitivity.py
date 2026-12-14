"""Matching-tolerance sensitivity analysis (§6.8, §6.9)."""

from __future__ import annotations

from gamut.match.models import ALLOWED_TOLERANCES
from gamut.metrics.bootstrap import DEFAULT_BOOTSTRAP_REPLICATES, DEFAULT_BOOTSTRAP_SEED
from gamut.metrics.controls import compute_twin_control_pass
from gamut.metrics.models import SensitivityEntry
from gamut.metrics.recall import MatchObservation, compute_class_recall


def compare_tolerances(
    observations: list[MatchObservation],
    *,
    scanner_id: int,
    weakness_class: str,
    evaluable: bool = True,
    replicates: int = DEFAULT_BOOTSTRAP_REPLICATES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
) -> list[SensitivityEntry]:
    """Compare strict primary ('overlap') against secondary tolerances."""
    entries: list[SensitivityEntry] = []
    for tol in ALLOWED_TOLERANCES:
        rec = compute_class_recall(
            observations,
            scanner_id=scanner_id,
            weakness_class=weakness_class,
            tolerance=tol,
            evaluable=evaluable,
            replicates=replicates,
            seed=seed,
        )
        twin = compute_twin_control_pass(
            observations,
            scanner_id=scanner_id,
            weakness_class=weakness_class,
            tolerance=tol,
        )
        entries.append(
            SensitivityEntry(
                tolerance=tol,
                is_primary=(tol == "overlap"),
                recall=rec,
                twin_control=twin,
            )
        )
    return entries
