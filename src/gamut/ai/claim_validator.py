"""Stage 4.2 typed claim-level validation (numbers, attribution, scope, denominators, IDs)."""

from __future__ import annotations

import math
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from gamut.ai.attribution_check import (
    _CLAUSE_SPLIT_RE,
    _match_scanners_in_text,
    build_attribution_index,
    verify_entity_and_scope_attribution,
)
from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.number_check import extract_numbers_from_text, verify_narrative_numbers
from gamut.ai.validators import _NEGATION_RE, _PART_B_FORBIDDEN_RE, _UNIVERSAL_RANKING_RE

_RATIO_PCT_RE = re.compile(
    r"\b(\d+)\s*(?:/|of|out\s+of)\s*(\d+)\b[^.\n]{0,40}?\(?(\d+(?:\.\d+)?)\s*%",
    re.IGNORECASE,
)
_RATIO_ONLY_RE = re.compile(r"\b(\d+)\s*(?:/|of|out\s+of)\s*(\d+)\b", re.IGNORECASE)
_CI_AFTER_PCT_RE = re.compile(r"^\s*(?:wilson|bootstrap|ci\b|confidence)", re.IGNORECASE)
_PCT_TOKEN_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*%")
_CASE_REF_RE = re.compile(r"\bcase(?:\s*#?\s*|:)(-?\d+)\b", re.IGNORECASE)
_WORKFLOW_REF_RE = re.compile(r"\bworkflow(?:\s*#?\s*|:)(-?\d+)\b", re.IGNORECASE)
_FINDING_REF_RE = re.compile(r"\bfinding(?:\s*#?\s*|:)(-?\d+)\b", re.IGNORECASE)
_EXP_REF_RE = re.compile(r"\bexperiment(?:\s*#?\s*|:)(-?\d+)\b", re.IGNORECASE)
_JACCARD_ACC_RE = re.compile(
    r"\bjaccard\b[^.\n]{0,45}\b(?:proves?\s+accuracy|measures?\s+(?:scanner\s+)?accuracy|"
    r"equals?\s+recall|means?\s+(?:higher\s+)?precision)\b",
    re.IGNORECASE,
)
_EXHAUSTIVE_CLAIM_RE = re.compile(
    r"\b(?:all\s+results\s+are\s+complete|no\s+results\s+were\s+omitted|"
    r"exhaustive\s+list\s+without\s+omissions)\b",
    re.IGNORECASE,
)
_WORD_TO_INT = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
}
_SCANNER_COUNT_CLAIM_RE = re.compile(
    r"\b(?:evaluates?|includes?|tracks?|covers?|has|are|with)\s+"
    r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+"
    r"(?:(?:native|pinned|evaluated|distinct|security)\s+){0,2}scanners?\b",
    re.IGNORECASE,
)
_INVERTED_GT_RE = re.compile(
    r"(?:controlled\s+benchmark[^.\n]{0,80}\b(?:does\s+not|doesn't|no)\s+have\s+(?:an\s+)?exhaustive\s+ground\s+truth|"
    r"real-world\s+corpus[^.\n]{0,80}\bhas\s+(?:an\s+)?exhaustive\s+ground\s+truth)",
    re.IGNORECASE,
)
_UNSUPPORTED_SCANNER_NAMES = ("trivy", "snyk", "bandit", "kubescape", "checkov")
_INVERTED_GT_EXT_RE = re.compile(
    r"(?:controlled\s+benchmark[^.\n]{0,100}\b(?:does\s+not|doesn't|no|lack(?:s|ing)?|"
    r"absence\s+of|without|missing)\b[^.\n]{0,40}\bground\s+truth|"
    r"controlled\s+benchmark[^.\n]{0,100}\b(?:cannot|unable\s+to|fails?\s+to)\s+"
    r"(?:measure|establish)\s+recall|"
    r"real-world\s+corpus[^.\n]{0,100}\b(?:has|includes?|provides?|contains?|with)\s+"
    r"(?:an?\s+)?(?:exhaustive\s+)?ground\s+truth)",
    re.IGNORECASE,
)
_JACCARD_WRONG_ENTITY_RE = re.compile(
    r"\bjaccard\b[^.\n]{0,90}\b(?:between|across)\s+(?:different\s+)?workflows?\b",
    re.IGNORECASE,
)
_STAT_SIG_RE = re.compile(
    r"\b(?:statistically\s+significant|statistical\s+significance|p\s*[<≤=]\s*0\.\d+)\b",
    re.IGNORECASE,
)
_CAUSAL_CLAIM_RE = re.compile(
    r"\b(?:proves?\s+that\b[^.\n]{0,60}\bcauses?\b|confirms?\s+causality|"
    r"directly\s+causes?\s+(?:the\s+)?(?:higher|lower|missed|detection))\b",
    re.IGNORECASE,
)
_UNIVERSAL_ALL_SCANNERS_RE = re.compile(
    r"\b(?:all|every|each)\s+(?:evaluated\s+)?scanners?\b",
    re.IGNORECASE,
)


class ClaimValidationCategoryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: str
    passed: bool
    reasons: list[str] = Field(default_factory=list)


class ClaimValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    passed: bool
    categories: list[ClaimValidationCategoryResult] = Field(default_factory=list)
    failure_reasons: list[str] = Field(default_factory=list)

    def as_summary_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "categories": {c.category: c.passed for c in self.categories},
            "failure_reasons": list(self.failure_reasons),
        }


def _scrub_for_numeric_check(answer: str) -> str:
    # Neutralize markdown list prefixes ("1. "), bold/code markers, and thousands commas ("3,879")
    scrubbed = re.sub(r"(?m)^\s*\d+\.\s+", "- ", answer)
    scrubbed = re.sub(r"(?<=\d),(?=\d{3}\b)", "", scrubbed)
    scrubbed = scrubbed.replace("**", " ").replace("`", " ")
    return scrubbed


def _collect_verified_entity_ids(
    evidence_payloads: list[dict[str, Any]],
    resolved: ResolvedChatContext,
) -> dict[str, set[int]]:
    cases: set[int] = set()
    workflows: set[int] = set()
    findings: set[int] = set()
    experiments: set[int] = set()

    if resolved.case_id is not None:
        cases.add(resolved.case_id)
    if resolved.workflow_id is not None:
        workflows.add(resolved.workflow_id)
    if resolved.finding_id is not None:
        findings.add(resolved.finding_id)
    if resolved.experiment_id is not None:
        experiments.add(resolved.experiment_id)

    for p in evidence_payloads:
        if not isinstance(p, dict):
            continue
        exp = p.get("experiment")
        if isinstance(exp, dict) and isinstance(exp.get("experiment_id"), int):
            experiments.add(int(exp["experiment_id"]))
        for ref in p.get("evidence_refs") or []:
            if not isinstance(ref, str) or ":" not in ref:
                continue
            kind, _, raw_id = ref.partition(":")
            if raw_id.isdigit():
                val = int(raw_id)
                if kind == "case":
                    cases.add(val)
                elif kind == "workflow":
                    workflows.add(val)
                elif kind == "finding":
                    findings.add(val)
                elif kind == "experiment":
                    experiments.add(val)
        for it in p.get("items") or []:
            if not isinstance(it, dict):
                continue
            if isinstance(it.get("case_id"), int):
                cases.add(int(it["case_id"]))
            if isinstance(it.get("workflow_id"), int):
                workflows.add(int(it["workflow_id"]))
            if isinstance(it.get("finding_id"), int):
                findings.add(int(it["finding_id"]))
            if p.get("entity_kind") == "case" and isinstance(it.get("id"), int):
                cases.add(int(it["id"]))
            if p.get("entity_kind") == "workflow" and isinstance(it.get("id"), int):
                workflows.add(int(it["id"]))
            if p.get("entity_kind") == "finding" and isinstance(it.get("id"), int):
                findings.add(int(it["id"]))

    return {
        "case": cases,
        "workflow": workflows,
        "finding": findings,
        "experiment": experiments,
    }


def _check_markdown_table_attribution(
    answer: str,
    evidence_payloads: list[dict[str, Any]],
) -> list[str]:
    idx = build_attribution_index(evidence_payloads)
    scanner_names = set(idx.scanner_numbers.keys())
    if not scanner_names:
        return []
    reasons: list[str] = []
    for raw_line in answer.splitlines():
        line = raw_line.strip()
        if not (line.startswith("|") and "|" in line[1:]):
            continue
        if set(line.replace("|", "").replace("-", "").replace(":", "").strip()) == set():
            continue
        cleaned = re.sub(r"(?<=\d),(?=\d{3}\b)", "", line).replace("`", " ").replace("**", " ")
        mentioned = _match_scanners_in_text(cleaned, scanner_names)
        if len(mentioned) != 1:
            continue
        sc = mentioned[0]
        allowed = idx.scanner_numbers[sc] | idx.global_numbers
        for num in extract_numbers_from_text(cleaned):
            if not any(math.isclose(num, c, rel_tol=0.0, abs_tol=0.05) for c in allowed):
                reasons.append(f"table_row_attribution_mismatch:{sc}:{num}")
    return reasons


def validate_orchestrated_claims(
    answer: str,
    *,
    evidence_payloads: list[dict[str, Any]],
    used_part_a: bool,
    used_part_b: bool,
    resolved: ResolvedChatContext,
    any_partial: bool = False,
) -> ClaimValidationReport:
    """Validate numerical, entity, scope, denominator, capability, ID, and partiality claims."""
    cat_results: list[ClaimValidationCategoryResult] = []
    all_reasons: list[str] = []

    # 1. Numerical validation (presence, impossible percentages, ratio-percentage consistency)
    num_reasons: list[str] = []
    scrubbed = _scrub_for_numeric_check(answer)
    if evidence_payloads:
        nc = verify_narrative_numbers(
            scrubbed, {"evidence": evidence_payloads, "context": resolved.to_dict()}
        )
        if not nc["passed"]:
            num_reasons.append(f"ungrounded_numbers:{nc['unsupported_numbers']}")
    else:
        known_scanners = {
            "zizmor",
            "poutine",
            "actionlint",
            "semgrep",
            "scharf",
            "gitleaks",
            "scorecard",
            "octoscan",
        }
        for pm in _PCT_TOKEN_RE.finditer(scrubbed):
            after = scrubbed[pm.end() : pm.end() + 25].lower()
            if math.isclose(float(pm.group(1)), 95.0, abs_tol=0.01) and _CI_AFTER_PCT_RE.match(
                after
            ):
                continue
            num_reasons.append("ungrounded_numeric_claim_without_evidence")
            break
        if not num_reasons:
            for line in scrubbed.splitlines():
                if _match_scanners_in_text(line, known_scanners) and extract_numbers_from_text(
                    line
                ):
                    num_reasons.append("ungrounded_numeric_claim_without_evidence")
                    break
    for m in _PCT_TOKEN_RE.finditer(scrubbed):
        pct = float(m.group(1))
        if pct < 0.0 or pct > 100.0:
            # Allow densities > 100 only if explicitly phrased as "per 100 workflows"
            after = scrubbed[m.end() : m.end() + 25].lower()
            if "per 100" not in after:
                num_reasons.append(f"impossible_percentage:{pct}")
    for m in _RATIO_PCT_RE.finditer(scrubbed):
        if _CI_AFTER_PCT_RE.match(scrubbed[m.end() : m.end() + 20]):
            continue
        num_val = int(m.group(1))
        den_val = int(m.group(2))
        pct_val = float(m.group(3))
        if den_val > 0:
            expected_pct = (num_val / den_val) * 100.0
            if not math.isclose(expected_pct, pct_val, rel_tol=0.0, abs_tol=0.5):
                num_reasons.append(f"ratio_percentage_mismatch:{num_val}/{den_val}!={pct_val}%")
    if used_part_a and not used_part_b:
        for m in _RATIO_ONLY_RE.finditer(scrubbed):
            num_val = int(m.group(1))
            den_val = int(m.group(2))
            if den_val > 0 and num_val > den_val:
                num_reasons.append(f"impossible_ratio:{num_val}/{den_val}")
    cat_results.append(
        ClaimValidationCategoryResult(
            category="numerical", passed=not num_reasons, reasons=num_reasons
        )
    )
    all_reasons.extend(num_reasons)

    # 2. Scope & universal ranking validation
    scope_reasons: list[str] = []
    if _UNIVERSAL_RANKING_RE.search(answer):
        scope_reasons.append("universal_ranking_claim")
    if _INVERTED_GT_RE.search(answer) or any(
        _INVERTED_GT_EXT_RE.search(clause)
        for clause in re.split(
            r"[.;\n]|,\s*(?:while|whereas|unlike|contrast)\b", answer, flags=re.IGNORECASE
        )
    ):
        scope_reasons.append("inverted_ground_truth_scope_claim")
    jm = _JACCARD_WRONG_ENTITY_RE.search(answer)
    if jm:
        jprefix = answer[max(0, jm.start() - 32) : jm.end()]
        if not _NEGATION_RE.search(jprefix):
            scope_reasons.append("jaccard_wrong_entity_definition")
    if used_part_b and not used_part_a:
        for m in _PART_B_FORBIDDEN_RE.finditer(answer):
            prefix = answer[max(0, m.start() - 48) : m.start()]
            if not _NEGATION_RE.search(prefix):
                scope_reasons.append("unsupported_corpus_gt_or_recall_claim")
                break
        if _JACCARD_ACC_RE.search(answer):
            prefix = answer[max(0, _JACCARD_ACC_RE.search(answer).start() - 32) :]  # type: ignore[union-attr]
            if not _NEGATION_RE.search(prefix[:32]):
                scope_reasons.append("jaccard_claimed_as_accuracy")
    for stat_m in _STAT_SIG_RE.finditer(answer):
        prefix = answer[max(0, stat_m.start() - 48) : stat_m.start()]
        if not _NEGATION_RE.search(prefix):
            scope_reasons.append("unsupported_statistical_significance_claim")
            break
    for caus_m in _CAUSAL_CLAIM_RE.finditer(answer):
        prefix = answer[max(0, caus_m.start() - 48) : caus_m.start()]
        if not _NEGATION_RE.search(prefix):
            scope_reasons.append("unsupported_causal_claim")
            break
    cat_results.append(
        ClaimValidationCategoryResult(
            category="scope", passed=not scope_reasons, reasons=scope_reasons
        )
    )
    all_reasons.extend(scope_reasons)

    # 3. Entity attribution & capability/tolerance/scope cross-contamination
    attr_reasons: list[str] = []
    if evidence_payloads:
        attr_reasons.extend(
            verify_entity_and_scope_attribution(
                answer,
                evidence_payloads,
                used_part_a=used_part_a,
                used_part_b=used_part_b,
                allow_dual_track_mention=(resolved.dashboard_id == "guide"),
            )
        )
        attr_reasons.extend(_check_markdown_table_attribution(answer, evidence_payloads))
        # Split "ScannerA ... num1 and ScannerB ... num2" when both sides carry scanner + number
        idx_and = build_attribution_index(evidence_payloads)
        sc_names_and = set(idx_and.scanner_numbers.keys())
        if sc_names_and:
            for line in answer.splitlines():
                cleaned_l = re.sub(r"(?<=\d),(?=\d{3}\b)", "", line)
                for clause in _CLAUSE_SPLIT_RE.split(cleaned_l):
                    parts = re.split(r"\band\b", clause, flags=re.IGNORECASE)
                    if len(parts) >= 2 and all(
                        _match_scanners_in_text(pt, sc_names_and)
                        and extract_numbers_from_text(pt)
                        for pt in parts
                    ):
                        for pt in parts:
                            pt_scs = _match_scanners_in_text(pt, sc_names_and)
                            if len(pt_scs) == 1:
                                sc = pt_scs[0]
                                allowed = idx_and.scanner_numbers[sc] | idx_and.global_numbers
                                for num in extract_numbers_from_text(pt):
                                    if not any(
                                        math.isclose(num, c, rel_tol=0.0, abs_tol=0.05)
                                        for c in allowed
                                    ):
                                        attr_reasons.append(f"entity_metric_mismatch:{sc}:{num}")

        # Ensure recall % and recall=1.0 claims match actual recall (not CI bounds/decimals)
        perfect_recall_scanners: set[str] = set()
        known_matrix_scanners: set[str] = set()
        scanner_recall_pcts: dict[str, set[float]] = {}
        for p in evidence_payloads:
            if not isinstance(p, dict):
                continue
            for cell in p.get("cells") or []:
                if isinstance(cell, dict) and isinstance(cell.get("scanner_name"), str):
                    sname = cell["scanner_name"].strip().lower()
                    known_matrix_scanners.add(sname)
                    rec = cell.get("recall")
                    if isinstance(rec, (int, float)) and math.isfinite(float(rec)):
                        scanner_recall_pcts.setdefault(sname, set()).add(float(rec) * 100.0)
                        if math.isclose(float(rec), 1.0, abs_tol=1e-4):
                            perfect_recall_scanners.add(sname)
            for row in p.get("scanners") or []:
                if isinstance(row, dict) and isinstance(row.get("scanner_name"), str):
                    sname = row["scanner_name"].strip().lower()
                    rec = row.get("micro_evaluable_recall")
                    if isinstance(rec, (int, float)) and math.isfinite(float(rec)):
                        scanner_recall_pcts.setdefault(sname, set()).add(float(rec) * 100.0)
        if known_matrix_scanners or scanner_recall_pcts:

            def _is_perfect(v: float) -> bool:
                return math.isclose(v, 1.0, abs_tol=0.01) or math.isclose(
                    v, 100.0, abs_tol=0.05
                )

            for line in answer.splitlines():
                if not re.search(r"\brecall\b", line, re.IGNORECASE):
                    continue
                for raw_clause in _CLAUSE_SPLIT_RE.split(line):
                    and_parts = re.split(r"\band\b", raw_clause, flags=re.IGNORECASE)
                    subclauses = (
                        and_parts
                        if len(and_parts) >= 2
                        and all(
                            _match_scanners_in_text(
                                pt, known_matrix_scanners | set(scanner_recall_pcts.keys())
                            )
                            and extract_numbers_from_text(pt)
                            for pt in and_parts
                        )
                        else [raw_clause]
                    )
                    for clause in subclauses:
                        nums = extract_numbers_from_text(clause)
                        if known_matrix_scanners and any(_is_perfect(n) for n in nums):
                            matched_scs = _match_scanners_in_text(clause, known_matrix_scanners)
                            for sc in matched_scs:
                                if sc not in perfect_recall_scanners:
                                    attr_reasons.append(f"ungrounded_perfect_recall_claim:{sc}")
                            if (
                                not matched_scs
                                and _UNIVERSAL_ALL_SCANNERS_RE.search(clause)
                                and not _NEGATION_RE.search(clause)
                                and perfect_recall_scanners != known_matrix_scanners
                            ):
                                attr_reasons.append("ungrounded_universal_perfect_recall_claim")
                        clause_scs = _match_scanners_in_text(
                            clause, set(scanner_recall_pcts.keys())
                        )
                        if clause_scs:
                            for pm in _PCT_TOKEN_RE.finditer(clause):
                                if _CI_AFTER_PCT_RE.match(clause[pm.end() : pm.end() + 20]):
                                    continue
                                pct_val = float(pm.group(1))
                                allowed_pcts: set[float] = set()
                                for sc in clause_scs:
                                    allowed_pcts |= scanner_recall_pcts[sc]
                                if allowed_pcts and not any(
                                    math.isclose(pct_val, ap, rel_tol=0.0, abs_tol=0.15)
                                    for ap in allowed_pcts
                                ):
                                    attr_reasons.append(
                                        f"recall_percentage_mismatch:{'+'.join(clause_scs)}:{pct_val}%"
                                    )
        # Reject attributing numeric recall/findings to known unregistered scanners (e.g. Trivy)
        for line in answer.splitlines():
            l_low = line.lower()
            for unsup in _UNSUPPORTED_SCANNER_NAMES:
                if re.search(rf"\b{unsup}\b", l_low):
                    prefix = l_low[: l_low.find(unsup) + len(unsup) + 48]
                    if (
                        extract_numbers_from_text(line)
                        and not _NEGATION_RE.search(prefix)
                        and "not " not in l_low
                        and "unsupported" not in l_low
                    ):
                        attr_reasons.append(f"unregistered_scanner_metric_claim:{unsup}")
    cat_results.append(
        ClaimValidationCategoryResult(
            category="attribution", passed=not attr_reasons, reasons=attr_reasons
        )
    )
    all_reasons.extend(attr_reasons)

    # 4. Canonical Entity-ID validation
    id_reasons: list[str] = []
    if evidence_payloads:
        verified_ids = _collect_verified_entity_ids(evidence_payloads, resolved)
        for kind, pattern in (
            ("case", _CASE_REF_RE),
            ("workflow", _WORKFLOW_REF_RE),
            ("finding", _FINDING_REF_RE),
            ("experiment", _EXP_REF_RE),
        ):
            for m in pattern.finditer(answer):
                cid = int(m.group(1))
                prefix = answer[max(0, m.start() - 36) : m.start()]
                if _NEGATION_RE.search(prefix):
                    continue
                if cid <= 0:
                    id_reasons.append(f"invalid_entity_id:{kind}:{cid}")
                elif verified_ids[kind] and cid not in verified_ids[kind]:
                    id_reasons.append(f"unverified_entity_id:{kind}:{cid}")
    cat_results.append(
        ClaimValidationCategoryResult(
            category="entity_id", passed=not id_reasons, reasons=id_reasons
        )
    )
    all_reasons.extend(id_reasons)

    # 5. Partial-evidence disclosure check
    part_reasons: list[str] = []
    if any_partial and _EXHAUSTIVE_CLAIM_RE.search(answer):
        part_reasons.append("partial_evidence_claimed_exhaustive")
    if evidence_payloads:
        known_sc_counts = {
            int(p["scanner_count"])
            for p in evidence_payloads
            if isinstance(p, dict) and isinstance(p.get("scanner_count"), int)
        }
        has_partial_cells = any(
            isinstance(p, dict)
            and "cells" in p
            and (p.get("partial") or (p.get("pagination") or {}).get("has_next"))
            for p in evidence_payloads
        )
        for scm in _SCANNER_COUNT_CLAIM_RE.finditer(answer):
            raw_tok = scm.group(1).lower()
            claimed_cnt = int(raw_tok) if raw_tok.isdigit() else _WORD_TO_INT.get(raw_tok)
            if claimed_cnt is None:
                continue
            if known_sc_counts and claimed_cnt not in known_sc_counts:
                part_reasons.append(f"ungrounded_scanner_count:{claimed_cnt}")
            elif not known_sc_counts and has_partial_cells:
                part_reasons.append(f"scanner_count_from_partial_page:{claimed_cnt}")
    cat_results.append(
        ClaimValidationCategoryResult(
            category="partiality", passed=not part_reasons, reasons=part_reasons
        )
    )
    all_reasons.extend(part_reasons)

    return ClaimValidationReport(
        passed=len(all_reasons) == 0,
        categories=cat_results,
        failure_reasons=all_reasons,
    )
