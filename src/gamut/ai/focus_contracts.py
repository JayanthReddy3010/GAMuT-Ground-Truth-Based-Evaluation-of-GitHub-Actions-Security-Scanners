"""Typed Pydantic contracts for Stage 3 structured conversation focus."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_FOCUS_ENTITIES = 8
MAX_FOCUS_EVIDENCE_REFS = 8
MAX_SERIALIZED_FOCUS_BYTES = 16384

ScientificScopeLiteral = Literal[
    "controlled_benchmark",
    "scanner_comparison",
    "real_world_corpus",
    "reference",
]

FocusSourceLiteral = Literal[
    "explicit_user",
    "dashboard_context",
    "inherited",
    "evidence_api",
]

FocusResolutionSourceLiteral = Literal[
    "explicit_user",
    "dashboard_context",
    "inherited_focus",
    "topic_reset",
    "new_session",
    "clarification_required",
]


class FocusEntityReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_type: Literal[
        "scanner",
        "workflow",
        "case",
        "finding",
        "weakness_class",
        "experiment",
        "dashboard",
    ]
    entity_id: int | str
    canonical_ref: str = Field(..., min_length=1, max_length=128)
    label: str = Field(..., min_length=1, max_length=160)
    source: FocusSourceLiteral = "explicit_user"


class FocusScope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dashboard_id: str = Field(..., min_length=1, max_length=64)
    route: str = Field(..., min_length=1, max_length=128)
    scientific_scope: ScientificScopeLiteral
    experiment_id: int | None = Field(default=None, ge=1)
    tolerance: str = Field(default="overlap", min_length=1, max_length=32)
    provenance: str | None = Field(default=None, max_length=64)


class FocusComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scanner_ids: list[int] = Field(default_factory=list, max_length=8)
    scanner_names: list[str] = Field(default_factory=list, max_length=8)
    weakness_class: str | None = Field(default=None, max_length=64)
    experiment_id: int | None = Field(default=None, ge=1)
    tolerance: str | None = Field(default=None, max_length=32)


class FocusEvidenceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool_name: str = Field(..., min_length=1, max_length=64)
    experiment_id: int | None = Field(default=None, ge=1)
    tolerance: str | None = Field(default=None, max_length=32)
    scope: str | None = Field(default=None, max_length=32)
    entity_refs: list[str] = Field(default_factory=list, max_length=25)
    case_ids: list[int] = Field(default_factory=list, max_length=20)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=20)
    total: int | None = Field(default=None, ge=0)
    partial: bool = False
    metric_names: list[str] = Field(default_factory=list, max_length=16)


class ConversationFocus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: str = Field(..., min_length=1, max_length=64)
    owner_key: str = Field(default="direct", min_length=1, max_length=64)
    revision: int = Field(default=0, ge=0)
    turn_count: int = Field(default=0, ge=0)
    scope: FocusScope
    scanners: list[FocusEntityReference] = Field(
        default_factory=list, max_length=MAX_FOCUS_ENTITIES
    )
    previous_scanners: list[FocusEntityReference] = Field(
        default_factory=list, max_length=MAX_FOCUS_ENTITIES
    )
    workflows: list[FocusEntityReference] = Field(
        default_factory=list, max_length=MAX_FOCUS_ENTITIES
    )
    cases: list[FocusEntityReference] = Field(
        default_factory=list, max_length=MAX_FOCUS_ENTITIES
    )
    findings: list[FocusEntityReference] = Field(
        default_factory=list, max_length=MAX_FOCUS_ENTITIES
    )
    weakness_classes: list[str] = Field(default_factory=list, max_length=8)
    comparison: FocusComparison | None = None
    evidence_refs: list[FocusEvidenceReference] = Field(
        default_factory=list, max_length=MAX_FOCUS_EVIDENCE_REFS
    )
    last_topic: str | None = Field(default=None, max_length=160)
    updated_at: float = 0.0


class FocusResolutionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    focus: ConversationFocus
    base_revision: int = Field(default=0, ge=0)
    resolution_source: FocusResolutionSourceLiteral
    clarification_needed: bool = False
    clarification_message: str | None = None
    evidence_refetch_required: bool = False
    stale_reasons: list[str] = Field(default_factory=list)
    focus_reset: bool = False
    dashboard_switched: bool = False
    resolved_pronouns: dict[str, str] = Field(default_factory=dict)
    pagination_next_page: int | None = Field(default=None, ge=1)
