"""Numeric-claim extractor and verifier for AI-generated result narratives (§10)."""

from __future__ import annotations

import math
import re
from typing import Any

_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_.-])(-?\d+(?:\.\d+)?)(%?)")


def collect_allowed_numbers(data: Any, *, _out: set[float] | None = None) -> set[float]:
    """Recursively collect all numeric values (and derived percentages) from metric JSON."""
    out = _out if _out is not None else set()
    if isinstance(data, bool):
        return out
    if isinstance(data, (int, float)) and math.isfinite(float(data)):
        val = float(data)
        out.add(val)
        out.add(round(val, 1))
        out.add(round(val, 2))
        if 0.0 <= val <= 1.0:
            pct = val * 100.0
            out.add(pct)
            out.add(round(pct, 1))
            out.add(round(pct, 2))
            out.add(float(round(pct)))
        return out
    if isinstance(data, dict):
        for v in data.values():
            collect_allowed_numbers(v, _out=out)
    elif isinstance(data, list):
        for item in data:
            collect_allowed_numbers(item, _out=out)
    return out


def extract_numbers_from_text(text: str) -> list[float]:
    """Extract numeric claims from narrative text."""
    nums: list[float] = []
    for raw_num, _pct in _NUMBER_RE.findall(text):
        try:
            nums.append(float(raw_num))
        except ValueError:
            continue
    return nums


def verify_narrative_numbers(narrative: str, metric_data: Any) -> dict[str, Any]:
    """Verify every numeric claim in `narrative` appears in `metric_data`."""
    allowed = collect_allowed_numbers(metric_data)
    extracted = extract_numbers_from_text(narrative)
    unsupported: list[float] = []
    for num in extracted:
        if any(math.isclose(num, cand, rel_tol=0.0, abs_tol=0.05) for cand in allowed):
            continue
        unsupported.append(num)
    return {
        "passed": len(unsupported) == 0,
        "checked_count": len(extracted),
        "extracted_numbers": extracted,
        "unsupported_numbers": unsupported,
    }
