"""Stage 2 targeted acceptance remediation tests (P2-001, P2-002, P2-003)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session

from gamut.ai.attribution_check import verify_entity_and_scope_attribution
from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.chat_schemas import ChatDashboardContext, ChatRequest
from gamut.ai.orchestrator import run_bounded_orchestration
from gamut.ai.service import (
    AiConfig,
    AiProviderError,
    FallbackAiProvider,
    ToolCallRequest,
    ToolTurnResponse,
)
from gamut.db.models.ops import AiCall
from test_ai_evidence_api_unit import _seed_stage1_db


def _cfg() -> AiConfig:
    return AiConfig(
        provider="gemini",
        model="gemini-3.5-flash-lite",
        model_version="v1",
        base_url="http://127.0.0.1:11434",
        api_key="test-key",
        temperature=0.0,
        timeout_seconds=10.0,
        rate_limit_per_min=100,
    )


def test_p2_001_entity_and_scope_attribution_matrix() -> None:
    corpus_payload = {
        "scope": "part_b",
        "experiment": {"experiment_id": 21, "source": "benchmark", "part": "B"},
        "total_workflows": 653,
        "eligible_workflows": 650,
        "total_native_findings": 10158,
        "scanner_count": 8,
        "scanners": [
            {"scanner_name": "zizmor", "finding_count": 3879, "attempted": 650, "completed": 650},
            {"scanner_name": "gitleaks", "finding_count": 0, "attempted": 650, "completed": 650},
            {"scanner_name": "semgrep", "finding_count": 1604, "attempted": 650, "completed": 650},
        ],
    }
    bench_payload = {
        "scope": "part_a",
        "tolerance": "overlap",
        "experiment": {"experiment_id": 3, "source": "benchmark", "part": "A"},
        "workflow_count": 57,
        "accepted_case_count": 300,
        "scanner_count": 8,
        "scanners": [
            {
                "scanner_name": "actionlint",
                "evaluable_classes": 1,
                "supported_classes": ["injection"],
                "total_tp": 54,
                "total_evaluable_denominator": 57,
                "micro_evaluable_recall": 0.9474,
            },
            {
                "scanner_name": "scorecard",
                "evaluable_classes": 4,
                "supported_classes": ["excessive_permissions", "injection", "privileged_triggers", "unpinned_dependencies"],
                "total_tp": 220,
                "total_evaluable_denominator": 233,
                "micro_evaluable_recall": 0.9442,
            },
            {
                "scanner_name": "zizmor",
                "evaluable_classes": 4,
                "supported_classes": ["injection", "privileged_triggers", "secrets_exposure", "unpinned_dependencies"],
                "total_tp": 148,
                "total_evaluable_denominator": 224,
                "micro_evaluable_recall": 0.6607,
            },
            {
                "scanner_name": "semgrep",
                "evaluable_classes": 4,
                "supported_classes": ["injection", "privileged_triggers", "secrets_exposure", "unpinned_dependencies"],
                "total_tp": 149,
                "total_evaluable_denominator": 224,
                "micro_evaluable_recall": 0.6652,
            },
        ],
    }

    # Correct corpus attribution (bullets, table, reordered) -> PASS
    ok_corpus = (
        "Real-World Corpus findings across 653 workflows:\n"
        "- **Semgrep**: 1,604 native findings\n"
        "- **Zizmor**: 3,879 native findings\n"
        "- **Gitleaks**: 0 native findings\n"
        "| Scanner | Findings |\n"
        "| zizmor | 3879 |\n"
        "| gitleaks | 0 |"
    )
    assert (
        verify_entity_and_scope_attribution(
            ok_corpus, [corpus_payload], used_part_a=False, used_part_b=True
        )
        == []
    )

    # Misattributed Zizmor -> Gitleaks -> REJECTED
    bad_gitleaks = "- **Gitleaks**: 3,879 native findings across 650 workflows."
    r_bad = verify_entity_and_scope_attribution(
        bad_gitleaks, [corpus_payload], used_part_a=False, used_part_b=True
    )
    assert any("entity_metric_mismatch:gitleaks:3879" in x for x in r_bad)

    # Native findings called confirmed vulnerabilities -> REJECTED
    bad_vuln = "Gitleaks reported 0 confirmed vulnerabilities in the Real-World Corpus."
    assert any(
        "native_findings_claimed_as_confirmed_vulns" in x
        for x in verify_entity_and_scope_attribution(
            bad_vuln, [corpus_payload], used_part_a=False, used_part_b=True
        )
    )

    # Wrong dashboard scope (Controlled Benchmark claim on Part B evidence) -> REJECTED
    bad_scope = "The Controlled Benchmark has 653 workflows."
    assert any(
        "scope_mismatch:part_a_claim_on_part_b_evidence" in x
        for x in verify_entity_and_scope_attribution(
            bad_scope, [corpus_payload], used_part_a=False, used_part_b=True
        )
    )

    # Two scanners sharing same denominator (224) -> PASS; wrong denominator (54/233) -> REJECTED
    ok_shared = "1. Zizmor evaluated 224 cases; Semgrep evaluated 224 cases."
    assert (
        verify_entity_and_scope_attribution(
            ok_shared, [bench_payload], used_part_a=True, used_part_b=False
        )
        == []
    )
    bad_denom = "Actionlint detected 54 of 233 cases (94.42%)."
    r_denom = verify_entity_and_scope_attribution(
        bad_denom, [bench_payload], used_part_a=True, used_part_b=False
    )
    assert any("entity_metric_mismatch:actionlint:233" in x for x in r_denom)

    # Wrong tolerance -> REJECTED
    bad_tol = "Under lines_2 tolerance, Actionlint detected 54 of 57 cases."
    r_tol = verify_entity_and_scope_attribution(
        bad_tol, [bench_payload], used_part_a=True, used_part_b=False
    )
    assert "tolerance_mismatch:lines_2" in r_tol


def test_p2_001_orchestrator_repairs_and_falls_back_on_misattribution(
    clean_tables: None, admin_engine, tmp_path: Path
) -> None:
    _ = clean_tables
    with Session(admin_engine) as db:
        _seed_stage1_db(db, tmp_path)
        ctx = ResolvedChatContext(dashboard_id="corpus", route="/corpus", tolerance="overlap")
        req = ChatRequest(
            message="Summarize Real-World Corpus findings by scanner.",
            context=ChatDashboardContext(dashboard_id="corpus", route="/corpus"),
        )

        # Model swaps zizmor (1) and semgrep (0) twice -> deterministic fallback preserves exact attribution
        class _MisattributingProvider:
            def __init__(self) -> None:
                self.n = 0

            def generate_tool_turn(self, *_a: Any, **_kw: Any) -> ToolTurnResponse:
                self.n += 1
                if self.n == 1:
                    return ToolTurnResponse(
                        text=None,
                        tool_calls=[ToolCallRequest(id="c", name="get_corpus_overview", arguments={})],
                        model="gemini-3.5-flash-lite",
                        model_version="v1",
                        provider="gemini",
                    )
                return ToolTurnResponse(
                    text=(
                        "- **semgrep**: 100.0 native findings per 100 workflows\n"
                        "- **zizmor**: 0 native findings"
                    ),
                    tool_calls=[],
                    model="gemini-3.5-flash-lite",
                    model_version="v1",
                    provider="gemini",
                )

        res = run_bounded_orchestration(
            db, req=req, resolved=ctx, cfg=_cfg(), provider=_MisattributingProvider()
        )
        assert res.status == "answered"
        assert "zizmor: 1 findings" in res.answer
        assert "semgrep: 0 findings" in res.answer
        row = db.get(AiCall, res.call_id)
        assert row is not None
        reasons = row.number_check_result["validation_result"]["validation_reasons"]
        assert any("entity_metric_mismatch" in r for r in reasons)


def test_p2_002_total_turn_deadline_enforced_across_providers_and_fallback(
    clean_tables: None, admin_engine, tmp_path: Path
) -> None:
    _ = clean_tables
    with Session(admin_engine) as db:
        _seed_stage1_db(db, tmp_path)
        ctx = ResolvedChatContext(dashboard_id="guide", route="/", tolerance="overlap")
        req = ChatRequest(
            message="Summarize benchmark.",
            context=ChatDashboardContext(dashboard_id="guide", route="/"),
        )

        # 1. Multiple slow sequential provider calls hit single absolute 0.12s deadline
        class _SlowProvider:
            def __init__(self) -> None:
                self.calls = 0

            def generate_tool_turn(
                self, *_a: Any, timeout_seconds: float | None = None, **_kw: Any
            ) -> ToolTurnResponse:
                self.calls += 1
                time.sleep(0.07)
                if timeout_seconds is not None and timeout_seconds <= 0:
                    raise AiProviderError("AI provider request timed out")
                return ToolTurnResponse(
                    text=None,
                    tool_calls=[
                        ToolCallRequest(
                            id=f"t{self.calls}",
                            name="get_benchmark_overview",
                            arguments={"tolerance": "overlap"},
                        )
                    ],
                    model="gemini-3.5-flash-lite",
                    model_version="v1",
                    provider="gemini",
                )

        t0 = time.monotonic()
        res_to = run_bounded_orchestration(
            db, req=req, resolved=ctx, cfg=_cfg(), provider=_SlowProvider(), timeout_seconds=0.12
        )
        elapsed = time.monotonic() - t0
        assert elapsed < 0.5
        row_to = db.get(AiCall, res_to.call_id)
        assert row_to is not None
        assert row_to.number_check_result["error"] == "orchestration_timeout"

        # 2. FallbackAiProvider does NOT reset deadline when primary exhausts budget
        class _SlowFailPrimary:
            def generate(self, *_a: Any, **_kw: Any) -> Any:
                raise AiProviderError("down")

            def generate_tool_turn(self, *_a: Any, **_kw: Any) -> ToolTurnResponse:
                time.sleep(0.08)
                raise AiProviderError("primary timed out")

        class _TrackingFallback:
            def __init__(self) -> None:
                self.called = False

            def generate(self, *_a: Any, **_kw: Any) -> Any:
                raise NotImplementedError

            def generate_tool_turn(self, *_a: Any, **_kw: Any) -> ToolTurnResponse:
                self.called = True
                return ToolTurnResponse(
                    text="ok", tool_calls=[], model="qwen2.5:3b", model_version="latest", provider="ollama"
                )

        fb_tracker = _TrackingFallback()
        fb = FallbackAiProvider(_SlowFailPrimary(), fb_tracker)  # type: ignore[arg-type]
        with pytest.raises(AiProviderError, match="timed out"):
            fb.generate_tool_turn([], system_prompt="s", tools=[], timeout_seconds=0.05)
        assert fb_tracker.called is False
