"""Typed Pydantic contracts for Stage C conversational intelligence (POST /api/v1/ai/chat)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from gamut.ai.report_contracts import AnalyticalReport
from gamut.ai.schemas import RenderedMetricClaim

MAX_CHAT_QUESTION_CHARS = 2000
MAX_CHAT_REQUEST_BYTES = 65536
MAX_CHAT_HISTORY_TURNS = 6
MAX_STRUCTURED_ROWS = 20
MAX_CHAT_CITATIONS = 25
MAX_FOLLOW_UP_SUGGESTIONS = 3
MAX_SUGGESTION_LABEL_CHARS = 80
MAX_SUGGESTION_QUESTION_CHARS = 240
MAX_SUGGESTION_REFS = 4

DashboardId = Literal[
    "guide",
    "benchmark",
    "scanners",
    "dataset_quality",
    "corpus",
    "lab_operator",
    "lab_custom",
    "lab_upload",
    "ai",
    "about",
]

ChatIntent = Literal[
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
]

STAGE_C_RESERVED_INTENTS: frozenset[str] = frozenset()

ChatAnswerMode = Literal[
    "grounded_evidence",
    "deterministic_app_help",
    "general_security_knowledge",
    "clarification",
    "evidence_unavailable",
    "capability_unavailable",
    "provider_unavailable",
    "rate_limited",
    "unsupported",
]

ChatStatus = Literal[
    "answered",
    "clarification",
    "unsupported",
    "evidence_unavailable",
    "capability_unavailable",
    "provider_unavailable",
    "rate_limited",
    "error",
]


class ChatFilterContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    search: str | None = Field(default=None, max_length=200)
    weakness_class: str | None = Field(default=None, max_length=64)
    archetype: str | None = Field(default=None, max_length=64)
    source: str | None = Field(default=None, max_length=64)
    org: str | None = Field(default=None, max_length=128)
    trigger: str | None = Field(default=None, max_length=64)
    licence: str | None = Field(default=None, max_length=64)
    dedup: str | None = Field(default=None, max_length=64)
    selected_classes: list[str] | None = Field(default=None, max_length=10)
    scanner_a: str | None = Field(default=None, max_length=64)
    scanner_b: str | None = Field(default=None, max_length=64)
    dis_class: str | None = Field(default=None, max_length=64)


class ChatModalContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["finding"]
    finding_id: int = Field(..., ge=1)


class ChatDashboardContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dashboard_id: DashboardId
    route: str = Field(..., min_length=1, max_length=128)
    part: Literal["A", "B", "lab", "reference"] | None = None
    active_tab: str | None = Field(default=None, max_length=64)
    experiment_id: int | None = Field(default=None, ge=1)
    workflow_id: int | None = Field(default=None, ge=1)
    case_id: int | None = Field(default=None, ge=1)
    variant_id: int | None = Field(default=None, ge=1)
    finding_id: int | None = Field(default=None, ge=1)
    scanner_id: int | None = Field(default=None, ge=1)
    scanner_ids: list[int] | None = Field(default=None, max_length=8)
    tolerance: Literal["exact", "lines_2", "overlap"] | None = None
    active_filters: ChatFilterContext | None = None
    modal: ChatModalContext | None = None

    @field_validator("scanner_ids")
    @classmethod
    def _validate_scanner_ids(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        if any(sid < 1 for sid in value):
            raise ValueError("All scanner_ids must be >= 1.")
        return value


class ChatHistoryTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=MAX_CHAT_QUESTION_CHARS)
    context_dashboard_id: DashboardId | None = None
    entity_refs: list[str] = Field(default_factory=list, max_length=10)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(..., min_length=1, max_length=MAX_CHAT_QUESTION_CHARS, pattern=r"\S")
    context: ChatDashboardContext
    history: list[ChatHistoryTurn] = Field(default_factory=list, max_length=MAX_CHAT_HISTORY_TURNS)
    conversation_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    client_request_id: str | None = Field(default=None, max_length=64)
    upload_session_token: str | None = Field(default=None, max_length=64)
    upload_ids: list[str] | None = Field(default=None, max_length=16)
    external_consent: bool = False


class ChatCitation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    kind: Literal[
        "benchmark_record",
        "corpus_record",
        "metric",
        "app_feature",
        "scanner",
        "documentation",
        "user_upload",
        "user_image",
    ]
    label: str
    source_ref: str
    route: str | None = None


class FollowUpSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    suggestion_id: str = Field(
        ..., min_length=1, max_length=64, pattern=r"^[a-z0-9_-]+$"
    )
    label: str = Field(
        ..., min_length=1, max_length=MAX_SUGGESTION_LABEL_CHARS, pattern=r"\S"
    )
    question: str = Field(
        ..., min_length=1, max_length=MAX_SUGGESTION_QUESTION_CHARS, pattern=r"\S"
    )
    dashboard: DashboardId | None = None
    intent: ChatIntent
    grounding_level: Literal["evidence", "capability", "app_help"] = "capability"
    entity_refs: list[str] = Field(default_factory=list, max_length=MAX_SUGGESTION_REFS)
    evidence_refs: list[str] = Field(default_factory=list, max_length=MAX_SUGGESTION_REFS)


class ChatResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: ChatStatus
    answer: str
    intent: ChatIntent
    answer_mode: ChatAnswerMode
    evidence_status: Literal["verified", "not_applicable", "unavailable"]
    citations: list[ChatCitation] = Field(default_factory=list, max_length=MAX_CHAT_CITATIONS)
    follow_up_suggestions: list[FollowUpSuggestion] = Field(
        default_factory=list, max_length=MAX_FOLLOW_UP_SUGGESTIONS
    )
    rendered_metrics: list[RenderedMetricClaim] = Field(default_factory=list)
    resolved_context: dict[str, Any] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    retrieval_mode: (
        Literal["hybrid", "lexical", "semantic", "exact_only", "unavailable"] | None
    ) = None
    report: AnalyticalReport | None = None
    call_id: int | None = None
    error: dict[str, Any] | None = None
