"""Stage 4.3 conversational response quality, alignment, and completeness checks."""

from __future__ import annotations

import re
from typing import Any

from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.evidence_budget import _CORPUS_Q_RE, QuestionKindLiteral
from gamut.ai.focus_contracts import FocusResolutionResult
from gamut.ai.validators import _NEGATION_RE

_RAW_JSON_DUMP_RE = re.compile(
    r'\{\s*"(?:experiment|cells|scanners|pagination|accepted_case_count|'
    r'total_native_findings|name|function|tool_calls)"'
)
_INTERNAL_JARGON_RE = re.compile(
    r"\b(?:ai_retrieval_chunk|ai_upload_session|MAX_BUNDLE_BYTES|MAX_PROMPT_BYTES|"
    r"VALIDATED_CONVERSATION_FOCUS|Stage\s+[0-9]+(?:\.[0-9]+)?|"
    r"lab_custom|lab_operator|lab_upload|dataset_quality|"
    r"retry[_\s-]+limit[_\s-]+exceeded|invalid[_\s-]+tool[_\s-]+arguments|"
    r"evidence[_\s-]+budget[_\s-]+reached|evidence[_\s-]+call[_\s-]+limit[_\s-]+reached|"
    r"orchestration[_\s-]+timeout|record_not_found|invalid_experiment)\b",
    re.IGNORECASE,
)
_INTERNAL_ERROR_LEAKAGE_RE = re.compile(
    r"(?:encountered\s+a\s+retry\s+limit|repeated\s+issue\s+with\s+(?:the\s+)?experiment\s+id|"
    r"tool\s+(?:response|call|output)\s+(?:indicates|failed|error)|"
    r"issue\s+with\s+(?:the\s+)?experiment\s+id|"
    r"encountering\s+issues\s+with\s+fetching|"
    r"unable\s+to\s+fetch\s+(?:the\s+)?(?:detailed\s+)?overview|"
    r"(?:try|proceed\s+with)\s+fetching\s+the\s+overview)",
    re.IGNORECASE,
)
_CORPUS_RECALL_Q_RE = re.compile(
    r"\b(?:can\s+(?:this|the)\s+corpus|calculate\s+recall|establish\s+recall|corpus\s+recall)\b",
    re.IGNORECASE,
)


_COMPARE_INTENT_RE = re.compile(
    r"\b(?:compare|comparison|versus|vs\.?|both|they|them)\b", re.IGNORECASE
)


def evaluate_response_quality(
    answer: str,
    *,
    question: str,
    question_kind: QuestionKindLiteral,
    evidence_payloads: list[dict[str, Any]],
    focus_res: FocusResolutionResult | None = None,
    resolved: ResolvedChatContext | None = None,
) -> tuple[bool, list[str]]:
    """Verify answer relevance, completeness, and formatting quality."""
    reasons: list[str] = []
    stripped = answer.strip()
    if len(stripped) < 12:
        reasons.append("answer_too_short")
        return False, reasons

    if _RAW_JSON_DUMP_RE.search(stripped):
        reasons.append("raw_json_output")

    if _INTERNAL_JARGON_RE.search(stripped) or _INTERNAL_ERROR_LEAKAGE_RE.search(stripped):
        reasons.append("internal_implementation_leakage")

    if (
        resolved is not None
        and resolved.dashboard_id == "benchmark"
        and evidence_payloads
        and not _CORPUS_Q_RE.search(question)
    ):
        has_a = any(isinstance(p, dict) and p.get("scope") == "part_a" for p in evidence_payloads)
        has_b = any(isinstance(p, dict) and p.get("scope") == "part_b" for p in evidence_payloads)
        if has_b and not has_a:
            reasons.append("cross_dashboard_evidence_mismatch:part_b_on_benchmark")

    if question_kind == "disagreement" and evidence_payloads:
        has_disagreement = any(
            isinstance(p, dict) and "scanner_a" in p and "items" in p
            for p in evidence_payloads
        )
        if not has_disagreement:
            reasons.append("irrelevant_evidence_for_question:disagreement")

    if question_kind == "count" and evidence_payloads:
        only_empty_corpus = all(
            isinstance(p, dict)
            and "total_native_findings" in p
            and int(p.get("total_workflows") or 0) == 0
            and int(p.get("total_native_findings") or 0) == 0
            for p in evidence_payloads
        )
        only_empty_search = all(
            isinstance(p, dict)
            and "entity_kind" in p
            and "items" in p
            and len(p.get("items") or []) == 0
            for p in evidence_payloads
        )
        if only_empty_corpus or (
            only_empty_search
            and any(k in question.lower() for k in ("corpus", "finding", "zizmor", "gitleaks"))
        ):
            reasons.append("insufficient_or_filtered_evidence")

    if question_kind == "count" and evidence_payloads:
        if not re.search(r"\d+", stripped):
            reasons.append("missing_requested_count")
        else:
            q_low = question.lower()
            a_low = stripped.lower()
            for ent in ("scanner", "workflow", "case", "finding"):
                if ent in q_low and ent not in a_low:
                    reasons.append(f"missing_requested_entity:{ent}")
                    break

    if _CORPUS_RECALL_Q_RE.search(question):
        if not _NEGATION_RE.search(stripped):
            reasons.append("missing_corpus_no_ground_truth_negation")

    if (
        question_kind == "comparison"
        and focus_res is not None
        and _COMPARE_INTENT_RE.search(question)
    ):
        comp_names = [s.label.lower() for s in focus_res.focus.scanners]
        if len(comp_names) >= 2:
            ans_low = stripped.lower()
            matched = sum(1 for name in comp_names if name in ans_low)
            if matched < 2 and "not included" not in ans_low and "not registered" not in ans_low:
                reasons.append("incomplete_comparison_entities")

    if question_kind == "limitations":
        lim_kw = (
            "limitation",
            "ground truth",
            "capability",
            "denominator",
            "scope",
            "tolerance",
            "synthetic",
            "cannot",
        )
        if not any(k in stripped.lower() for k in lim_kw):
            reasons.append("missing_limitations_explanation")

    return len(reasons) == 0, reasons
