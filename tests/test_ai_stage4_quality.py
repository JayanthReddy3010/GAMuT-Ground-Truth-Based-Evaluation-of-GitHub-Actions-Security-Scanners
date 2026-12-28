"""Stage 4 tests: Evidence Budgeting, Claim Validation, Response Quality, Repair & Fallback."""

from __future__ import annotations

import json
import time

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.chat_engine import handle_chat
from gamut.ai.chat_schemas import ChatDashboardContext, ChatRequest
from gamut.ai.claim_validator import validate_orchestrated_claims
from gamut.ai.evidence import MAX_BUNDLE_BYTES
from gamut.ai.evidence_budget import classify_question_kind, select_and_budget_evidence
from gamut.ai.evidence_compaction import serialized_utf8_bytes
from gamut.ai.focus_contracts import (
    ConversationFocus,
    FocusEntityReference,
    FocusResolutionResult,
    FocusScope,
)
from gamut.ai.response_quality import evaluate_response_quality
from gamut.ai.service import AiConfig, AiProviderError, ToolCallRequest, ToolTurnResponse
from gamut.db.models.ops import AiCall


def _resolved(
    *,
    dashboard_id: str = "benchmark",
    route: str = "/benchmark",
    tolerance: str = "overlap",
    experiment_id: int = 3,
    case_id: int | None = None,
) -> ResolvedChatContext:
    return ResolvedChatContext(
        dashboard_id=dashboard_id,
        route=route,
        tolerance=tolerance,
        experiment_id=experiment_id,
        case_id=case_id,
    )


def _sample_part_a_matrix() -> dict:
    return {
        "scope": "part_a",
        "experiment": {"experiment_id": 3, "part": "A"},
        "tolerance": "overlap",
        "cells": [
            {
                "scanner_name": "zizmor",
                "weakness_class": "injection",
                "tp": 57,
                "denominator": 57,
                "recall": 1.0,
                "wilson_95": [0.9369, 1.0],
                "bootstrap_95": [1.0, 1.0],
            },
            {
                "scanner_name": "semgrep",
                "weakness_class": "injection",
                "tp": 57,
                "denominator": 57,
                "recall": 1.0,
                "wilson_95": [0.9369, 1.0],
                "bootstrap_95": [1.0, 1.0],
            },
            {
                "scanner_name": "actionlint",
                "weakness_class": "injection",
                "tp": 54,
                "denominator": 57,
                "recall": 54 / 57,
                "wilson_95": [0.856, 0.982],
                "bootstrap_95": [0.877, 1.0],
            },
            {
                "scanner_name": "gitleaks",
                "weakness_class": "secrets_exposure",
                "tp": 40,
                "denominator": 45,
                "recall": 40 / 45,
                "wilson_95": [0.76, 0.95],
                "bootstrap_95": [0.78, 0.96],
            },
        ],
        "twin_controls": [{"scanner_name": "zizmor", "passed": 57, "total": 57}],
        "partial": False,
        "evidence_refs": ["experiment:3", "scanner:9", "scanner:12"],
    }


def _sample_part_b_corpus() -> dict:
    return {
        "scope": "part_b",
        "experiment": {"experiment_id": 21, "part": "B"},
        "total_workflows": 653,
        "eligible_workflows": 650,
        "scanner_count": 8,
        "total_native_findings": 10158,
        "scanners": [
            {"scanner_name": "zizmor", "finding_count": 3879, "workflows_with_findings": 595},
            {"scanner_name": "semgrep", "finding_count": 1604, "workflows_with_findings": 407},
            {"scanner_name": "gitleaks", "finding_count": 0, "workflows_with_findings": 0},
        ],
        "pairwise_workflow_jaccard": [
            {"scanner_a": "zizmor", "scanner_b": "semgrep", "jaccard": 0.64}
        ],
        "partial": False,
        "evidence_refs": ["experiment:21", "scanner:9", "scanner:12", "scanner:14"],
    }


# --- A. Evidence Budgeting ---


def test_evidence_budgeting_deterministic_unicode_and_limits() -> None:
    matrix = _sample_part_a_matrix()
    corpus = _sample_part_b_corpus()
    res = _resolved()

    # Small evidence fits unchanged and preserves metadata
    small = select_and_budget_evidence(
        "How did zizmor perform on injection?", [matrix], resolved=res
    )
    assert small.question_kind == "recall"
    assert small.total_selected_bytes <= MAX_BUNDLE_BYTES
    assert small.partial is False
    assert small.critical_metadata_preserved is True

    # Deduplicates identical payloads
    dup = select_and_budget_evidence(
        "How did zizmor perform on injection?", [matrix, matrix], resolved=res
    )
    assert len(dup.selected_payloads) == 1

    # Question-aware prioritization + tight budget compaction + Unicode UTF-8 safety
    big_cells = [
        {
            "scanner_name": "zizmor" if i == 0 else f"scanner_unicode_é🔍_{i}",
            "weakness_class": "injection",
            "tp": 57,
            "denominator": 57,
            "recall": 1.0,
            "bootstrap_95": [0.9, 1.0],
            "note": "résumé naïve " * 40,
        }
        for i in range(60)
    ]
    oversized_matrix = {**_sample_part_a_matrix(), "cells": big_cells}
    focus_res = FocusResolutionResult(
        focus=ConversationFocus(
            conversation_id="c1",
            scope=FocusScope(
                dashboard_id="benchmark",
                route="/benchmark",
                scientific_scope="controlled_benchmark",
                experiment_id=3,
                tolerance="overlap",
            ),
            scanners=[
                FocusEntityReference(
                    entity_type="scanner",
                    entity_id=9,
                    canonical_ref="scanner:9",
                    label="zizmor",
                )
            ],
            weakness_classes=["injection"],
        ),
        resolution_source="explicit_user",
    )
    budgeted = select_and_budget_evidence(
        "What is zizmor's injection recall?",
        [corpus, oversized_matrix],
        resolved=res,
        focus_res=focus_res,
        max_bundle_bytes=4096,
    )
    assert budgeted.total_selected_bytes <= 4096
    assert budgeted.partial is True
    assert budgeted.omitted_sections
    assert budgeted.critical_metadata_preserved is True
    # Resulting JSON is valid UTF-8 JSON
    dumped = json.dumps(budgeted.selected_payloads, ensure_ascii=False)
    assert json.loads(dumped) == budgeted.selected_payloads

    # Empty & boundary cases
    empty_b = select_and_budget_evidence("What does this dashboard represent?", [], resolved=res)
    assert empty_b.total_selected_bytes == 0
    assert empty_b.selected_payloads == []


# --- B, C, D. Claim Validation (Numerical, Scope, Entity Attribution & IDs) ---


def test_claim_validation_numerical_attribution_scope_and_ids() -> None:
    matrix = _sample_part_a_matrix()
    corpus = _sample_part_b_corpus()
    res_a = _resolved()
    res_b = _resolved(dashboard_id="corpus", route="/corpus", experiment_id=21)

    # Valid rounded percentage + ratio
    ok_rep = validate_orchestrated_claims(
        "Actionlint detected 54 of 57 eligible injection cases (94.74% recall).",
        evidence_payloads=[matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
    )
    assert ok_rep.passed is True

    # Ratio-percentage mismatch (54/57 != 98%)
    bad_ratio = validate_orchestrated_claims(
        "Actionlint detected 54 of 57 cases (98% recall).",
        evidence_payloads=[matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
    )
    assert bad_ratio.passed is False
    assert any("ratio_percentage_mismatch" in r or "ungrounded_numbers" in r for r in bad_ratio.failure_reasons)

    # Impossible >100% recall
    bad_imp = validate_orchestrated_claims(
        "Zizmor achieved 120% recall.",
        evidence_payloads=[matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
    )
    assert bad_imp.passed is False

    # Wrong scanner attribution ("Gitleaks produced 3,879 findings" when 3,879 belongs to Zizmor)
    bad_attr = validate_orchestrated_claims(
        "Gitleaks produced 3,879 findings in the Real-World Corpus.",
        evidence_payloads=[corpus],
        used_part_a=False,
        used_part_b=True,
        resolved=res_b,
    )
    assert bad_attr.passed is False
    assert any("entity_metric_mismatch:gitleaks" in r for r in bad_attr.failure_reasons)

    # Markdown table row attribution failure
    bad_table = validate_orchestrated_claims(
        "| Scanner | Findings |\n|---|---|\n| gitleaks | 3,879 |",
        evidence_payloads=[corpus],
        used_part_a=False,
        used_part_b=True,
        resolved=res_b,
    )
    assert bad_table.passed is False

    # Corpus recall / Jaccard-as-accuracy / universal winner rejected
    bad_corpus_recall = validate_orchestrated_claims(
        "The Real-World Corpus demonstrates benchmark recall is 95%.",
        evidence_payloads=[corpus],
        used_part_a=False,
        used_part_b=True,
        resolved=res_b,
    )
    assert bad_corpus_recall.passed is False

    bad_jaccard = validate_orchestrated_claims(
        "Jaccard similarity proves accuracy in the Real-World Corpus.",
        evidence_payloads=[corpus],
        used_part_a=False,
        used_part_b=True,
        resolved=res_b,
    )
    assert bad_jaccard.passed is False

    bad_winner = validate_orchestrated_claims(
        "Zizmor is the best overall scanner across all workflows.",
        evidence_payloads=[matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
    )
    assert bad_winner.passed is False

    # Fabricated case ID rejected; unregistered Trivy metric rejected; partiality overclaim rejected
    disagreement = {
        "scope": "part_a",
        "experiment": {"experiment_id": 3, "part": "A"},
        "tolerance": "overlap",
        "scanner_a": "zizmor",
        "scanner_b": "semgrep",
        "items": [{"case_id": 208, "workflow_id": 58}],
        "evidence_refs": ["case:208", "workflow:58"],
        "partial": True,
    }
    bad_case = validate_orchestrated_claims(
        "Case #999999 shows a miss, and Trivy had 100% recall. All results are complete.",
        evidence_payloads=[disagreement, matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
        any_partial=True,
    )
    assert bad_case.passed is False
    assert any("unverified_entity_id:case:999999" in r for r in bad_case.failure_reasons)
    assert any("unregistered_scanner_metric_claim:trivy" in r for r in bad_case.failure_reasons)
    assert any("partial_evidence_claimed_exhaustive" in r for r in bad_case.failure_reasons)

    # Inverted ground-truth claim rejected; Actionlint falsely claiming 1.0 recall rejected
    bad_inv = validate_orchestrated_claims(
        "The Controlled Benchmark does not have exhaustive ground truth, unlike the Real-World Corpus.",
        evidence_payloads=[matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
    )
    assert bad_inv.passed is False
    assert "inverted_ground_truth_scope_claim" in bad_inv.failure_reasons

    bad_perfect = validate_orchestrated_claims(
        "Zizmor and actionlint both have a recall of 1.0 for injection.",
        evidence_payloads=[matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
    )
    assert bad_perfect.passed is False
    assert "ungrounded_perfect_recall_claim:actionlint" in bad_perfect.failure_reasons

    # 95% Wilson CI after 57/57 must NOT trigger ratio_percentage_mismatch
    ok_ci = validate_orchestrated_claims(
        "Zizmor detected 57/57 injection cases (95% Wilson CI: [0.9369, 1.0]).",
        evidence_payloads=[matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
    )
    assert ok_ci.passed is True

    # Reversed ratio (57 of 54) and contradictory corpus claim rejected
    bad_rev = validate_orchestrated_claims(
        "Actionlint detected 57 of 54 cases.",
        evidence_payloads=[matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
    )
    assert bad_rev.passed is False
    assert "impossible_ratio:57/54" in bad_rev.failure_reasons

    bad_contra = validate_orchestrated_claims(
        "The corpus cannot establish recall, but its recall is 95%.",
        evidence_payloads=[corpus],
        used_part_a=False,
        used_part_b=True,
        resolved=res_b,
    )
    assert bad_contra.passed is False

    # CI upper bound (98%) or decimal confusion (0.9474%) rejected for recall; 'and'-clause checked
    assert (
        validate_orchestrated_claims(
            "Actionlint achieved 98% recall on injection.",
            evidence_payloads=[matrix],
            used_part_a=True,
            used_part_b=False,
            resolved=res_a,
        ).passed
        is False
    )
    assert (
        validate_orchestrated_claims(
            "Actionlint achieved 0.9474% recall.",
            evidence_payloads=[matrix],
            used_part_a=True,
            used_part_b=False,
            resolved=res_a,
        ).passed
        is False
    )
    assert (
        validate_orchestrated_claims(
            "Gitleaks produced 3,879 findings and Zizmor produced 0 findings.",
            evidence_payloads=[corpus],
            used_part_a=False,
            used_part_b=True,
            resolved=res_b,
        ).passed
        is False
    )


# --- E. Response Quality ---


def test_response_quality_alignment_and_leakage_checks() -> None:
    matrix = _sample_part_a_matrix()
    corpus = _sample_part_b_corpus()
    res = _resolved()

    # Limitations plural should classify as limitations even with active comparison focus
    focus_cmp = FocusResolutionResult(
        focus=ConversationFocus(
            conversation_id="c-cmp",
            scope=FocusScope(
                dashboard_id="benchmark",
                route="/benchmark",
                scientific_scope="controlled_benchmark",
                experiment_id=3,
                tolerance="overlap",
            ),
            scanners=[
                FocusEntityReference(
                    entity_type="scanner",
                    entity_id=9,
                    canonical_ref="scanner:9",
                    label="zizmor",
                ),
                FocusEntityReference(
                    entity_type="scanner",
                    entity_id=12,
                    canonical_ref="scanner:12",
                    label="semgrep",
                ),
            ],
        ),
        resolution_source="inherited_focus",
    )
    assert (
        classify_question_kind(
            "What are the limitations of these benchmark results?",
            resolved=res,
            focus_res=focus_cmp,
        )
        == "limitations"
    )
    assert (
        classify_question_kind(
            "What does Jaccard similarity mean?",
            resolved=res,
            focus_res=focus_cmp,
        )
        in ("corpus", "methodology")
    )

    # Raw JSON rejected
    q_kind = classify_question_kind("Summarize benchmark", resolved=res)
    ok_json, r_json = evaluate_response_quality(
        '{"experiment": {"experiment_id": 3}, "cells": []}',
        question="Summarize benchmark",
        question_kind=q_kind,
        evidence_payloads=[matrix],
    )
    assert ok_json is False
    assert "raw_json_output" in r_json

    # Internal leakage rejected
    ok_leak, r_leak = evaluate_response_quality(
        "Stage 4 used MAX_BUNDLE_BYTES to fetch ai_retrieval_chunk rows.",
        question="Summarize benchmark",
        question_kind=q_kind,
        evidence_payloads=[matrix],
    )
    assert ok_leak is False
    assert "internal_implementation_leakage" in r_leak

    # Count question without number rejected
    cnt_kind = classify_question_kind("How many scanners are available?", resolved=res)
    ok_cnt, r_cnt = evaluate_response_quality(
        "GAMuT evaluates security scanners for GitHub Actions.",
        question="How many scanners are available?",
        question_kind=cnt_kind,
        evidence_payloads=[matrix],
    )
    assert ok_cnt is False
    assert "missing_requested_count" in r_cnt

    # Count question with wrong entity ("300 workflows" for "How many scanners?") rejected
    ok_ent, r_ent = evaluate_response_quality(
        "GAMuT has 300 workflows.",
        question="How many scanners are available?",
        question_kind=cnt_kind,
        evidence_payloads=[matrix],
    )
    assert ok_ent is False
    assert "missing_requested_entity:scanner" in r_ent

    # Corpus recall question without negation rejected
    ok_cr, r_cr = evaluate_response_quality(
        "The Real-World Corpus contains 10,158 native findings.",
        question="Can this corpus establish recall?",
        question_kind="corpus",
        evidence_payloads=[corpus],
    )
    assert ok_cr is False
    assert "missing_corpus_no_ground_truth_negation" in r_cr


# --- F. Bounded Repair, Deterministic Fallback & Timeout Preservation ---


class _RepairMockProvider:
    """First emits an invalid universal winner claim, then repairs on correction prompt."""

    def __init__(self, *, always_invalid: bool = False, slow_seconds: float = 0.0) -> None:
        self.always_invalid = always_invalid
        self.slow_seconds = slow_seconds
        self.calls = 0

    def generate_tool_turn(
        self,
        messages: list[dict],
        *,
        system_prompt: str,
        tools: list[dict],
        temperature: float = 0.0,
        timeout_seconds: float | None = None,
    ) -> ToolTurnResponse:
        if self.slow_seconds:
            time.sleep(self.slow_seconds)
        self.calls += 1
        if self.calls == 1:
            return ToolTurnResponse(
                text="",
                tool_calls=[
                    ToolCallRequest(
                        id="tc-1",
                        name="get_scanner_class_matrix",
                        arguments={"weakness_class": "injection", "tolerance": "overlap"},
                    )
                ],
                provider="mock",
                model="mock-repair",
                model_version="1",
            )
        if self.calls == 2 or self.always_invalid:
            return ToolTurnResponse(
                text="Zizmor is the best overall scanner across all workflows with 99.9% recall.",
                tool_calls=[],
                provider="mock",
                model="mock-repair",
                model_version="1",
            )
        return ToolTurnResponse(
            text=(
                "In the Controlled Benchmark (overlap tolerance), Zizmor and Semgrep both "
                "detected 57 of 57 eligible injection cases (100% recall), while Actionlint "
                "detected 54 of 57 (94.74%)."
            ),
            tool_calls=[],
            provider="mock",
            model="mock-repair",
            model_version="1",
        )


def test_repair_single_attempt_fallback_and_audit_logging(
    app_engine, clean_tables, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = AiConfig(
        provider="ollama",
        model="qwen2.5:3b",
        model_version="latest",
        base_url="http://127.0.0.1:11434",
        api_key="",
        temperature=0.0,
        timeout_seconds=10.0,
        rate_limit_per_min=100,
    )
    monkeypatch.setattr("gamut.ai.chat_engine.get_ai_config", lambda: cfg)

    # Mock execute_registered_tool so test works cleanly on empty gamut_test
    from gamut.ai.tool_registry import ToolExecutionOutput

    matrix = _sample_part_a_matrix()
    monkeypatch.setattr(
        "gamut.ai.orchestrator.execute_registered_tool",
        lambda db, name, args: ToolExecutionOutput(
            tool_name=name,
            validated_args=args,
            payload=matrix,
            byte_size=serialized_utf8_bytes(matrix),
            evidence_refs=["experiment:3"],
            partial=False,
            limitations=[],
        ),
    )

    with Session(app_engine) as db:
        # 1. Invalid draft repaired in exactly 1 repair turn -> repair_succeeded=True
        p_rep = _RepairMockProvider(always_invalid=False)
        monkeypatch.setattr("gamut.ai.chat_engine.get_ai_provider", lambda _c: p_rep)
        req1 = ChatRequest(
            message="Which scanner has the highest injection recall?",
            conversation_id="conv-s4-repair",
            context=ChatDashboardContext(
                dashboard_id="benchmark", route="/benchmark", part="A", tolerance="overlap"
            ),
        )
        r1 = handle_chat(db, req1)
        assert r1.status == "answered"
        assert "57 of 57" in r1.answer
        row1 = db.execute(select(AiCall).where(AiCall.id == r1.call_id)).scalar_one()
        meta1 = (row1.number_check_result or {}).get("input_evidence_refs") or {}
        assert meta1.get("repair_attempted") is True
        assert meta1.get("repair_succeeded") is True
        assert meta1.get("deterministic_fallback_used") is False

        # 2. Repair still invalid -> bounded to 1 repair, deterministic fallback used
        p_fb = _RepairMockProvider(always_invalid=True)
        monkeypatch.setattr("gamut.ai.chat_engine.get_ai_provider", lambda _c: p_fb)
        req2 = ChatRequest(
            message="Which scanner has the highest injection recall?",
            conversation_id="conv-s4-fallback",
            context=ChatDashboardContext(
                dashboard_id="benchmark", route="/benchmark", part="A", tolerance="overlap"
            ),
        )
        r2 = handle_chat(db, req2)
        assert r2.status == "answered"
        assert "57/57" in r2.answer
        assert p_fb.calls <= 3  # 1 tool call + 1 invalid draft + 1 invalid repair
        row2 = db.execute(select(AiCall).where(AiCall.id == r2.call_id)).scalar_one()
        meta2 = (row2.number_check_result or {}).get("input_evidence_refs") or {}
        assert meta2.get("repair_attempted") is True
        assert meta2.get("repair_succeeded") is False
        assert meta2.get("deterministic_fallback_used") is True

        # 3. Provider error without evidence returns safe error
        class _FailProvider:
            def generate_tool_turn(self, *args, **kwargs):
                raise AiProviderError("provider unavailable")

        monkeypatch.setattr("gamut.ai.chat_engine.get_ai_provider", lambda _c: _FailProvider())
        r3 = handle_chat(db, req2)
        assert r3.status == "error"
        assert r3.answer_mode == "provider_unavailable"
        assert "provider unavailable" not in r3.answer.lower()


def test_stage4_remediation_ground_truth_universal_jaccard_and_leakage() -> None:
    matrix = _sample_part_a_matrix()
    corpus = _sample_part_b_corpus()
    res_a = _resolved()
    res_b = _resolved(dashboard_id="corpus", route="/corpus", experiment_id=21)

    # 1. Ground-truth positive statement passes; inversion rejected
    ok_gt = validate_orchestrated_claims(
        "The Controlled Benchmark has deterministic ground-truth mutations, while the Real-World Corpus lacks exhaustive ground truth.",
        evidence_payloads=[],
        used_part_a=False,
        used_part_b=False,
        resolved=res_a,
    )
    assert ok_gt.passed is True

    bad_gt = validate_orchestrated_claims(
        "The Controlled Benchmark has a known limitation in measuring recall due to the absence of ground truth.",
        evidence_payloads=[],
        used_part_a=False,
        used_part_b=False,
        resolved=res_a,
    )
    assert bad_gt.passed is False
    assert "inverted_ground_truth_scope_claim" in bad_gt.failure_reasons

    # 2. Unsupported universal recall ("all scanners ... 1.0") rejected; scoped recall passes
    ok_scoped = validate_orchestrated_claims(
        "For injection, zizmor has 57/57 (100.0% recall) and actionlint has 54/57 (94.74% recall).",
        evidence_payloads=[matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
    )
    assert ok_scoped.passed is True

    bad_univ = validate_orchestrated_claims(
        "For injection, the recall for all scanners is 1.0.",
        evidence_payloads=[matrix],
        used_part_a=True,
        used_part_b=False,
        resolved=res_a,
    )
    assert bad_univ.passed is False
    assert "ungrounded_universal_perfect_recall_claim" in bad_univ.failure_reasons

    # 3. Correct Jaccard entities pass; wrong workflow-vs-workflow definition rejected
    ok_jac = validate_orchestrated_claims(
        "Jaccard similarity in the Real-World Corpus measures pairwise overlap between pairs of scanners.",
        evidence_payloads=[corpus],
        used_part_a=False,
        used_part_b=True,
        resolved=res_b,
    )
    assert ok_jac.passed is True

    bad_jac = validate_orchestrated_claims(
        "Jaccard similarity in the Real-World Corpus refers to pairwise agreement between different workflows.",
        evidence_payloads=[],
        used_part_a=False,
        used_part_b=False,
        resolved=res_b,
    )
    assert bad_jac.passed is False
    assert "jaccard_wrong_entity_definition" in bad_jac.failure_reasons

    # 4. Irrelevant evidence for disagreement question rejected
    search_payload = {
        "scope": "part_a",
        "entity_kind": "case",
        "items": [{"case_id": 8, "weakness_class": "excessive_permissions"}],
        "pagination": {"page": 1, "page_size": 20, "total": 76},
    }
    q_ok, q_reasons = evaluate_response_quality(
        "Found 20 excessive_permissions cases.",
        question="Where do they disagree?",
        question_kind="disagreement",
        evidence_payloads=[search_payload],
    )
    assert q_ok is False
    assert "irrelevant_evidence_for_question:disagreement" in q_reasons

    # 5. Internal error / retry / experiment-ID leakage rejected
    for leaked in (
        "We have encountered a retry limit exceeded issue while fetching cases.",
        "Given the repeated issue with the experiment ID, let's fetch recall again.",
    ):
        lk_ok, lk_reasons = evaluate_response_quality(
            leaked,
            question="Show disagreement cases.",
            question_kind="disagreement",
            evidence_payloads=[],
        )
        assert lk_ok is False
        assert "internal_implementation_leakage" in lk_reasons


def test_stage4_remediation_zero_fallback_pagination_and_empty_evidence(
    app_engine, clean_tables, monkeypatch
) -> None:
    from gamut.ai.orchestrator import _deterministic_fallback_summary, run_bounded_orchestration
    from gamut.ai.service import AiConfig, ToolTurnResponse

    # Filtered 0 corpus workflows must not report factual zero findings
    zero_corpus = _deterministic_fallback_summary(
        [{"total_workflows": 0, "eligible_workflows": 0, "total_native_findings": 0, "scanners": []}],
        [],
        question_kind="count",
    )
    assert "does not indicate zero corpus findings" in zero_corpus

    # Empty search result must not report factual total of zero
    zero_search = _deterministic_fallback_summary(
        [{"entity_kind": "finding", "items": [], "pagination": {"page": 1, "total": 0}}],
        [],
        question_kind="count",
    )
    assert "rather than a verified total of zero" in zero_search

    # Empty page with known nonzero total discloses actual total
    empty_page = _deterministic_fallback_summary(
        [{"entity_kind": "case", "items": [], "pagination": {"page": 3, "total": 42}}],
        [],
        question_kind="count",
    )
    assert "Page 3 returned no items, although 42 matching case record(s) exist in total." in empty_page

    # Pagination with nonzero total discloses slice vs total
    paged = _deterministic_fallback_summary(
        [{"entity_kind": "case", "items": [{"case_id": 1}], "pagination": {"page": 1, "total": 76}}],
        [],
        question_kind="count",
    )
    assert "1 of 76" in paged

    # Irrelevant search payload on disagreement question returns explicit insufficiency
    irrel = _deterministic_fallback_summary(
        [{"entity_kind": "case", "items": [{"case_id": 8}], "pagination": {"page": 1, "total": 76}}],
        [],
        question_kind="disagreement",
    )
    assert "could not retrieve scanner disagreement evidence" in irrel

    # Empty evidence fallback sets evidence_status='unavailable', never 'not_applicable'
    class _AlwaysInvalidNoTools:
        def generate_tool_turn(self, *args, **kwargs):
            return ToolTurnResponse(
                text="Zizmor is the best overall scanner.",
                tool_calls=[],
                provider="ollama",
                model="qwen2.5:3b",
                model_version="latest",
                fallback_activated=True,
            )

    cfg = AiConfig(
        provider="gemini",
        model="gemini-3.5-flash-lite",
        model_version="latest",
        base_url="http://127.0.0.1:11434",
        api_key="test-key",
        temperature=0.0,
        timeout_seconds=10.0,
        rate_limit_per_min=60,
        fallback_provider="ollama",
        fallback_model="qwen2.5:3b",
    )
    with Session(app_engine) as db:
        req = ChatRequest(
            message="Summarize the current comparison in simple language.",
            context=ChatDashboardContext(dashboard_id="scanners", route="/scanners", part="A"),
        )
        resp = run_bounded_orchestration(
            db,
            req=req,
            resolved=_resolved(dashboard_id="scanners", route="/scanners"),
            cfg=cfg,
            provider=_AlwaysInvalidNoTools(),
        )
        assert resp.answer_mode == "evidence_unavailable"
        assert resp.evidence_status == "unavailable"


def test_stage4_remediation_history_bounds_and_provider_attribution(
    app_engine, clean_tables, monkeypatch
) -> None:
    from pydantic import ValidationError

    from gamut.ai.chat_engine import handle_chat
    from gamut.ai.chat_schemas import MAX_CHAT_HISTORY_TURNS, ChatHistoryTurn
    from gamut.ai.service import ToolTurnResponse

    ctx = ChatDashboardContext(dashboard_id="guide", route="/")
    turns_6 = [
        ChatHistoryTurn(role="user" if i % 2 == 0 else "assistant", content=f"Turn {i}")
        for i in range(MAX_CHAT_HISTORY_TURNS)
    ]
    req_ok = ChatRequest(message="What does this dashboard represent?", context=ctx, history=turns_6)
    assert len(req_ok.history) == 6

    turns_7 = [*turns_6, ChatHistoryTurn(role="user", content="Turn 6")]
    with pytest.raises(ValidationError):
        ChatRequest(message="What does this dashboard represent?", context=ctx, history=turns_7)

    class _ProviderAttrMock:
        def __init__(self, *, provider: str, model: str, fallback: bool) -> None:
            self.provider = provider
            self.model = model
            self.fallback = fallback

        def generate_tool_turn(self, *args, **kwargs):
            return ToolTurnResponse(
                text="This dashboard summarizes Part A Controlled Benchmark and Part B Real-World Corpus.",
                tool_calls=[],
                provider=self.provider,
                model=self.model,
                model_version="latest",
                fallback_activated=self.fallback,
            )

    with Session(app_engine) as db:
        monkeypatch.setattr(
            "gamut.ai.chat_engine.get_ai_provider",
            lambda _c: _ProviderAttrMock(
                provider="gemini", model="gemini-3.5-flash-lite", fallback=False
            ),
        )
        rg = handle_chat(db, req_ok)
        assert rg.status == "answered"
        row_g = db.execute(select(AiCall).where(AiCall.id == rg.call_id)).scalar_one()
        assert row_g.model == "gemini-3.5-flash-lite"
        assert (row_g.number_check_result or {}).get("input_evidence_refs", {}).get("fallback_activated") is False

        monkeypatch.setattr(
            "gamut.ai.chat_engine.get_ai_provider",
            lambda _c: _ProviderAttrMock(
                provider="ollama", model="qwen2.5:3b", fallback=True
            ),
        )
        ro = handle_chat(db, req_ok)
        assert ro.status == "answered"
        row_o = db.execute(select(AiCall).where(AiCall.id == ro.call_id)).scalar_one()
        assert row_o.model == "qwen2.5:3b"
        assert (row_o.number_check_result or {}).get("input_evidence_refs", {}).get("fallback_activated") is True
