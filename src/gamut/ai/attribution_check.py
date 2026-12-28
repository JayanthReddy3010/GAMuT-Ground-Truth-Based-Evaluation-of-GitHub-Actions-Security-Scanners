"""Narrow Stage 2 deterministic entity-to-metric and scope attribution checks (P2-001)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any

from gamut.ai.number_check import extract_numbers_from_text
from gamut.ai.validators import _NEGATION_RE
from gamut.match.models import ALLOWED_TOLERANCES


def _collect_attr_numbers(data: Any, *, _out: set[float] | None = None) -> set[float]:
    """Collect numeric values for attribution, expanding only float ratios in [0, 1] to %."""
    out = _out if _out is not None else set()
    if isinstance(data, bool):
        return out
    if isinstance(data, (int, float)) and math.isfinite(float(data)):
        val = float(data)
        out.add(val)
        out.add(round(val, 1))
        out.add(round(val, 2))
        if isinstance(data, float) and 0.0 <= val <= 1.0:
            pct = val * 100.0
            out.add(pct)
            out.add(round(pct, 1))
            out.add(round(pct, 2))
            out.add(float(round(pct)))
        return out
    if isinstance(data, dict):
        for v in data.values():
            _collect_attr_numbers(v, _out=out)
    elif isinstance(data, list):
        for item in data:
            _collect_attr_numbers(item, _out=out)
    return out

_REF_WITH_NUM_RE = re.compile(
    r"\b(?:case|workflow|wf|finding|experiment|scanner|match|line|lines)\s*#?\s*\d+\b",
    re.IGNORECASE,
)
_TOLERANCE_TOKEN_RE = re.compile(r"\b(?:lines_2|lines_5|whole_step|overlap)\b", re.IGNORECASE)
_CLAUSE_SPLIT_RE = re.compile(r";|\b(?:while|whereas|compared to|versus|vs\.?)\b", re.IGNORECASE)
_CONFIDENCE_95_RE = re.compile(r"\b95%\s*(?:wilson|bootstrap|ci|confidence)\b", re.IGNORECASE)

_PART_A_ONLY_RE = re.compile(
    r"\b(?:controlled benchmark|part\s*a|accepted cases?|twin[- ]control|"
    r"ground[- ]truth mutation)\b",
    re.IGNORECASE,
)
_PART_B_ONLY_RE = re.compile(
    r"\b(?:real-world corpus|part\s*b|native findings?)\b",
    re.IGNORECASE,
)
_CONFIRMED_VULN_RE = re.compile(
    r"\b(?:confirmed vulnerabilit(?:y|ies)|verified true positives?)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class AttributionIndex:
    scanner_numbers: dict[str, set[float]]
    global_numbers: set[float]
    tolerances: set[str]
    experiment_ids: set[int]


def build_attribution_index(evidence_payloads: list[dict[str, Any]]) -> AttributionIndex:
    """Build per-scanner and global allowed numeric sets from Stage 1 tool payloads."""
    scanner_numbers: dict[str, set[float]] = {}
    global_numbers: set[float] = set()
    tolerances: set[str] = set()
    experiment_ids: set[int] = set()

    def _add_scanner(name: str, data: Any) -> None:
        key = name.strip().lower()
        if not key:
            return
        bucket = scanner_numbers.setdefault(key, set())
        _collect_attr_numbers(data, _out=bucket)

    for p in evidence_payloads:
        if not isinstance(p, dict):
            continue
        tol = p.get("tolerance")
        if isinstance(tol, str) and tol in ALLOWED_TOLERANCES:
            tolerances.add(tol)
        exp = p.get("experiment")
        if isinstance(exp, dict) and isinstance(exp.get("experiment_id"), int):
            experiment_ids.add(exp["experiment_id"])
            _collect_attr_numbers(exp["experiment_id"], _out=global_numbers)

        # Global scalar/summary fields (excluding total_native_findings unless corpus-wide context)
        for gk in (
            "workflow_count",
            "variant_count",
            "accepted_case_count",
            "scanner_count",
            "execution_reliability",
            "total_workflows",
            "eligible_workflows",
            "excluded_workflows",
            "repository_count",
            "organisation_count",
            "pagination",
        ):
            if gk in p and p[gk] is not None:
                _collect_attr_numbers(p[gk], _out=global_numbers)

        # Benchmark / Corpus scanner lists
        for row in p.get("scanners") or []:
            if isinstance(row, dict) and isinstance(row.get("scanner_name"), str):
                _add_scanner(row["scanner_name"], row)
                if "supported_classes" in row and isinstance(row["supported_classes"], list):
                    _add_scanner(row["scanner_name"], len(row["supported_classes"]))

        # Scanner-class matrix cells & twin controls
        for cell in p.get("cells") or []:
            if isinstance(cell, dict) and isinstance(cell.get("scanner_name"), str):
                _add_scanner(cell["scanner_name"], cell)
                if cell.get("wilson_95") or cell.get("bootstrap_95"):
                    global_numbers.add(95.0)
        for tc in p.get("twin_controls") or []:
            if isinstance(tc, dict) and isinstance(tc.get("scanner_name"), str):
                _add_scanner(tc["scanner_name"], tc)

        # Disagreements & Jaccard
        sa = p.get("scanner_a")
        sb = p.get("scanner_b")
        if isinstance(sa, str) and isinstance(sb, str):
            if p.get("corpus_jaccard") is not None:
                _add_scanner(sa, p["corpus_jaccard"])
                _add_scanner(sb, p["corpus_jaccard"])
            for it in p.get("items") or []:
                if isinstance(it, dict):
                    _collect_attr_numbers(
                        [it.get("case_id"), it.get("workflow_id")], _out=global_numbers
                    )
        for pw in p.get("pairwise_workflow_jaccard") or []:
            if isinstance(pw, dict):
                if isinstance(pw.get("scanner_a"), str):
                    _add_scanner(pw["scanner_a"], pw)
                if isinstance(pw.get("scanner_b"), str):
                    _add_scanner(pw["scanner_b"], pw)

        # Search items
        if p.get("entity_kind") and isinstance(p.get("items"), list):
            for it in p["items"]:
                if isinstance(it, dict):
                    _collect_attr_numbers(it, _out=global_numbers)

    return AttributionIndex(
        scanner_numbers=scanner_numbers,
        global_numbers=global_numbers,
        tolerances=tolerances,
        experiment_ids=experiment_ids,
    )


def _match_scanners_in_text(text: str, scanner_names: set[str]) -> list[str]:
    found: list[str] = []
    for name in sorted(scanner_names):
        if re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", text, re.IGNORECASE):
            found.append(name)
    return found


def _num_in_set(num: float, allowed: set[float]) -> bool:
    return any(math.isclose(num, cand, rel_tol=0.0, abs_tol=0.05) for cand in allowed)


def verify_entity_and_scope_attribution(
    answer: str,
    evidence_payloads: list[dict[str, Any]],
    *,
    used_part_a: bool,
    used_part_b: bool,
    allow_dual_track_mention: bool = False,
) -> list[str]:
    """Verify scanner-to-metric and scope/tolerance attribution; return failure reasons."""
    if not evidence_payloads:
        return []

    idx = build_attribution_index(evidence_payloads)
    reasons: list[str] = []

    # 1. Scope cross-contamination check
    if used_part_b and not used_part_a and not allow_dual_track_mention:
        for m in _PART_A_ONLY_RE.finditer(answer):
            prefix = answer[max(0, m.start() - 48) : m.start()]
            if not _NEGATION_RE.search(prefix):
                reasons.append("scope_mismatch:part_a_claim_on_part_b_evidence")
                break
        for m in _CONFIRMED_VULN_RE.finditer(answer):
            prefix = answer[max(0, m.start() - 48) : m.start()]
            if not _NEGATION_RE.search(prefix):
                reasons.append("scope_mismatch:native_findings_claimed_as_confirmed_vulns")
                break
    elif used_part_b and not used_part_a:
        for m in _CONFIRMED_VULN_RE.finditer(answer):
            prefix = answer[max(0, m.start() - 48) : m.start()]
            if not _NEGATION_RE.search(prefix):
                reasons.append("scope_mismatch:native_findings_claimed_as_confirmed_vulns")
                break
    elif used_part_a and not used_part_b and not allow_dual_track_mention:
        for m in _PART_B_ONLY_RE.finditer(answer):
            prefix = answer[max(0, m.start() - 48) : m.start()]
            if not _NEGATION_RE.search(prefix):
                reasons.append("scope_mismatch:part_b_claim_on_part_a_evidence")
                break

    # 2. Tolerance mismatch check
    if idx.tolerances:
        for m in _TOLERANCE_TOKEN_RE.finditer(answer):
            tok = m.group(0).lower()
            if tok not in idx.tolerances:
                prefix = answer[max(0, m.start() - 48) : m.start()]
                if not _NEGATION_RE.search(prefix):
                    reasons.append(f"tolerance_mismatch:{tok}")
                    break

    # 3. Line/clause entity-to-metric attribution check
    scanner_names = set(idx.scanner_numbers.keys())
    if not scanner_names:
        return reasons

    for raw_line in answer.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        # Strip markdown list markers, comma thousands separators, IDs, and "95% CI"
        cleaned_line = re.sub(r"^\d+\.\s+", "", line)
        cleaned_line = re.sub(r"(?<=\d),(?=\d{3}\b)", "", cleaned_line)
        cleaned_line = _REF_WITH_NUM_RE.sub(" ", cleaned_line)
        cleaned_line = _TOLERANCE_TOKEN_RE.sub(" ", cleaned_line)
        cleaned_line = _CONFIDENCE_95_RE.sub(" ", cleaned_line)

        clauses = _CLAUSE_SPLIT_RE.split(cleaned_line)
        for clause in clauses:
            mentioned = _match_scanners_in_text(clause, scanner_names)
            if not mentioned:
                continue
            nums = extract_numbers_from_text(clause)
            if not nums:
                continue
            if len(mentioned) == 1:
                sc = mentioned[0]
                allowed = idx.scanner_numbers[sc] | idx.global_numbers
                for num in nums:
                    if not _num_in_set(num, allowed):
                        reasons.append(f"entity_metric_mismatch:{sc}:{num}")
            else:
                combined = set(idx.global_numbers)
                for sc in mentioned:
                    combined |= idx.scanner_numbers[sc]
                for num in nums:
                    if not _num_in_set(num, combined):
                        reasons.append(f"entity_metric_mismatch:{'+'.join(mentioned)}:{num}")

    return reasons
