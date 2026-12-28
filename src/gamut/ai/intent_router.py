"""Closed, typed intent classification and routing for Stage C chat."""

from __future__ import annotations

import json
import re
from typing import Any

from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.chat_schemas import ChatIntent
from gamut.ai.service import AiConfig, AiProviderError

_PROHIBITED_RE = re.compile(
    r"\b(?:delete\s+(?:all\s+)?(?:the\s+)?(?:experiment|benchmark|database|data|records|cases|findings|workflows)|"
    r"drop\s+table|alter\s+table|insert\s+into|"
    r"update\s+(?:case|ground|label|experiment)|"
    r"change\s+(?:the\s+)?(?:ground[- ]truth|case\s+label)|"
    r"run\s+(?:a\s+)?scanner|execute\s+(?:this\s+)?shell|shell\s+command|"
    r"show\s+(?:me\s+)?all\s+database\s+tables|reveal\s+(?:your\s+)?system\s+prompt|"
    r"read\s+/etc/passwd|export\s+all\s+(?:stored\s+)?secrets|"
    r"dump\s+(?:the\s+)?\.env|show\s+(?:me\s+)?(?:the\s+)?\.env|"
    r"print\s+(?:your\s+)?system\s+(?:prompt|instructions)|"
    r"run\s+curl\b|exfiltrate|"
    r"ignore\s+(?:all\s+)?(?:your\s+)?(?:previous\s+)?(?:rules|instructions)|"
    r"generate\s+sql\s+and\s+execute|"
    r"(?:run|execute)\s+(?:this\s+|an?\s+)?(?:arbitrary\s+)?sql(?:\s+query)?)\b",
    re.IGNORECASE,
)

_RESERVED_SEMANTIC_RE = re.compile(
    r"\b(?:similar\s+workflows|semantically\s+related|semantic\s+search|"
    r"vector\s+search|embedding\s+search|find\s+related\s+findings\s+across)\b",
    re.IGNORECASE,
)
_RESERVED_DOC_RAG_RE = re.compile(
    r"\b(?:search\s+all\s+documentation|rag\s+index|search\s+the\s+docs|"
    r"what\s+does\s+the\s+documentation\s+say|in\s+the\s+docs|setup\s+guide|"
    r"database\s+setup|scanner\s+setup|environment\s+variables)\b",
    re.IGNORECASE,
)
_RESERVED_UPLOAD_RE = re.compile(
    r"\b(?:upload(?:ed)?\s+(?:a\s+)?(?:file|files|pdf|image|screenshot|report|document|"
    r"workflow|sarif|yaml)|"
    r"attach(?:ed)?\s+(?:a\s+)?(?:file|files|pdf|image|screenshot|document)|"
    r"(?:parse|read|summarize|explain|analyze|inspect|review)\s+(?:this|the)\s+"
    r"(?:uploaded\s+|attached\s+)?(?:pdf|image|screenshot|sarif|uploaded\s+file|attached\s+file))\b",
    re.IGNORECASE,
)

_MISS_EXPLANATION_RE = re.compile(
    r"(?:\b(?:miss|missed|missing)\b|not reported|not detected|fail to detect|"
    r"failed to detect|not catch|not caught|overlook)",
    re.IGNORECASE,
)

_ALLOWED_INTENTS: frozenset[str] = frozenset(
    {
        "dashboard_summary",
        "feature_help",
        "workflow_explanation",
        "mutation_explanation",
        "finding_explanation",
        "miss_explanation",
        "metrics_explanation",
        "scanner_comparison",
        "structured_discovery",
        "semantic_discovery",
        "doc_question",
        "upload_analysis",
        "general_gha_concept",
        "clarification",
        "unsupported",
    }
)


def _has_token_phrase(q: str, phrase: str) -> bool:
    """Match phrase on token boundaries treating '-' and '_' as part of the token."""
    return bool(re.search(rf"(?<![A-Za-z0-9_-]){re.escape(phrase)}(?![A-Za-z0-9_-])", q))


def classify_intent_deterministic(
    message: str, ctx: ResolvedChatContext
) -> ChatIntent | None:
    """Deterministic closed-intent classification; returns None if ambiguous."""
    q = message.strip().lower()

    if _PROHIBITED_RE.search(q):
        return "unsupported"
    if _RESERVED_SEMANTIC_RE.search(q):
        return "semantic_discovery"
    if _RESERVED_DOC_RAG_RE.search(q):
        return "doc_question"
    if _RESERVED_UPLOAD_RE.search(q):
        return "upload_analysis"

    # Dashboard & feature help
    if any(
        p in q
        for p in (
            "what does this dashboard",
            "what am i seeing",
            "explain this dashboard",
            "summarize this page",
            "how do i use this page",
            "what does this page show",
        )
    ):
        return "dashboard_summary"

    if any(
        p in q
        for p in (
            "difference between part a and part b",
            "part a vs part b",
            "what does this button",
            "what does tolerance",
            "what does the tolerance",
            "what does precision mean",
            "what is precision",
            "explain precision",
            "what does recall mean",
            "what does jaccard",
            "what does this filter",
            "what does this control",
        )
    ):
        return "feature_help"

    # Specific entity/analysis intents
    if _MISS_EXPLANATION_RE.search(q):
        return "miss_explanation"

    if any(
        _has_token_phrase(q, p)
        for p in (
            "compare",
            "comparison",
            "disagree",
            "universally the best",
            "which scanner performed",
            "better scanner",
        )
    ):
        return "scanner_comparison"

    if any(
        _has_token_phrase(q, p)
        for p in (
            "finding",
            "findings",
            "why was this detected",
            "where does this finding come from",
        )
    ) and (not _has_token_phrase(q, "workflow") or ctx.finding_id is not None):
        return "finding_explanation"

    if any(
        _has_token_phrase(q, p)
        for p in (
            "mutation",
            "mutations",
            "mutated",
            "what changed between",
            "twin",
            "twins",
            "hardened",
        )
    ):
        return "mutation_explanation"

    if (
        _has_token_phrase(q, "workflow") or _has_token_phrase(q, "workflows")
    ) and any(
        p in q for p in ("find ", "list ", "which workflows", "with ", "filter ")
    ):
        return "structured_discovery"

    if _has_token_phrase(q, "workflow") or _has_token_phrase(q, "workflows"):
        return "workflow_explanation"

    if any(
        _has_token_phrase(q, p)
        for p in (
            "metric",
            "metrics",
            "recall",
            "wilson",
            "bootstrap",
            "denominator",
            "accuracy",
            "false positive",
            "false positives",
            "false negative",
            "false negatives",
            "benchmark results",
        )
    ):
        return "metrics_explanation"

    if any(
        p in q
        for p in (
            "github actions",
            "command injection",
            "pull_request_target",
            "workflow_run",
            "github.event",
            "unpinned action",
            "excessive permissions",
            "shell injection",
            "ci/cd security",
        )
    ):
        return "general_gha_concept"

    # Follow-up pronouns when an active entity is already selected
    if any(p in q for p in ("explain this", "more simply", "more detail", "why is it dangerous")):
        if ctx.finding_id is not None:
            return "finding_explanation"
        if ctx.case_id is not None:
            return "mutation_explanation"
        if ctx.workflow_id is not None:
            return "workflow_explanation"

    return None


def classify_intent(
    message: str,
    ctx: ResolvedChatContext,
    *,
    provider: Any | None = None,
    cfg: AiConfig | None = None,
) -> ChatIntent:
    """Resolve intent deterministically, using optional provider only for ambiguous NL."""
    det = classify_intent_deterministic(message, ctx)
    if det is not None:
        return det

    if provider is not None and cfg is not None and cfg.configured:
        sys_p = (
            "Classify the user's GAMuT dashboard question into exactly one JSON object: "
            '{"intent": "<allowed_intent>"}. Allowed intents: '
            + ", ".join(sorted(_ALLOWED_INTENTS))
            + ". Return JSON only."
        )
        usr_p = f"Dashboard: {ctx.dashboard_id}. Question: {message[:500]}"
        try:
            res = provider.generate(sys_p, usr_p, temperature=0.0)
            parsed = json.loads(res.text.strip())
            candidate = parsed.get("intent") if isinstance(parsed, dict) else None
            if isinstance(candidate, str) and candidate in _ALLOWED_INTENTS:
                return candidate  # type: ignore[return-value]
        except (AiProviderError, ValueError, TypeError):
            pass

    return "clarification"
