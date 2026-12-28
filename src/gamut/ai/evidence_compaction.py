"""Deterministic, lossless-where-possible evidence compaction for Stage 1 (§14)."""

from __future__ import annotations

import json
from typing import Any

from gamut.ai.schemas import EvidenceError

COMPACT_EVIDENCE_ITEM_BUDGET_BYTES = 45000


def serialized_utf8_bytes(payload: Any) -> int:
    """Measure compact UTF-8 JSON byte length matching production prompt serialization."""
    return len(
        json.dumps(payload, ensure_ascii=True, separators=(",", ":"), default=str).encode("utf-8")
    )


def compact_part_a_metrics(
    raw: dict[str, Any],
    *,
    max_bytes: int = COMPACT_EVIDENCE_ITEM_BUDGET_BYTES,
) -> tuple[dict[str, Any], list[str], bool]:
    """Return `(payload, omitted_sections, partial)` guaranteed <= `max_bytes` if possible."""
    if serialized_utf8_bytes(raw) <= max_bytes:
        return raw, [], False

    omitted: list[str] = []
    projected: dict[str, Any] = {
        "part": raw.get("part", "A"),
        "experiment_id": raw.get("experiment_id"),
        "included_scanner_ids": list(raw.get("included_scanner_ids") or []),
        "unexecuted_scanners": list(raw.get("unexecuted_scanners") or []),
        "tolerance": raw.get("tolerance"),
        "bootstrap_config": raw.get("bootstrap_config"),
        "recall": list(raw.get("recall") or []),
        "twin_control": list(raw.get("twin_control") or []),
        "execution": raw.get("execution"),
    }
    if "sensitivity" in raw:
        omitted.append("sensitivity")
    if "jaccard_overlap" in raw:
        omitted.append("jaccard_overlap")

    projected["partial"] = True
    projected["omitted_sections"] = list(omitted)
    if serialized_utf8_bytes(projected) <= max_bytes:
        return projected, omitted, True

    # Tier 2: omit bootstrap_95 intervals while preserving numerators/denominators/wilson_95
    compact_recall = []
    for row in projected["recall"]:
        if isinstance(row, dict):
            compact_recall.append(
                {k: v for k, v in row.items() if k != "bootstrap_95"}
            )
    projected["recall"] = compact_recall
    if "recall_bootstrap_95" not in omitted:
        omitted.append("recall_bootstrap_95")
    projected["omitted_sections"] = list(omitted)
    if serialized_utf8_bytes(projected) <= max_bytes:
        return projected, omitted, True

    # Tier 3: omit twin_control detail if still over budget
    if projected.get("twin_control"):
        projected["twin_control"] = []
        omitted.append("twin_control")
        projected["omitted_sections"] = list(omitted)
        if serialized_utf8_bytes(projected) <= max_bytes:
            return projected, omitted, True

    # Tier 4: deterministically slice recall rows and record exact omitted count
    all_rows = list(projected["recall"])
    kept_rows: list[dict[str, Any]] = []
    for row in all_rows:
        candidate = {
            **projected,
            "recall": [*kept_rows, row],
            "omitted_recall_rows": len(all_rows) - len(kept_rows) - 1,
        }
        if serialized_utf8_bytes(candidate) > max_bytes:
            break
        kept_rows.append(row)

    projected["recall"] = kept_rows
    projected["omitted_recall_rows"] = len(all_rows) - len(kept_rows)
    if "recall_rows_paginated" not in omitted:
        omitted.append("recall_rows_paginated")
    projected["omitted_sections"] = list(omitted)

    if serialized_utf8_bytes(projected) > max_bytes:
        raise EvidenceError(
            "evidence_too_large",
            413,
            f"Compacted Part A metrics still exceed {max_bytes} bytes.",
            {"max_bytes": max_bytes},
        )
    return projected, omitted, True


def compact_part_b_metrics(
    raw: dict[str, Any],
    *,
    max_bytes: int = COMPACT_EVIDENCE_ITEM_BUDGET_BYTES,
) -> tuple[dict[str, Any], list[str], bool]:
    """Compact Part B metrics deterministically if payload exceeds `max_bytes`."""
    if serialized_utf8_bytes(raw) <= max_bytes:
        return raw, [], False

    omitted: list[str] = []
    projected = dict(raw)
    if "pairwise_class_jaccard" in projected:
        projected.pop("pairwise_class_jaccard", None)
        omitted.append("pairwise_class_jaccard")
    projected["partial"] = True
    projected["omitted_sections"] = list(omitted)
    if serialized_utf8_bytes(projected) <= max_bytes:
        return projected, omitted, True

    if "pairwise_workflow_jaccard" in projected:
        projected.pop("pairwise_workflow_jaccard", None)
        omitted.append("pairwise_workflow_jaccard")
    projected["omitted_sections"] = list(omitted)
    if serialized_utf8_bytes(projected) <= max_bytes:
        return projected, omitted, True

    raise EvidenceError(
        "evidence_too_large",
        413,
        f"Compacted Part B metrics still exceed {max_bytes} bytes.",
        {"max_bytes": max_bytes},
    )


def compact_comparison_payload(
    comp_payload: dict[str, Any],
    *,
    max_bytes: int = COMPACT_EVIDENCE_ITEM_BUDGET_BYTES,
) -> tuple[dict[str, Any], list[str], bool]:
    """Compact Part A/B comparison payload deterministically if it exceeds `max_bytes`."""
    if serialized_utf8_bytes(comp_payload) <= max_bytes:
        return comp_payload, [], False

    omitted: list[str] = []
    projected = dict(comp_payload)
    if "recall" in projected and isinstance(projected["recall"], list):
        projected["recall"] = [
            {k: v for k, v in r.items() if k != "bootstrap_95"}
            if isinstance(r, dict)
            else r
            for r in projected["recall"]
        ]
        omitted.append("recall_bootstrap_95")
    if "capabilities" in projected and serialized_utf8_bytes(projected) > max_bytes:
        projected["capabilities"] = []
        omitted.append("capabilities")
    projected["partial"] = True
    projected["omitted_sections"] = list(omitted)

    if serialized_utf8_bytes(projected) <= max_bytes:
        return projected, omitted, True

    raise EvidenceError(
        "evidence_too_large",
        413,
        f"Compacted comparison payload still exceeds {max_bytes} bytes.",
        {"max_bytes": max_bytes},
    )
