"""Twin-control pass rate and spurious delta metrics (§6.9)."""

from __future__ import annotations

from gamut.match.matcher import normalise_match_path
from gamut.match.models import FindingRecord
from gamut.metrics.models import SpuriousDeltaMetric, TwinControlMetric
from gamut.metrics.recall import EVALUABLE_OUTCOMES, MatchObservation


def compute_twin_control_pass(
    observations: list[MatchObservation],
    *,
    scanner_id: int,
    weakness_class: str,
    tolerance: str,
) -> TwinControlMetric:
    """Compute twin-control pass rate (evaluable twins clean for seeded class/region)."""
    filtered = [
        o
        for o in observations
        if o.scanner_id == scanner_id
        and o.weakness_class == weakness_class
        and o.tolerance == tolerance
    ]
    excl_unsup = sum(1 for o in filtered if o.outcome == "unsupported")
    excl_fail = sum(1 for o in filtered if o.outcome == "failed_or_timed_out")
    eval_obs = [o for o in filtered if o.outcome in EVALUABLE_OUTCOMES]
    denom = len(eval_obs)
    passed = sum(1 for o in eval_obs if o.outcome != "spurious_on_twin")
    rate = (passed / denom) if denom > 0 else None
    display = f"{passed}/{denom} ({rate * 100:.1f}%)" if rate is not None else "0/0 (N/A)"
    return TwinControlMetric(
        scanner_id=scanner_id,
        weakness_class=weakness_class,
        tolerance=tolerance,
        passed=passed,
        denominator=denom,
        pass_rate=rate,
        display=display,
        excluded_unsupported=excl_unsup,
        excluded_failed_or_timed_out=excl_fail,
    )


def _finding_key(f: FindingRecord) -> tuple[str, str | None, str, int | None, int | None]:
    return (
        f.rule_id,
        f.mapped_class,
        normalise_match_path(f.file),
        f.line_start,
        f.line_end,
    )


def compute_spurious_delta(
    *,
    scanner_id: int,
    case_id: int,
    twin_findings: list[FindingRecord],
    hardened_findings: list[FindingRecord],
) -> SpuriousDeltaMetric:
    """Compute findings on the twin that are absent from the hardened base."""
    hardened_keys = {_finding_key(f) for f in hardened_findings}
    twin_keys = {_finding_key(f) for f in twin_findings}
    delta = tuple(sorted(twin_keys - hardened_keys, key=str))
    return SpuriousDeltaMetric(
        scanner_id=scanner_id,
        case_id=case_id,
        delta_count=len(delta),
        delta_keys=delta,
    )
