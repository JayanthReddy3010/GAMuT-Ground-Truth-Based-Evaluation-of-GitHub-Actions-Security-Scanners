"""Stage 7 bounded, evidence-grounded structured report builder."""

from __future__ import annotations

import hashlib
import re
from typing import Any, Literal

from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.evidence_compaction import serialized_utf8_bytes
from gamut.ai.report_contracts import (
    MAX_REPORT_BYTES,
    MAX_REPORT_EVIDENCE_REFS,
    MAX_REPORT_LIMITATIONS,
    MAX_REPORT_SECTION_CHARS,
    MAX_REPORT_SECTIONS,
    MAX_REPORT_TABLE_ROWS,
    MAX_REPORT_TITLE_CHARS,
    AnalyticalReport,
    ReportScope,
    ReportSection,
    ReportSectionKind,
    ReportTable,
)

_EXPLICIT_REPORT_RE = re.compile(
    r"(?:\b(?:generate|write|produce|create|build|prepare|give\s+me|draft)\s+"
    r"(?:an?\s+)?(?:structured\s+|analytical\s+|detailed\s+|comprehensive\s+|"
    r"benchmark\s+|corpus\s+|comparison\s+|coverage\s+|disagreement\s+|"
    r"scanner[- ]class\s+(?:coverage\s+)?|scanner\s+|executive\s+)?report\b|"
    r"\b(?:structured|analytical|benchmark|corpus|comparison|coverage|disagreement)\s+report\b)",
    re.IGNORECASE,
)

_HEADING_SPLIT_RE = re.compile(r"^#{1,3}\s+(.+?)\s*$", re.MULTILINE)


def is_structured_report_request(question: str) -> bool:
    """Return True only when the user explicitly requests a structured analytical report."""
    q = question.strip()
    if not q:
        return False
    return bool(_EXPLICIT_REPORT_RE.search(q))


def _infer_scope(
    resolved: ResolvedChatContext,
    evidence_payloads: list[dict[str, Any]],
) -> ReportScope:
    has_a = any(isinstance(p, dict) and p.get("scope") == "part_a" for p in evidence_payloads)
    has_b = any(isinstance(p, dict) and p.get("scope") == "part_b" for p in evidence_payloads)
    has_disagree = any(
        isinstance(p, dict) and "scanner_a" in p and "items" in p for p in evidence_payloads
    )
    if has_a and has_b:
        return "cross_dashboard"
    if has_disagree or resolved.dashboard_id == "scanners":
        return "scanner_comparison"
    if resolved.case_id is not None:
        return "case_analysis"
    if has_b or resolved.dashboard_id == "corpus":
        return "part_b"
    if has_a or resolved.dashboard_id == "benchmark":
        return "part_a"
    return "methodology"


def _infer_title(scope: ReportScope, resolved: ResolvedChatContext) -> str:
    if scope == "part_a":
        exp_sfx = f" (Experiment #{resolved.experiment_id})" if resolved.experiment_id else ""
        return f"Controlled Benchmark Analytical Report{exp_sfx}"[:MAX_REPORT_TITLE_CHARS]
    if scope == "part_b":
        exp_sfx = f" (Experiment #{resolved.experiment_id})" if resolved.experiment_id else ""
        return f"Real-World Corpus Analytical Report{exp_sfx}"[:MAX_REPORT_TITLE_CHARS]
    if scope == "cross_dashboard":
        return "Cross-Dashboard Analytical Report (Controlled Benchmark & Real-World Corpus)"
    if scope == "scanner_comparison":
        return "Scanner Comparison & Disagreement Analytical Report"
    if scope == "case_analysis":
        cid = f" #{resolved.case_id}" if resolved.case_id else ""
        return f"Benchmark Case{cid} Analytical Report"
    return "GAMuT Methodology & Evidence Analytical Report"


def _classify_heading(heading: str) -> ReportSectionKind:
    h = heading.lower()
    if "executive" in h or "summary" in h or "overview" in h:
        return "executive_summary"
    if "scope" in h or "method" in h:
        return "scope_and_methodology"
    if "compar" in h or "disagree" in h:
        return "comparative_analysis"
    if "ground" in h or "interpretation" in h or "false" in h:
        return "ground_truth_interpretation"
    if "limit" in h or "caveat" in h or "uncertainty" in h:
        return "limitations"
    if "reference" in h or "citation" in h:
        return "evidence_references"
    if "conclu" in h:
        return "conclusion"
    return "deterministic_findings"


def _extract_tables_from_payloads(evidence_payloads: list[dict[str, Any]]) -> list[ReportTable]:
    tables: list[ReportTable] = []
    for p in evidence_payloads:
        if not isinstance(p, dict):
            continue
        if "accepted_case_count" in p and "scanners" in p and (p.get("scanners") or []):
            rows: list[list[str]] = []
            for r in (p.get("scanners") or [])[:MAX_REPORT_TABLE_ROWS]:
                recall = r.get("micro_evaluable_recall")
                recall_str = (
                    f"{round(float(recall) * 100, 2)}%"
                    if recall is not None
                    else "undefined"
                )
                rows.append(
                    [
                        str(r.get("scanner_name", "")),
                        str(r.get("total_tp", 0)),
                        str(r.get("total_evaluable_denominator", 0)),
                        recall_str,
                        str(r.get("evaluable_classes", 0)),
                    ]
                )
            tables.append(
                ReportTable(
                    caption=(
                        f"Controlled Benchmark Per-Scanner Micro-Evaluable Summary "
                        f"(tolerance: {p.get('tolerance', 'overlap')})"
                    ),
                    columns=["Scanner", "TP", "Evaluable Denom", "Micro-Recall", "Classes"],
                    rows=rows,
                )
            )
        elif "cells" in p and (p.get("cells") or []):
            rows = []
            for c in (p.get("cells") or [])[:MAX_REPORT_TABLE_ROWS]:
                rec = c.get("recall")
                rec_str = f"{round(float(rec) * 100, 2)}%" if rec is not None else "n/a"
                rows.append(
                    [
                        str(c.get("scanner_name", "")),
                        str(c.get("weakness_class", "")),
                        str(c.get("capability_level", "")),
                        f"{c.get('tp', 0)}/{c.get('denominator', 0)}",
                        rec_str,
                    ]
                )
            tables.append(
                ReportTable(
                    caption=(
                        f"Capability-Gated Scanner-by-Class Recall "
                        f"(tolerance: {p.get('tolerance', 'overlap')})"
                    ),
                    columns=["Scanner", "Class", "Capability", "TP/Denom", "Recall"],
                    rows=rows,
                )
            )
        elif "total_native_findings" in p and "scanners" in p and (p.get("scanners") or []):
            rows = []
            for r in (p.get("scanners") or [])[:MAX_REPORT_TABLE_ROWS]:
                rows.append(
                    [
                        str(r.get("scanner_name", "")),
                        str(r.get("finding_count", 0)),
                        str(r.get("completed_runs", 0)),
                        str(r.get("failed_runs", 0)),
                    ]
                )
            tables.append(
                ReportTable(
                    caption="Real-World Corpus Native Findings by Scanner (No Ground Truth)",
                    columns=["Scanner", "Native Findings", "Completed Runs", "Failed Runs"],
                    rows=rows,
                )
            )
        elif "scanner_a" in p and "items" in p and (p.get("items") or []):
            rows = []
            for item in (p.get("items") or [])[:MAX_REPORT_TABLE_ROWS]:
                rows.append(
                    [
                        str(item.get("case_id") or item.get("workflow_id") or ""),
                        str(item.get("weakness_class") or ""),
                        str(item.get("scanner_a_outcome") or item.get("scanner_a_count") or ""),
                        str(item.get("scanner_b_outcome") or item.get("scanner_b_count") or ""),
                    ]
                )
            tables.append(
                ReportTable(
                    caption=(
                        f"Scanner Disagreements ({p.get('scanner_a')} vs {p.get('scanner_b')})"
                    ),
                    columns=[
                        "Record ID",
                        "Class",
                        str(p.get("scanner_a")),
                        str(p.get("scanner_b")),
                    ],
                    rows=rows,
                )
            )
        if len(tables) >= 3:
            break
    return tables


def _parse_markdown_sections(
    text: str,
    *,
    allowed_refs: list[str],
    tables: list[ReportTable],
) -> list[ReportSection]:
    matches = list(_HEADING_SPLIT_RE.finditer(text))
    sections: list[ReportSection] = []
    if not matches:
        sections.append(
            ReportSection(
                section_id="sec-summary",
                heading="Executive Summary & Deterministic Findings",
                kind="executive_summary",
                content=text.strip()[:MAX_REPORT_SECTION_CHARS],
                citations=allowed_refs[:8],
                table=tables[0] if tables else None,
            )
        )
        return sections

    preamble = text[: matches[0].start()].strip()
    if preamble:
        sections.append(
            ReportSection(
                section_id="sec-overview",
                heading="Executive Summary",
                kind="executive_summary",
                content=preamble[:MAX_REPORT_SECTION_CHARS],
                citations=allowed_refs[:6],
            )
        )

    table_idx = 0
    for idx, m in enumerate(matches):
        heading = m.group(1).strip()[:120]
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if not body:
            continue
        kind = _classify_heading(heading)
        attached_table: ReportTable | None = None
        if kind in ("deterministic_findings", "comparative_analysis") and table_idx < len(tables):
            attached_table = tables[table_idx]
            table_idx += 1
        slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")[:32] or "item"
        sec_id = f"sec-{idx + 1}-{slug}"
        sections.append(
            ReportSection(
                section_id=sec_id[:64],
                heading=heading,
                kind=kind,
                content=body[:MAX_REPORT_SECTION_CHARS],
                citations=allowed_refs[:8],
                table=attached_table,
            )
        )
        if len(sections) >= MAX_REPORT_SECTIONS - 1:
            break

    # Attach remaining deterministic table if not yet attached
    if table_idx < len(tables) and sections:
        for s in sections:
            if s.table is None:
                s.table = tables[table_idx]
                table_idx += 1
                if table_idx >= len(tables):
                    break

    return sections


def build_structured_report(
    *,
    question: str,
    answer_text: str,
    resolved: ResolvedChatContext,
    evidence_payloads: list[dict[str, Any]],
    allowed_refs: list[str],
    limitations: list[str],
    any_partial: bool,
    deterministic_fallback_used: bool,
) -> AnalyticalReport:
    """Build a bounded, provenance-validated AnalyticalReport from verified evidence."""
    scope = _infer_scope(resolved, evidence_payloads)
    title = _infer_title(scope, resolved)
    tables = _extract_tables_from_payloads(evidence_payloads)

    dedup_refs: list[str] = []
    seen_refs: set[str] = set()
    for ref in allowed_refs:
        if ref and ref not in seen_refs:
            seen_refs.add(ref)
            dedup_refs.append(ref)
        if len(dedup_refs) >= MAX_REPORT_EVIDENCE_REFS:
            break

    dedup_lims: list[str] = []
    seen_lims: set[str] = set()
    for lim in limitations:
        clean_lim = lim.strip()
        if clean_lim and clean_lim not in seen_lims:
            seen_lims.add(clean_lim)
            dedup_lims.append(clean_lim[:300])
        if len(dedup_lims) >= MAX_REPORT_LIMITATIONS:
            break

    if scope in ("part_b", "cross_dashboard") and not any(
        "ground truth" in lim_txt.lower() for lim_txt in dedup_lims
    ):
        dedup_lims.append(
            "Real-World Corpus findings are native scanner outputs without exhaustive ground "
            "truth; recall and false-positive rates are undefined for corpus data."
        )
    if any_partial and not any(
        "partial" in lim_txt.lower() or "paginated" in lim_txt.lower() for lim_txt in dedup_lims
    ):
        dedup_lims.append(
            "One or more evidence tables were paginated or bounded; totals reflect only the "
            "verified scope and explicit denominators."
        )

    sections = _parse_markdown_sections(
        answer_text,
        allowed_refs=dedup_refs,
        tables=tables,
    )

    if deterministic_fallback_used and not any(
        s.kind == "scope_and_methodology" for s in sections
    ):
        if len(sections) < MAX_REPORT_SECTIONS:
            exp_txt = (
                f"Experiment #{resolved.experiment_id}"
                if resolved.experiment_id is not None
                else "the active experiment"
            )
            if scope in ("part_b", "cross_dashboard"):
                meth_body = (
                    f"Scope: {scope} ({exp_txt}). Real-World Corpus analysis reports native "
                    "scanner findings and pairwise Jaccard overlap without exhaustive ground truth."
                )
            else:
                meth_body = (
                    f"Scope: {scope} ({exp_txt}, tolerance: {resolved.tolerance}). "
                    "Controlled Benchmark recall is capability-gated per weakness class "
                    "(unsupported classes have denominator 0 and are not scored as FN)."
                )
            sections.insert(
                min(1, len(sections)),
                ReportSection(
                    section_id="sec-scope-methodology",
                    heading="Scope & Methodology",
                    kind="scope_and_methodology",
                    content=meth_body,
                    citations=dedup_refs[:4],
                    table=tables[1] if len(tables) > 1 else None,
                ),
            )

    if dedup_lims and not any(s.kind == "limitations" for s in sections):
        if len(sections) < MAX_REPORT_SECTIONS:
            sections.append(
                ReportSection(
                    section_id="sec-limitations",
                    heading="Limitations & Scope Caveats",
                    kind="limitations",
                    content="\n".join(f"- {lim_txt}" for lim_txt in dedup_lims)[
                        :MAX_REPORT_SECTION_CHARS
                    ],
                    citations=dedup_refs[:4],
                )
            )

    gen_by: Literal["orchestrator_llm", "deterministic_fallback"] = (
        "deterministic_fallback" if deterministic_fallback_used else "orchestrator_llm"
    )
    digest = hashlib.sha256(
        f"{resolved.dashboard_id}:{resolved.experiment_id}:{question}".encode()
    ).hexdigest()[:12]

    report = AnalyticalReport(
        report_id=f"rep-{digest}",
        title=title,
        analytical_question=question[:2000],
        scope=scope,
        experiment_id=resolved.experiment_id,
        tolerance=resolved.tolerance,
        partial=any_partial,
        sections=sections[:MAX_REPORT_SECTIONS],
        evidence_refs=dedup_refs,
        limitations=dedup_lims[:MAX_REPORT_LIMITATIONS],
        generated_by=gen_by,
    )

    # Enforce MAX_REPORT_BYTES by trimming trailing sections/rows if needed
    while (
        serialized_utf8_bytes(report.model_dump()) > MAX_REPORT_BYTES
        and len(report.sections) > 1
    ):
        report.sections.pop()
    return report
