"""Stage 7 tests: advanced analytical responses, structured reports, and claim guards."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.chat_schemas import ChatDashboardContext, ChatRequest
from gamut.ai.claim_validator import validate_orchestrated_claims
from gamut.ai.evidence import MAX_BUNDLE_BYTES
from gamut.ai.evidence_budget import classify_question_kind
from gamut.ai.orchestrator import (
    MAX_EVIDENCE_CALLS,
    MAX_ORCHESTRATION_STEPS,
    run_bounded_orchestration,
)
from gamut.ai.prompts import MAX_PROMPT_BYTES
from gamut.ai.report_contracts import MAX_REPORT_BYTES, AnalyticalReport, ReportSection
from gamut.ai.reporting import build_structured_report, is_structured_report_request
from gamut.ai.response_quality import evaluate_response_quality
from gamut.ai.service import AiConfig, AiProviderError, ToolCallRequest, ToolTurnResponse
from gamut.ai.tool_registry import TOOL_REGISTRY
from gamut.db.models.retrieval import AiRetrievalChunk


def _test_cfg() -> AiConfig:
    return AiConfig(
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


def test_stage7_report_request_detection_avoids_brittle_keywords() -> None:
    assert not is_structured_report_request("What did zizmor report on case 208?")
    assert not is_structured_report_request("Show reported findings in the corpus")
    assert not is_structured_report_request("Compare zizmor and semgrep on injection")
    assert is_structured_report_request("Generate an analytical report for Experiment 3")
    assert is_structured_report_request("Write a comparison report for zizmor and semgrep")
    assert is_structured_report_request("Create a corpus report")
    assert is_structured_report_request("Give me a structured report on the Controlled Benchmark")
    assert is_structured_report_request("Generate a scanner-class coverage report for Experiment 3")
    assert is_structured_report_request("Generate a disagreement report comparing zizmor and semgrep")

    resolved = ResolvedChatContext(dashboard_id="benchmark", route="/benchmark", tolerance="overlap")
    assert (
        classify_question_kind("Generate an analytical report for Experiment 3", resolved=resolved)
        == "report"
    )
    assert (
        classify_question_kind("What did zizmor report on case 208?", resolved=resolved)
        != "report"
    )


def test_stage7_report_contracts_and_size_bounds() -> None:
    with pytest.raises(ValidationError):
        AnalyticalReport(
            report_id="rep-1",
            title="Test Report",
            analytical_question="Q",
            scope="part_a",
            sections=[
                ReportSection(
                    section_id="sec-1",
                    heading="Summary",
                    kind="executive_summary",
                    content="Body",
                )
            ],
            unknown_field="forbidden",  # type: ignore[call-arg]
        )

    resolved = ResolvedChatContext(
        dashboard_id="benchmark",
        route="/benchmark",
        experiment_id=3,
        tolerance="overlap",
    )
    huge_sections = "\n".join(
        f"## Section {i}\n" + ("Detail " * 350) for i in range(1, 10)
    )
    rep = build_structured_report(
        question="Generate a benchmark report",
        answer_text=huge_sections,
        resolved=resolved,
        evidence_payloads=[{"scope": "part_a", "accepted_case_count": 300, "scanners": []}],
        allowed_refs=["app:benchmark", "experiment:3"],
        limitations=["Bounded test limitation."],
        any_partial=True,
        deterministic_fallback_used=False,
    )
    assert rep.partial is True
    assert rep.scope == "part_a"
    assert len(rep.model_dump_json().encode("utf-8")) <= MAX_REPORT_BYTES


def test_stage7_claim_validator_rejects_stat_sig_and_causal_claims() -> None:
    resolved = ResolvedChatContext(dashboard_id="benchmark", route="/benchmark", tolerance="overlap")
    payloads = [
        {
            "scope": "part_a",
            "experiment_id": 3,
            "tolerance": "overlap",
            "accepted_case_count": 300,
            "scanner_count": 8,
            "scanners": [
                {
                    "scanner_name": "zizmor",
                    "total_tp": 120,
                    "total_evaluable_denominator": 150,
                    "micro_evaluable_recall": 0.8,
                    "evaluable_classes": 4,
                }
            ],
        }
    ]
    bad_sig = validate_orchestrated_claims(
        "zizmor achieved 80% recall, which is statistically significant (p < 0.05).",
        evidence_payloads=payloads,
        used_part_a=True,
        used_part_b=False,
        resolved=resolved,
    )
    assert not bad_sig.passed
    assert "unsupported_statistical_significance_claim" in bad_sig.failure_reasons

    bad_causal = validate_orchestrated_claims(
        "This proves that zizmor causes higher detection across workflows.",
        evidence_payloads=payloads,
        used_part_a=True,
        used_part_b=False,
        resolved=resolved,
    )
    assert not bad_causal.passed
    assert "unsupported_causal_claim" in bad_causal.failure_reasons

    good_negated = validate_orchestrated_claims(
        "zizmor achieved 120/150 (80.0%); this does not establish statistical significance.",
        evidence_payloads=payloads,
        used_part_a=True,
        used_part_b=False,
        resolved=resolved,
    )
    assert good_negated.passed


def test_stage7_orchestrator_structured_report_and_fallback(app_engine: Any) -> None:
    assert len(TOOL_REGISTRY) == 6
    assert MAX_ORCHESTRATION_STEPS == 6
    assert MAX_EVIDENCE_CALLS == 4
    assert MAX_BUNDLE_BYTES == 65536
    assert MAX_PROMPT_BYTES == 75000

    class _ReportProvider:
        def __init__(self) -> None:
            self.step = 0

        def generate_tool_turn(self, *args: Any, **kwargs: Any) -> ToolTurnResponse:
            self.step += 1
            if self.step == 1:
                return ToolTurnResponse(
                    text=None,
                    tool_calls=[
                        ToolCallRequest(
                            id="tc-rep-1",
                            name="search_hybrid_evidence",
                            arguments={
                                "query": "Controlled Benchmark methodology",
                                "dashboard_id": "benchmark",
                                "use_semantic": False,
                            },
                        )
                    ],
                    provider="gemini",
                    model="gemini-3.5-flash-lite",
                    model_version="latest",
                    fallback_activated=False,
                )
            return ToolTurnResponse(
                text=(
                    "## Executive Summary\n"
                    "The Controlled Benchmark methodology uses deterministic ground-truth "
                    "mutations and safe twins.\n\n"
                    "## Limitations\n"
                    "Aggregate micro-recall is not comparable across scanners supporting "
                    "different weakness-class sets."
                ),
                tool_calls=[],
                provider="gemini",
                model="gemini-3.5-flash-lite",
                model_version="latest",
                fallback_activated=False,
            )

    with Session(app_engine) as db:
        db.add(
            AiRetrievalChunk(
                chunk_id="doc-s7-bench-1",
                source_type="documentation",
                source_id="docs/methodology",
                title="Controlled Benchmark Methodology",
                section_path="Methodology",
                content=(
                    "The Controlled Benchmark methodology uses deterministic ground-truth "
                    "mutations and safe twins."
                ),
                content_hash="a" * 64,
                provenance="documentation",
                part="reference",
                active=True,
            )
        )
        db.commit()
        resp = run_bounded_orchestration(
            db,
            req=ChatRequest(
                message="Generate an analytical report for the Controlled Benchmark",
                context=ChatDashboardContext(
                    dashboard_id="benchmark", route="/benchmark", part="A"
                ),
            ),
            resolved=ResolvedChatContext(
                dashboard_id="benchmark", route="/benchmark", tolerance="overlap"
            ),
            cfg=_test_cfg(),
            provider=_ReportProvider(),
        )
        assert resp.status == "answered"
        assert resp.answer_mode == "grounded_evidence"
        assert resp.report is not None
        assert resp.report.scope == "part_a"
        assert resp.report.generated_by == "orchestrator_llm"
        assert len(resp.report.sections) >= 2
        assert any(s.kind == "executive_summary" for s in resp.report.sections)
        assert any(s.kind == "limitations" for s in resp.report.sections)

    class _FallbackAfterToolProvider:
        def __init__(self) -> None:
            self.step = 0

        def generate_tool_turn(self, *args: Any, **kwargs: Any) -> ToolTurnResponse:
            self.step += 1
            if self.step == 1:
                return ToolTurnResponse(
                    text=None,
                    tool_calls=[
                        ToolCallRequest(
                            id="tc-rep-corp-1",
                            name="search_hybrid_evidence",
                            arguments={
                                "query": "Real-World Corpus native findings",
                                "dashboard_id": "corpus",
                                "use_semantic": False,
                            },
                        )
                    ],
                    provider="gemini",
                    model="gemini-3.5-flash-lite",
                    model_version="latest",
                    fallback_activated=False,
                )
            raise AiProviderError("Simulated provider outage during report synthesis")

    with Session(app_engine) as db:
        db.add(
            AiRetrievalChunk(
                chunk_id="corp-s7-wf-1",
                source_type="workflow_summary",
                source_id="workflow:501",
                title="Real-World Corpus Workflow 501",
                section_path="Part B",
                content="Real-World Corpus native findings without exhaustive ground truth.",
                content_hash="b" * 64,
                provenance="part_b_corpus",
                part="B",
                active=True,
            )
        )
        db.commit()
        resp_fb = run_bounded_orchestration(
            db,
            req=ChatRequest(
                message="Generate a corpus report",
                context=ChatDashboardContext(dashboard_id="corpus", route="/corpus", part="B"),
            ),
            resolved=ResolvedChatContext(dashboard_id="corpus", route="/corpus", tolerance="overlap"),
            cfg=_test_cfg(),
            provider=_FallbackAfterToolProvider(),
        )
        assert resp_fb.status == "answered"
        assert resp_fb.report is not None
        assert resp_fb.report.scope == "part_b"
        assert resp_fb.report.generated_by == "deterministic_fallback"
        assert any("ground truth" in lim.lower() for lim in resp_fb.report.limitations)

    class _EmptyHybridReportProvider:
        def __init__(self) -> None:
            self.step = 0

        def generate_tool_turn(self, *args: Any, **kwargs: Any) -> ToolTurnResponse:
            self.step += 1
            if self.step == 1:
                return ToolTurnResponse(
                    text=None,
                    tool_calls=[
                        ToolCallRequest(
                            id="tc-rep-empty-1",
                            name="search_hybrid_evidence",
                            arguments={
                                "query": "zzzzqqqqnonexistenttoken999",
                                "dashboard_id": "guide",
                                "use_semantic": False,
                            },
                        )
                    ],
                    provider="gemini",
                    model="gemini-3.5-flash-lite",
                    model_version="latest",
                    fallback_activated=False,
                )
            return ToolTurnResponse(
                text="No matching evidence was found.",
                tool_calls=[],
                provider="gemini",
                model="gemini-3.5-flash-lite",
                model_version="latest",
                fallback_activated=False,
            )

    with Session(app_engine) as db:
        resp_empty = run_bounded_orchestration(
            db,
            req=ChatRequest(
                message="Generate a report on zzzzqqqqnonexistenttoken999",
                context=ChatDashboardContext(
                    dashboard_id="guide", route="/", part="reference"
                ),
            ),
            resolved=ResolvedChatContext(dashboard_id="guide", route="/", tolerance="overlap"),
            cfg=_test_cfg(),
            provider=_EmptyHybridReportProvider(),
        )
        assert resp_empty.answer_mode == "evidence_unavailable"
        assert resp_empty.evidence_status == "unavailable"
        assert resp_empty.report is None


def test_stage7_audit_remediations_ranking_raw_tool_json_and_fallback_sections() -> None:
    resolved = ResolvedChatContext(
        dashboard_id="benchmark", route="/benchmark", experiment_id=3, tolerance="overlap"
    )
    bad_rank = validate_orchestrated_claims(
        "zizmor is ranked #1 overall best scanner across all classes.",
        evidence_payloads=[{"scope": "part_a", "accepted_case_count": 300, "scanners": []}],
        used_part_a=True,
        used_part_b=False,
        resolved=resolved,
    )
    assert not bad_rank.passed
    assert "universal_ranking_claim" in bad_rank.failure_reasons

    q_ok, q_reasons = evaluate_response_quality(
        '{"name": "search_cases_or_findings", "arguments": {"page": 1}}',
        question="zzzzqqqqnonexistenttoken999",
        question_kind="dashboard_overview",
        evidence_payloads=[],
        resolved=resolved,
    )
    assert not q_ok
    assert "raw_json_output" in q_reasons

    fb_rep = build_structured_report(
        question="Generate a multi-scanner report for Experiment 3",
        answer_text="Controlled Benchmark summary: 8 scanner(s), 300 accepted case(s).",
        resolved=resolved,
        evidence_payloads=[{"scope": "part_a", "accepted_case_count": 300, "scanners": []}],
        allowed_refs=["app:benchmark", "experiment:3"],
        limitations=["Capability-gated recall."],
        any_partial=True,
        deterministic_fallback_used=True,
    )
    kinds = [s.kind for s in fb_rep.sections]
    assert "executive_summary" in kinds
    assert "scope_and_methodology" in kinds
    assert "limitations" in kinds
