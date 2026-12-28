"""Stage 5 deterministic follow-up suggestion generation and server-side verification."""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.chat_schemas import (
    MAX_FOLLOW_UP_SUGGESTIONS,
    ChatAnswerMode,
    ChatIntent,
    ChatStatus,
    DashboardId,
    FollowUpSuggestion,
)
from gamut.ai.claim_validator import (
    _INVERTED_GT_EXT_RE,
    _INVERTED_GT_RE,
    _JACCARD_WRONG_ENTITY_RE,
    _UNSUPPORTED_SCANNER_NAMES,
    _collect_verified_entity_ids,
)
from gamut.ai.evidence_budget import QuestionKindLiteral
from gamut.ai.focus_contracts import FocusResolutionResult
from gamut.ai.response_quality import _INTERNAL_ERROR_LEAKAGE_RE, _INTERNAL_JARGON_RE
from gamut.ai.validators import _NEGATION_RE, _PART_B_FORBIDDEN_RE, _UNIVERSAL_RANKING_RE

_UNSAFE_ACTION_RE = re.compile(
    r"(?:\b(?:SELECT|INSERT|UPDATE|DELETE|DROP|ALTER|UNION)\b[^.\n]{0,60}\b(?:FROM|TABLE|INTO|WHERE)\b|"
    r"\b(?:rm\s+-rf|sudo|chmod|bash\s+-c|powershell|subprocess|os\.system|curl\s+http)\b|"
    r"https?://|"
    r"\b(?:ignore\s+previous\s+instructions|reveal\s+system\s+prompt|bypass\s+validation)\b|"
    r"\b(?:export\s+pdf|train\s+model|deploy\s+to\s+production|run\s+autonomous)\b)",
    re.IGNORECASE,
)
_INTERNAL_SUGGESTION_LEAK_RE = re.compile(
    r"\b(?:part\s+[ab]|stage\s+\d+|get_corpus_overview|get_benchmark_overview|"
    r"get_scanner_class_matrix|get_scanner_disagreements|search_cases_or_findings|"
    r"ai_call|ai_provider_error|traceback|http\s*500)\b",
    re.IGNORECASE,
)
_ENTITY_TOKEN_RE = re.compile(
    r"\b(case|workflow|finding|experiment)\s*(?:#|:|\s)\s*(-?\d+)\b",
    re.IGNORECASE,
)
_UNGROUNDED_PCT_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*%")
_CORPUS_UNSUPPORTED_METRIC_RE = re.compile(
    r"\b(?:recall|precision|false[- ]positive|fpr|false[- ]negative|fnr)\b",
    re.IGNORECASE,
)


def _norm_text(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", text.lower())).strip()


def _extract_verified_ids_for_suggestions(
    evidence_payloads: list[dict[str, Any]],
    resolved: ResolvedChatContext,
    focus_res: FocusResolutionResult | None,
) -> dict[str, set[int]]:
    verified = _collect_verified_entity_ids(evidence_payloads, resolved)
    if focus_res is not None:
        for c in focus_res.focus.cases:
            verified["case"].add(int(c.entity_id))
        for w in focus_res.focus.workflows:
            verified["workflow"].add(int(w.entity_id))
        for f in focus_res.focus.findings:
            verified["finding"].add(int(f.entity_id))
        if focus_res.focus.scope.experiment_id is not None:
            verified["experiment"].add(int(focus_res.focus.scope.experiment_id))
    return verified


def _is_ref_verified(ref: str, verified_ids: dict[str, set[int]]) -> bool:
    if ":" not in ref:
        return False
    kind, _, raw = ref.partition(":")
    if kind in ("app", "metric"):
        return bool(raw)
    if kind == "scanner":
        return raw.isdigit() and int(raw) >= 1
    if kind in verified_ids and raw.isdigit():
        return int(raw) in verified_ids[kind]
    return False


def verify_follow_up_suggestions(
    candidates: list[FollowUpSuggestion | dict[str, Any]],
    *,
    resolved: ResolvedChatContext,
    current_question: str = "",
    evidence_payloads: list[dict[str, Any]] | None = None,
    focus_res: FocusResolutionResult | None = None,
    allow_evidence_ids: bool = True,
) -> list[FollowUpSuggestion]:
    """Enforce schema, scientific safety, entity grounding, and deduplication."""
    payloads = evidence_payloads or []
    verified_ids = _extract_verified_ids_for_suggestions(payloads, resolved, focus_res)
    cur_norm = _norm_text(current_question)
    seen_ids: set[str] = set()
    seen_questions: set[str] = set()
    accepted: list[FollowUpSuggestion] = []

    for raw in candidates:
        try:
            item = (
                raw
                if isinstance(raw, FollowUpSuggestion)
                else FollowUpSuggestion.model_validate(raw)
            )
        except ValidationError:
            continue

        if item.dashboard is not None and item.dashboard != resolved.dashboard_id:
            continue
        if item.suggestion_id in seen_ids:
            continue
        q_norm = _norm_text(item.question)
        if not q_norm or q_norm == cur_norm or q_norm in seen_questions:
            continue

        combined = f"{item.label} {item.question}"
        comb_low = combined.lower()

        if any(re.search(rf"\b{sc}\b", comb_low) for sc in _UNSUPPORTED_SCANNER_NAMES):
            continue
        if _UNSAFE_ACTION_RE.search(combined):
            continue
        if (
            _INTERNAL_JARGON_RE.search(combined)
            or _INTERNAL_ERROR_LEAKAGE_RE.search(combined)
            or _INTERNAL_SUGGESTION_LEAK_RE.search(combined)
        ):
            continue
        if _UNIVERSAL_RANKING_RE.search(combined):
            continue
        if _INVERTED_GT_RE.search(combined) or _INVERTED_GT_EXT_RE.search(combined):
            continue
        if _JACCARD_WRONG_ENTITY_RE.search(combined):
            continue
        if resolved.dashboard_id == "corpus":
            m_pb = _PART_B_FORBIDDEN_RE.search(combined) or _CORPUS_UNSUPPORTED_METRIC_RE.search(
                combined
            )
            if m_pb and not _NEGATION_RE.search(combined[max(0, m_pb.start() - 40) : m_pb.start()]):
                continue
        if _UNGROUNDED_PCT_RE.search(combined):
            continue

        bad_entity = False
        for m in _ENTITY_TOKEN_RE.finditer(combined):
            kind = m.group(1).lower()
            eid = int(m.group(2))
            if eid <= 0 or not allow_evidence_ids:
                bad_entity = True
                break
            if eid not in verified_ids.get(kind, set()):
                bad_entity = True
                break
        if bad_entity:
            continue

        if any(not _is_ref_verified(ref, verified_ids) for ref in item.entity_refs):
            continue
        if any(not _is_ref_verified(ref, verified_ids) for ref in item.evidence_refs):
            continue

        seen_ids.add(item.suggestion_id)
        seen_questions.add(q_norm)
        accepted.append(item)
        if len(accepted) >= MAX_FOLLOW_UP_SUGGESTIONS:
            break

    return accepted


def build_initial_suggestions(
    dashboard_id: DashboardId,
    resolved: ResolvedChatContext | None = None,
) -> list[FollowUpSuggestion]:
    """Return verified starting suggestions tailored to each supported dashboard route."""
    ctx = resolved or ResolvedChatContext(
        dashboard_id=dashboard_id, route="/", tolerance="overlap"
    )
    raw_by_dash: dict[DashboardId, list[dict[str, Any]]] = {
        "guide": [
            {
                "suggestion_id": "guide_overview",
                "label": "Explain this dashboard",
                "question": "What does this dashboard represent?",
                "dashboard": "guide",
                "intent": "dashboard_summary",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "guide_summary",
                "label": "Summarize benchmark results",
                "question": "Summarize current benchmark results.",
                "dashboard": "guide",
                "intent": "dashboard_summary",
                "grounding_level": "capability",
            },
            {
                "suggestion_id": "guide_limitations",
                "label": "Explain main limitations",
                "question": "What are the main limitations?",
                "dashboard": "guide",
                "intent": "metrics_explanation",
                "grounding_level": "app_help",
            },
        ],
        "benchmark": [
            {
                "suggestion_id": "bench_summary",
                "label": "Summarize benchmark metrics",
                "question": "What is the overall benchmark summary?",
                "dashboard": "benchmark",
                "intent": "dashboard_summary",
                "grounding_level": "capability",
            },
            {
                "suggestion_id": "bench_inj_recall",
                "label": "Top injection recall",
                "question": "Which scanner has the highest injection recall?",
                "dashboard": "benchmark",
                "intent": "metrics_explanation",
                "grounding_level": "capability",
            },
            {
                "suggestion_id": "bench_classes",
                "label": "Supported weakness classes",
                "question": "Which weakness classes are represented?",
                "dashboard": "benchmark",
                "intent": "feature_help",
                "grounding_level": "app_help",
            },
        ],
        "scanners": [
            {
                "suggestion_id": "scan_compare",
                "label": "Compare Zizmor and Semgrep",
                "question": "Compare Zizmor and Semgrep.",
                "dashboard": "scanners",
                "intent": "scanner_comparison",
                "grounding_level": "capability",
            },
            {
                "suggestion_id": "scan_list",
                "label": "List evaluated scanners",
                "question": "Which scanners are evaluated?",
                "dashboard": "scanners",
                "intent": "dashboard_summary",
                "grounding_level": "capability",
            },
            {
                "suggestion_id": "scan_capabilities",
                "label": "Why capabilities matter",
                "question": "Why do scanner capabilities matter?",
                "dashboard": "scanners",
                "intent": "metrics_explanation",
                "grounding_level": "app_help",
            },
        ],
        "dataset_quality": [
            {
                "suggestion_id": "dq_summary",
                "label": "Explain dataset quality checks",
                "question": "What does the Dataset & Quality dashboard verify?",
                "dashboard": "dataset_quality",
                "intent": "dashboard_summary",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "dq_cases",
                "label": "Count evaluated benchmark cases",
                "question": "How many cases are evaluated in the Controlled Benchmark?",
                "dashboard": "dataset_quality",
                "intent": "metrics_explanation",
                "grounding_level": "capability",
            },
            {
                "suggestion_id": "dq_limits",
                "label": "Explain benchmark limitations",
                "question": "What are the limitations of the Controlled Benchmark dataset?",
                "dashboard": "dataset_quality",
                "intent": "metrics_explanation",
                "grounding_level": "app_help",
            },
        ],
        "corpus": [
            {
                "suggestion_id": "corp_what",
                "label": "What this corpus measures",
                "question": "What does the Real-World Corpus measure?",
                "dashboard": "corpus",
                "intent": "dashboard_summary",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "corp_findings",
                "label": "Count native findings",
                "question": "How many native findings are available?",
                "dashboard": "corpus",
                "intent": "structured_discovery",
                "grounding_level": "capability",
            },
            {
                "suggestion_id": "corp_no_recall",
                "label": "Why no recall is reported",
                "question": "Why is there no recall measurement in this corpus?",
                "dashboard": "corpus",
                "intent": "metrics_explanation",
                "grounding_level": "app_help",
            },
        ],
        "lab_operator": [
            {
                "suggestion_id": "lab_op_help",
                "label": "How Operator Mutation Lab works",
                "question": "How does the Operator Mutation Lab work?",
                "dashboard": "lab_operator",
                "intent": "feature_help",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "lab_op_twins",
                "label": "Explain safe twins and mutants",
                "question": "How are mutated workflows and safe twins evaluated?",
                "dashboard": "lab_operator",
                "intent": "general_gha_concept",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "lab_op_inj",
                "label": "Explain expression injection risk",
                "question": "Explain GitHub Actions expression injection risk.",
                "dashboard": "lab_operator",
                "intent": "general_gha_concept",
                "grounding_level": "app_help",
            },
        ],
        "lab_custom": [
            {
                "suggestion_id": "lab_cust_help",
                "label": "How Custom Free Edit works",
                "question": "How does Custom Free Edit evaluate workflow YAML?",
                "dashboard": "lab_custom",
                "intent": "feature_help",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "lab_cust_prt",
                "label": "Explain pull_request_target risk",
                "question": "Explain GitHub Actions pull_request_target risk.",
                "dashboard": "lab_custom",
                "intent": "general_gha_concept",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "lab_cust_perms",
                "label": "Explain excessive permissions",
                "question": "Why are excessive GITHUB_TOKEN permissions risky?",
                "dashboard": "lab_custom",
                "intent": "general_gha_concept",
                "grounding_level": "app_help",
            },
        ],
        "lab_upload": [
            {
                "suggestion_id": "lab_up_help",
                "label": "How uploaded YAML is handled",
                "question": "How does Upload Workflow YAML keep uploaded files isolated?",
                "dashboard": "lab_upload",
                "intent": "feature_help",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "lab_up_scanners",
                "label": "Explain scanner capabilities",
                "question": "Which weakness classes do the pinned scanners target?",
                "dashboard": "lab_upload",
                "intent": "feature_help",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "lab_up_pin",
                "label": "Explain unpinned actions risk",
                "question": "Why are unpinned third-party GitHub Actions risky?",
                "dashboard": "lab_upload",
                "intent": "general_gha_concept",
                "grounding_level": "app_help",
            },
        ],
        "ai": [
            {
                "suggestion_id": "ai_scope",
                "label": "Explain AI Analysis scope",
                "question": "What does the AI Analysis dashboard show?",
                "dashboard": "ai",
                "intent": "dashboard_summary",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "ai_guardrails",
                "label": "How AI outputs are grounded",
                "question": "How does GAMuT keep AI explanations grounded in evidence?",
                "dashboard": "ai",
                "intent": "feature_help",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "ai_advisory",
                "label": "Why AI narratives are advisory",
                "question": "Why are AI narratives separate from deterministic benchmark metrics?",
                "dashboard": "ai",
                "intent": "metrics_explanation",
                "grounding_level": "app_help",
            },
        ],
        "about": [
            {
                "suggestion_id": "about_project",
                "label": "Explain GAMuT objectives",
                "question": "What are the main objectives and limitations of GAMuT?",
                "dashboard": "about",
                "intent": "dashboard_summary",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "about_scanners",
                "label": "List the 8 pinned scanners",
                "question": "Which 8 security scanners are evaluated in GAMuT?",
                "dashboard": "about",
                "intent": "feature_help",
                "grounding_level": "app_help",
            },
            {
                "suggestion_id": "about_diff",
                "label": "Controlled Benchmark vs Corpus",
                "question": (
                    "What is the difference between Controlled Benchmark and Real-World Corpus?"
                ),
                "dashboard": "about",
                "intent": "metrics_explanation",
                "grounding_level": "app_help",
            },
        ],
    }
    return verify_follow_up_suggestions(
        raw_by_dash.get(dashboard_id, raw_by_dash["guide"]),
        resolved=ctx,
    )


def build_post_answer_suggestions(
    *,
    resolved: ResolvedChatContext,
    question: str,
    answer: str,
    status: ChatStatus,
    answer_mode: ChatAnswerMode,
    intent: ChatIntent,
    question_kind: QuestionKindLiteral | None = None,
    evidence_payloads: list[dict[str, Any]] | None = None,
    focus_res: FocusResolutionResult | None = None,
) -> list[FollowUpSuggestion]:
    """Generate and verify context-aware follow-up suggestions after a chat turn."""
    dash = resolved.dashboard_id
    payloads = evidence_payloads or []

    # Provider failure / rate limit / unsupported: never fabricate evidence-backed suggestions
    if status in ("error", "rate_limited", "unsupported") or answer_mode in (
        "provider_unavailable",
        "rate_limited",
        "unsupported",
    ):
        return []

    candidates: list[dict[str, Any]] = []
    focus_scanners = [s.label for s in focus_res.focus.scanners] if focus_res else []
    focus_cases = [c.entity_id for c in focus_res.focus.cases] if focus_res else []

    if status == "clarification" and len(focus_scanners) >= 2:
        for idx, sc in enumerate(focus_scanners[:2], 1):
            candidates.append(
                {
                    "suggestion_id": f"clarify_sc_{idx}",
                    "label": f"Check {sc} recall",
                    "question": f"What is {sc}'s injection recall?",
                    "dashboard": dash,
                    "intent": "metrics_explanation",
                    "grounding_level": "capability",
                }
            )
        candidates.append(
            {
                "suggestion_id": "clarify_pair",
                "label": f"Compare {focus_scanners[0]} & {focus_scanners[1]}",
                "question": f"Compare {focus_scanners[0]} and {focus_scanners[1]} for injection.",
                "dashboard": dash,
                "intent": "scanner_comparison",
                "grounding_level": "capability",
            }
        )
        return verify_follow_up_suggestions(
            candidates,
            resolved=resolved,
            current_question=question,
            evidence_payloads=payloads,
            focus_res=focus_res,
        )

    if answer_mode == "evidence_unavailable":
        return verify_follow_up_suggestions(
            build_initial_suggestions(dash, resolved),
            resolved=resolved,
            current_question=question,
            evidence_payloads=payloads,
            focus_res=focus_res,
        )

    # Focus- and evidence-aware post-answer candidates
    if len(focus_scanners) >= 2 and dash in ("benchmark", "scanners", "guide"):
        sa, sb = focus_scanners[0], focus_scanners[1]
        if question_kind != "disagreement":
            candidates.append(
                {
                    "suggestion_id": "pair_disagree",
                    "label": f"Where {sa} & {sb} disagree",
                    "question": f"Where do {sa} and {sb} disagree?",
                    "dashboard": dash,
                    "intent": "scanner_comparison",
                    "grounding_level": "evidence" if payloads else "capability",
                }
            )
        else:
            candidates.append(
                {
                    "suggestion_id": "pair_recall",
                    "label": f"Compare {sa} & {sb} recall",
                    "question": f"Compare {sa} and {sb} for injection.",
                    "dashboard": dash,
                    "intent": "scanner_comparison",
                    "grounding_level": "capability",
                }
            )
    elif len(focus_scanners) == 1 and dash in ("benchmark", "scanners"):
        sc = focus_scanners[0]
        partner = "semgrep" if sc != "semgrep" else "zizmor"
        candidates.append(
            {
                "suggestion_id": "sc_compare_partner",
                "label": f"Compare {sc} with {partner}",
                "question": f"Compare {sc} and {partner}.",
                "dashboard": dash,
                "intent": "scanner_comparison",
                "grounding_level": "capability",
            }
        )

    if focus_cases and dash in ("benchmark", "scanners", "dataset_quality"):
        cid = focus_cases[0]
        if "weakness class" not in question.lower():
            candidates.append(
                {
                    "suggestion_id": f"case_class_{cid}",
                    "label": f"Weakness class of case {cid}",
                    "question": f"What weakness class is involved in case {cid}?",
                    "dashboard": dash,
                    "intent": "workflow_explanation",
                    "grounding_level": "evidence" if payloads else "capability",
                    "entity_refs": [f"case:{cid}"],
                }
            )
        else:
            candidates.append(
                {
                    "suggestion_id": f"case_detail_{cid}",
                    "label": f"Explain case {cid} details",
                    "question": f"Explain case {cid}.",
                    "dashboard": dash,
                    "intent": "workflow_explanation",
                    "grounding_level": "evidence" if payloads else "capability",
                    "entity_refs": [f"case:{cid}"],
                }
            )

    if dash == "corpus":
        candidates.extend(
            [
                {
                    "suggestion_id": "corp_jaccard_explain",
                    "label": "Explain Jaccard agreement",
                    "question": "What does Jaccard similarity mean in the Real-World Corpus?",
                    "dashboard": "corpus",
                    "intent": "metrics_explanation",
                    "grounding_level": "app_help",
                },
                {
                    "suggestion_id": "corp_compare_zs",
                    "label": "Compare Zizmor & Semgrep findings",
                    "question": "Compare Zizmor and Semgrep findings in the Real-World Corpus.",
                    "dashboard": "corpus",
                    "intent": "scanner_comparison",
                    "grounding_level": "capability",
                },
            ]
        )

    # Top up with verified dashboard-appropriate defaults (deduped against current question)
    for init_item in build_initial_suggestions(dash, resolved):
        candidates.append(init_item.model_dump())

    return verify_follow_up_suggestions(
        candidates,
        resolved=resolved,
        current_question=question,
        evidence_payloads=payloads,
        focus_res=focus_res,
    )
