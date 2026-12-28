"""Stage F.1 regression tests for F-AUD-001 (word-boundary miss intent routing)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from gamut.ai import chat_engine as chat_engine_mod
from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.chat_schemas import ChatDashboardContext, ChatRequest
from gamut.ai.intent_router import classify_intent_deterministic
from gamut.ai.service import AiConfig, AiGenerationResult, AiProviderError, get_rate_limiter
from gamut.api.app import create_app


def _ctx(
    dashboard_id: str = "guide",
    route: str = "/",
    *,
    case_id: int | None = None,
    finding_id: int | None = None,
) -> ResolvedChatContext:
    return ResolvedChatContext(
        dashboard_id=dashboard_id,
        route=route,
        tolerance="overlap",
        case_id=case_id,
        finding_id=finding_id,
    )


def test_f1_false_positive_boundary_words_not_routed_to_miss() -> None:
    """Class A: words containing 'miss' as substring must not trigger miss_explanation."""
    false_positive_words = [
        "permissions",
        "permission",
        "mission",
        "submission",
        "emission",
        "dismiss",
        "dismissed",
        "dismissal",
        "remission",
        "transmission",
        "commission",
        "omission",
        "admission",
        "permission mismatch",
        "permissions-related workflow",
        "mission-critical workflow",
    ]
    ctx = _ctx("benchmark", "/benchmark")
    for phrase in false_positive_words:
        intent = classify_intent_deterministic(f"Explain {phrase}", ctx)
        assert intent != "miss_explanation", f"False miss_explanation for: {phrase!r}"


def test_f1_previously_failing_production_queries(
    clean_tables: None,
    admin_engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Class B: 7 previously failing queries do not falsely trigger miss clarification."""
    _ = clean_tables
    get_rate_limiter().reset()

    local_cfg = AiConfig(
        provider="ollama",
        model="llama3.1",
        model_version="v1",
        base_url="http://127.0.0.1:11434",
        api_key="",
        temperature=0.0,
        timeout_seconds=10.0,
        rate_limit_per_min=100,
    )

    class _FallbackProvider:
        def generate(
            self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0
        ) -> AiGenerationResult:
            _ = user_prompt, temperature
            if "Classify this user message" in system_prompt or "intent" in system_prompt.lower():
                return AiGenerationResult(
                    text=json.dumps({"intent": "general_gha_concept", "confidence": 0.9}),
                    model="llama3.1",
                    model_version="v1",
                    provider="ollama",
                )
            return AiGenerationResult(
                text=json.dumps(
                    {
                        "answer": "General GitHub Actions permissions explanation.",
                        "cited_refs": [],
                        "limitations": [],
                    }
                ),
                model="llama3.1",
                model_version="v1",
                provider="ollama",
            )

    monkeypatch.setattr(chat_engine_mod, "get_ai_config", lambda: local_cfg)
    monkeypatch.setattr(chat_engine_mod, "get_ai_provider", lambda cfg=None: _FallbackProvider())

    queries = [
        ("Why does this workflow need permissions?", "guide", "/", "workflow_explanation", "clarification"),
        ("Explain GitHub Actions permissions", "guide", "/", "general_gha_concept", "general_gha_concept"),
        ("Which permissions are required by this action?", "guide", "/", None, "general_gha_concept"),
        ("Explain the permissions in this workflow", "benchmark", "/benchmark", "workflow_explanation", "clarification"),
        ("What permissions does this scanner require?", "scanners", "/scanners", None, "general_gha_concept"),
        ("Is this mission successful?", "guide", "/", None, "general_gha_concept"),
        ("Explain this permission mismatch", "benchmark", "/benchmark", None, "general_gha_concept"),
    ]

    app = create_app()
    app.state.db_engine = admin_engine
    with TestClient(app) as client:
        for q, dash, route, expected_det, expected_final in queries:
            det = classify_intent_deterministic(q, _ctx(dash, route))
            assert det != "miss_explanation"
            if expected_det is not None:
                assert det == expected_det
            r = client.post(
                "/api/v1/ai/chat",
                json={"message": q, "context": {"dashboard_id": dash, "route": route}},
            )
            assert r.status_code == 200
            body = r.json()
            assert body["intent"] != "miss_explanation"
            assert body["intent"] == expected_final
            if expected_det == "workflow_explanation":
                assert "workflow" in body["answer"].lower()


def test_f1_positive_miss_and_case_punctuation_and_priority() -> None:
    """Classes C, D, E, F: genuine miss phrases, punctuation, priority, and context routing."""
    ctx_bench = _ctx("benchmark", "/benchmark")
    positive_queries = [
        "Why did this scanner miss the vulnerability?",
        "Explain the missed finding",
        "What was missed in this case?",
        "Why was this vulnerability not detected?",
        "Which vulnerability was missing from detection?",
        "Why did the scanner not catch this?",
        "Explain the detection miss",
        "What did this scanner miss?",
        "Was the finding missed?",
        "MISSED FINDING",
        "Why was this finding missed?",
        "missing?",
        "miss!",
        "missed-finding",
        "scanner missed: vulnerability",
        "Did it miss this?",
        "scanner failed to detect the issue",
    ]
    for q in positive_queries:
        assert classify_intent_deterministic(q, ctx_bench) == "miss_explanation", q

    # Underscore-joined token does not falsely match \b
    assert classify_intent_deterministic("missed_finding", ctx_bench) != "miss_explanation"

    # Priority collision: genuine miss + permissions -> miss_explanation
    collision_queries = [
        "Explain the permissions and missed vulnerability",
        "Did this permission mismatch cause the scanner to miss it?",
    ]
    for q in collision_queries:
        assert classify_intent_deterministic(q, ctx_bench) == "miss_explanation", q

    # Without genuine miss word, permissions + detection failure does not falsely trigger miss
    assert (
        classify_intent_deterministic("Explain scanner permissions and detection failures", ctx_bench)
        != "miss_explanation"
    )


def test_f1_privacy_and_upload_boundary_preserved(
    clean_tables: None,
    admin_engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Class G: Stage E.1 consent guard & unsupported routing remain enforced after F.1."""
    _ = clean_tables
    get_rate_limiter().reset()
    monkeypatch.setenv("GAMUT_UPLOAD_DIR", str(tmp_path / "f1_priv"))

    ext_cfg = AiConfig(
        provider="gemini",
        model="gemini-2.5-flash",
        model_version="v1",
        base_url="https://generativelanguage.googleapis.com",
        api_key="k",
        temperature=0.0,
        timeout_seconds=10.0,
        rate_limit_per_min=100,
    )
    calls = {"n": 0}

    class _FailExt:
        def generate(self, *a, **kw):
            calls["n"] += 1
            raise AiProviderError("called")

    monkeypatch.setattr(chat_engine_mod, "get_ai_config", lambda: ext_cfg)
    monkeypatch.setattr(chat_engine_mod, "get_ai_provider", lambda cfg=None: _FailExt())

    with Session(admin_engine) as db:
        resp = chat_engine_mod.handle_chat(
            db,
            ChatRequest(
                message="Explain permissions in this session",
                context=ChatDashboardContext(dashboard_id="guide", route="/"),
                upload_session_token="tok-check",
                external_consent=False,
            ),
        )
        assert resp.error is not None
        assert resp.error["code"] == "external_consent_required"
        assert calls["n"] == 0


def test_mig_004_adversarial_boundary_matrix() -> None:
    """MIG-004: Reject substring false positives across all deterministic intents while keeping canonical intents."""
    ctx = _ctx("benchmark", "/benchmark")
    fp_hazards = [
        "permissions",
        "permission",
        "mission",
        "missionary",
        "submission",
        "admission",
        "emission",
        "dismiss",
        "dismissive",
        "recalling",
        "recallable",
        "findingly",
        "findings-like",
        "metric-space",
        "metrication",
        "workflow-ish",
        "workflowlike",
        "scannerish",
        "experimentality",
    ]
    for word in fp_hazards:
        assert classify_intent_deterministic(f"Discuss {word} conceptually.", ctx) is None, word

    valid_cases = [
        ("Why did it miss?", "miss_explanation"),
        ("What was missed here?", "miss_explanation"),
        ("Why is this missing?", "miss_explanation"),
        ("Explain this finding", "finding_explanation"),
        ("Compare scanners", "scanner_comparison"),
        ("Explain workflow", "workflow_explanation"),
        ("Show metrics", "metrics_explanation"),
        ("Explain mutation", "mutation_explanation"),
        ("Explain benchmark results", "metrics_explanation"),
        ("Explain false positives", "metrics_explanation"),
        ("Explain false negatives", "metrics_explanation"),
        ("Explain detection recall", "metrics_explanation"),
    ]
    for query, expected in valid_cases:
        assert classify_intent_deterministic(query, ctx) == expected, query
