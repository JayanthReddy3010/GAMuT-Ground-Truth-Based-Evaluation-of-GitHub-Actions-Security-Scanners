"""Stage 4.1 unified, deterministic, question-aware evidence budgeting."""

from __future__ import annotations

import copy
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.evidence import MAX_BUNDLE_BYTES
from gamut.ai.evidence_compaction import serialized_utf8_bytes
from gamut.ai.focus_contracts import FocusResolutionResult
from gamut.ai.reporting import is_structured_report_request

QuestionKindLiteral = Literal[
    "count",
    "recall",
    "comparison",
    "disagreement",
    "corpus",
    "case_detail",
    "workflow_detail",
    "limitations",
    "methodology",
    "dashboard_overview",
    "report",
]

EvidencePriorityLiteral = Literal["critical", "high", "medium", "low"]


class EvidenceSelectionItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool_name: str = Field(..., min_length=1, max_length=64)
    priority: EvidencePriorityLiteral
    raw_bytes: int = Field(..., ge=0)
    selected_bytes: int = Field(..., ge=0)
    partial: bool = False
    omitted_sections: list[str] = Field(default_factory=list)
    omitted_reason: str | None = None


class EvidenceBudgetResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_kind: QuestionKindLiteral
    max_bundle_bytes: int = Field(default=MAX_BUNDLE_BYTES, ge=1, le=MAX_BUNDLE_BYTES)
    total_raw_bytes: int = Field(..., ge=0)
    total_selected_bytes: int = Field(..., ge=0)
    partial: bool = False
    omitted_sections: list[str] = Field(default_factory=list)
    selected_payloads: list[dict[str, Any]] = Field(default_factory=list)
    selection_items: list[EvidenceSelectionItem] = Field(default_factory=list)
    critical_metadata_preserved: bool = True


_COUNT_Q_RE = re.compile(
    r"\b(?:how\s+many|total\s+number|count\s+of|number\s+of)\b", re.IGNORECASE
)
_LIMITATION_Q_RE = re.compile(
    r"\b(?:limitations?|caveats?|cannot|can\s+this\s+corpus|establish\s+recall|"
    r"calculate\s+recall|false[- ]positive|difference\s+between|why\s+are)\b",
    re.IGNORECASE,
)
_DISAGREE_Q_RE = re.compile(r"\b(?:disagree|differ|mismatch|conflict)\b", re.IGNORECASE)
_COMPARE_Q_RE = re.compile(r"\b(?:compare|comparison|versus|vs\.?|better\s+than)\b", re.IGNORECASE)
_COMPARE_FOLLOWUP_RE = re.compile(r"\b(?:they|them|both|either)\b", re.IGNORECASE)
_RECALL_Q_RE = re.compile(
    r"\b(?:recall|highest\s+recall|perform(?:ance)?|detected|detection\s+rate|"
    r"miss(?:ed)?|winner|best)\b",
    re.IGNORECASE,
)
_CASE_Q_RE = re.compile(r"\bcase\s*#?\s*\d+\b|\bthose\s+cases\b", re.IGNORECASE)
_WORKFLOW_Q_RE = re.compile(r"\bworkflow\s*#?\s*\d+\b", re.IGNORECASE)
_CORPUS_Q_RE = re.compile(
    r"\b(?:corpus|jaccard|native\s+findings?|real-world|part\s*b)\b", re.IGNORECASE
)


def classify_question_kind(
    question: str,
    *,
    resolved: ResolvedChatContext,
    focus_res: FocusResolutionResult | None = None,
) -> QuestionKindLiteral:
    """Deterministically classify user question for evidence selection and answer checks."""
    q = question.strip()
    if is_structured_report_request(q):
        return "report"
    if _CASE_Q_RE.search(q) or resolved.case_id is not None:
        return "case_detail"
    if _WORKFLOW_Q_RE.search(q) or resolved.workflow_id is not None:
        return "workflow_detail"
    if _DISAGREE_Q_RE.search(q):
        return "disagreement"
    if _LIMITATION_Q_RE.search(q):
        return "limitations"
    if _COMPARE_Q_RE.search(q) or (
        focus_res is not None
        and focus_res.focus.comparison is not None
        and _COMPARE_FOLLOWUP_RE.search(q)
    ):
        return "comparison"
    if _COUNT_Q_RE.search(q):
        return "count"
    if _RECALL_Q_RE.search(q):
        return "recall"
    if _CORPUS_Q_RE.search(q) or resolved.dashboard_id == "corpus":
        return "corpus"
    if "how does" in q.lower() or "what does" in q.lower() or "mean" in q.lower():
        return "methodology"
    return "dashboard_overview"


def _infer_tool_name(payload: dict[str, Any]) -> str:
    if "scanner_a" in payload and "scanner_b" in payload:
        return "get_scanner_disagreements"
    if "cells" in payload:
        return "get_scanner_class_matrix"
    if "accepted_case_count" in payload:
        return "get_benchmark_overview"
    if "total_native_findings" in payload:
        return "get_corpus_overview"
    if "retrieval_mode" in payload and "items" in payload:
        return "search_hybrid_evidence"
    return "search_cases_or_findings"


def _priority_for_payload(
    tool_name: str,
    question_kind: QuestionKindLiteral,
) -> EvidencePriorityLiteral:
    if question_kind in ("case_detail", "workflow_detail") and tool_name in (
        "search_cases_or_findings",
        "get_scanner_disagreements",
    ):
        return "critical"
    if question_kind == "disagreement" and tool_name == "get_scanner_disagreements":
        return "critical"
    if question_kind == "comparison" and tool_name in (
        "get_scanner_class_matrix",
        "get_scanner_disagreements",
        "get_corpus_overview",
    ):
        return "critical"
    if question_kind == "recall" and tool_name in (
        "get_scanner_class_matrix",
        "get_benchmark_overview",
    ):
        return "critical"
    if question_kind == "corpus" and tool_name == "get_corpus_overview":
        return "critical"
    if question_kind == "report" and tool_name in (
        "get_benchmark_overview",
        "get_scanner_class_matrix",
        "get_scanner_disagreements",
        "get_corpus_overview",
    ):
        return "critical"
    if question_kind in ("count", "dashboard_overview", "limitations", "methodology"):
        if tool_name in ("get_benchmark_overview", "get_corpus_overview"):
            return "critical"
    return "high"


def _compact_payload_for_question(
    payload: dict[str, Any],
    *,
    tool_name: str,
    question_kind: QuestionKindLiteral,
    focused_scanners: set[str],
    focused_classes: set[str],
    target_bytes: int,
) -> tuple[dict[str, Any], list[str], bool]:
    """Deterministically trim lower-priority details while preserving scientific metadata."""
    cur = copy.deepcopy(payload)
    omitted: list[str] = list(cur.get("omitted_sections") or [])
    partial = bool(cur.get("partial", False))

    if serialized_utf8_bytes(cur) <= target_bytes:
        return cur, omitted, partial

    # 1. Drop optional arrays if over budget, preserving experiment/tolerance/scope metadata
    if tool_name == "get_scanner_class_matrix":
        cells = list(cur.get("cells") or [])
        if focused_scanners or focused_classes:
            filtered = [
                c
                for c in cells
                if (
                    not focused_scanners
                    or str(c.get("scanner_name", "")).lower() in focused_scanners
                )
                and (
                    not focused_classes
                    or str(c.get("weakness_class", "")).lower() in focused_classes
                )
            ]
            if filtered and len(filtered) < len(cells):
                cur["cells"] = filtered
                partial = True
                if "unfocused_matrix_cells" not in omitted:
                    omitted.append("unfocused_matrix_cells")
        if serialized_utf8_bytes(cur) > target_bytes and cur.get("twin_controls"):
            cur["twin_controls"] = []
            partial = True
            if "twin_controls" not in omitted:
                omitted.append("twin_controls")
        if serialized_utf8_bytes(cur) > target_bytes:
            kept_cells: list[dict[str, Any]] = []
            for cell in cur.get("cells") or []:
                c_slim = {k: v for k, v in cell.items() if k != "bootstrap_95"}
                cand = {**cur, "cells": [*kept_cells, c_slim], "partial": True}
                if serialized_utf8_bytes(cand) > target_bytes:
                    break
                kept_cells.append(c_slim)
            cur["cells"] = kept_cells
            partial = True
            if "matrix_cells_budgeted" not in omitted:
                omitted.append("matrix_cells_budgeted")

    elif tool_name == "get_corpus_overview":
        if serialized_utf8_bytes(cur) > target_bytes and cur.get("pairwise_workflow_jaccard"):
            if question_kind not in ("comparison", "disagreement"):
                cur["pairwise_workflow_jaccard"] = []
                partial = True
                if "pairwise_workflow_jaccard" not in omitted:
                    omitted.append("pairwise_workflow_jaccard")
            else:
                kept_pw = []
                for pw in cur.get("pairwise_workflow_jaccard") or []:
                    sa = str(pw.get("scanner_a", "")).lower()
                    sb = str(pw.get("scanner_b", "")).lower()
                    if focused_scanners and not (
                        sa in focused_scanners and sb in focused_scanners
                    ):
                        continue
                    cand = {**cur, "pairwise_workflow_jaccard": [*kept_pw, pw], "partial": True}
                    if serialized_utf8_bytes(cand) > target_bytes:
                        break
                    kept_pw.append(pw)
                cur["pairwise_workflow_jaccard"] = kept_pw
                partial = True
                if "pairwise_workflow_jaccard_filtered" not in omitted:
                    omitted.append("pairwise_workflow_jaccard_filtered")

    elif tool_name in (
        "get_scanner_disagreements",
        "search_cases_or_findings",
        "search_hybrid_evidence",
    ):
        items = list(cur.get("items") or [])
        kept_items: list[dict[str, Any]] = []
        for it in items:
            cand = {**cur, "items": [*kept_items, it], "partial": True}
            if serialized_utf8_bytes(cand) > target_bytes:
                break
            kept_items.append(it)
        if len(kept_items) < len(items):
            cur["items"] = kept_items
            partial = True
            if "items_budgeted" not in omitted:
                omitted.append("items_budgeted")

    elif tool_name == "get_benchmark_overview":
        if serialized_utf8_bytes(cur) > target_bytes and focused_scanners:
            sc_rows = list(cur.get("scanners") or [])
            kept_sc = [
                r
                for r in sc_rows
                if str(r.get("scanner_name", "")).lower() in focused_scanners
            ]
            if kept_sc and len(kept_sc) < len(sc_rows):
                cur["scanners"] = kept_sc
                partial = True
                if "unfocused_scanners" not in omitted:
                    omitted.append("unfocused_scanners")

    cur["partial"] = partial
    if omitted:
        cur["omitted_sections"] = omitted
    return cur, omitted, partial


def select_and_budget_evidence(
    question: str,
    payloads: list[dict[str, Any]],
    *,
    resolved: ResolvedChatContext,
    focus_res: FocusResolutionResult | None = None,
    max_bundle_bytes: int = MAX_BUNDLE_BYTES,
) -> EvidenceBudgetResult:
    """Select and deterministically budget Evidence API payloads within max_bundle_bytes."""
    capped_limit = min(max_bundle_bytes, MAX_BUNDLE_BYTES)
    q_kind = classify_question_kind(question, resolved=resolved, focus_res=focus_res)
    focused_scanners: set[str] = set()
    focused_classes: set[str] = set()
    if focus_res is not None:
        focused_scanners = {s.label.lower() for s in focus_res.focus.scanners}
        focused_classes = {w.lower() for w in focus_res.focus.weakness_classes}

    # Deduplicate identical serialized payloads deterministically
    unique_payloads: list[dict[str, Any]] = []
    seen_hashes: set[str] = set()
    total_raw = 0
    for p in payloads:
        if not isinstance(p, dict):
            continue
        raw_b = serialized_utf8_bytes(p)
        total_raw += raw_b
        key = repr(sorted(p.keys())) + f":{raw_b}"
        if key in seen_hashes and raw_b > 0:
            # Check exact equality before dropping
            if any(u == p for u in unique_payloads):
                continue
        seen_hashes.add(key)
        unique_payloads.append(p)

    # Sort by priority (critical -> high -> medium -> low) preserving original relative order
    prio_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    ranked: list[tuple[int, int, str, EvidencePriorityLiteral, dict[str, Any]]] = []
    for idx, p in enumerate(unique_payloads):
        tname = _infer_tool_name(p)
        prio = _priority_for_payload(tname, q_kind)
        ranked.append((prio_rank[prio], idx, tname, prio, p))
    ranked.sort(key=lambda x: (x[0], x[1]))

    selected: list[dict[str, Any]] = []
    items: list[EvidenceSelectionItem] = []
    all_omitted: list[str] = []
    any_partial = False
    used_bytes = 0

    for _rank, _idx, tname, prio, p in ranked:
        raw_b = serialized_utf8_bytes(p)
        remaining = capped_limit - used_bytes
        if remaining <= 256:
            any_partial = True
            om = f"omitted_payload:{tname}"
            if om not in all_omitted:
                all_omitted.append(om)
            items.append(
                EvidenceSelectionItem(
                    tool_name=tname,
                    priority=prio,
                    raw_bytes=raw_b,
                    selected_bytes=0,
                    partial=True,
                    omitted_sections=[om],
                    omitted_reason="bundle_byte_budget_exhausted",
                )
            )
            continue

        compacted, om_secs, is_part = _compact_payload_for_question(
            p,
            tool_name=tname,
            question_kind=q_kind,
            focused_scanners=focused_scanners,
            focused_classes=focused_classes,
            target_bytes=remaining,
        )
        sel_b = serialized_utf8_bytes(compacted)
        if used_bytes + sel_b > capped_limit:
            any_partial = True
            om = f"omitted_payload:{tname}"
            if om not in all_omitted:
                all_omitted.append(om)
            items.append(
                EvidenceSelectionItem(
                    tool_name=tname,
                    priority=prio,
                    raw_bytes=raw_b,
                    selected_bytes=0,
                    partial=True,
                    omitted_sections=[om],
                    omitted_reason="exceeded_remaining_budget",
                )
            )
            continue

        selected.append(compacted)
        used_bytes += sel_b
        any_partial = any_partial or is_part
        for s in om_secs:
            if s not in all_omitted:
                all_omitted.append(s)
        items.append(
            EvidenceSelectionItem(
                tool_name=tname,
                priority=prio,
                raw_bytes=raw_b,
                selected_bytes=sel_b,
                partial=is_part,
                omitted_sections=om_secs,
            )
        )

    critical_ok = all(
        ("experiment" in p or "scope" in p or "tolerance" in p) for p in selected
    )
    return EvidenceBudgetResult(
        question_kind=q_kind,
        max_bundle_bytes=capped_limit,
        total_raw_bytes=total_raw,
        total_selected_bytes=used_bytes,
        partial=any_partial,
        omitted_sections=all_omitted,
        selected_payloads=selected,
        selection_items=items,
        critical_metadata_preserved=critical_ok,
    )
