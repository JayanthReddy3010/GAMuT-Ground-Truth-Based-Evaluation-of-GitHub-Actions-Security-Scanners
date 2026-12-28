"""Typed Pydantic contracts and structured error model for Phase 1 AI evidence foundation."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ExplanationType = Literal[
    "workflow",
    "mutation",
    "finding",
    "detection_miss",
    "metrics",
    "comparison",
]

ProvenanceClassification = Literal[
    "public_corpus",
    "controlled_benchmark",
    "synthetic_benchmark",
    "uploaded",
    "unknown",
]

GroundTruthStatus = Literal[
    "available",
    "not_applicable",
    "custom_unvalidated",
    "needs_review",
    "missing",
]


class EvidenceError(RuntimeError):
    """Structured fail-closed error raised by the Phase 1 evidence layer."""

    def __init__(
        self,
        code: str,
        status_code: int,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.message = message
        self.details = details or {}


class WorkflowEvidenceContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workflow_id: int = Field(..., ge=1)


class MutationEvidenceContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: int = Field(..., ge=1)


class FindingEvidenceContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    finding_id: int = Field(..., ge=1)


class DetectionMissEvidenceContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: int = Field(..., ge=1)
    scanner_id: int = Field(..., ge=1)
    tolerance: str = Field(default="overlap", min_length=1, max_length=32)


class MetricsEvidenceContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["part_a", "part_b"] = "part_a"
    experiment_id: int | None = Field(default=None, ge=1)
    tolerance: str = Field(default="overlap", min_length=1, max_length=32)


class ComparisonEvidenceContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["part_a", "part_b"] = "part_a"
    experiment_id: int | None = Field(default=None, ge=1)
    scanner_ids: list[int] = Field(..., min_length=2, max_length=8)
    tolerance: str = Field(default="overlap", min_length=1, max_length=32)


class ProvenanceInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    classification: ProvenanceClassification
    allowed_for_ai: bool
    workflow_part: str | None = None
    experiment_source: str | None = None
    reason: str


class EvidenceEntityRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ref: str
    entity_type: Literal[
        "workflow",
        "variant",
        "case",
        "execution",
        "finding",
        "scanner",
        "experiment",
        "match",
        "capability",
    ]
    entity_id: int | str
    label: str


class MetricEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric_id: str
    name: str
    value: float | int | None = None
    numerator: int | None = None
    denominator: int | None = None
    source: str = "deterministic_service"
    scope_ref: str
    entity_ref: str | None = None
    weakness_class: str | None = None


class ScopeMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope_ref: str
    part: Literal["A", "B", "synthetic"]
    experiment_id: int | None = None
    tolerance: str | None = None
    ground_truth_status: GroundTruthStatus
    metric_definitions: list[str] = Field(default_factory=list)


class EvidenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: str
    kind: str
    entity_ref: str
    untrusted: bool = False
    data: dict[str, Any] = Field(default_factory=dict)


class EvidenceBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_status: Literal["verified"] = "verified"
    explanation_type: ExplanationType
    context: dict[str, Any]
    provenance: ProvenanceInfo
    scope: ScopeMetadata
    entities: list[EvidenceEntityRef] = Field(default_factory=list)
    metrics: list[MetricEvidence] = Field(default_factory=list)
    evidence_items: list[EvidenceItem] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    truncated: bool = False


# --- Phase 2: Explanation Engine Schemas ---


class ExplainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    explanation_type: ExplanationType
    context: dict[str, Any]


class MetricClaimRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric_id: str = Field(..., min_length=1, max_length=128)
    metric_name: str = Field(..., min_length=1, max_length=64)
    scanner_id: int | None = Field(default=None, ge=1)
    experiment_id: int | None = Field(default=None, ge=1)
    tolerance: str | None = Field(default=None, min_length=1, max_length=32)
    weakness_class: str | None = Field(default=None, min_length=1, max_length=64)
    claimed_value: float | int | None = None


class ExplanationClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_id: str = Field(..., min_length=1, max_length=64)
    claim_type: Literal[
        "evidence_observation",
        "metric_statement",
        "interpretation",
        "limitation",
    ]
    statement: str = Field(..., min_length=1, max_length=1000)
    cited_refs: list[str] = Field(..., min_length=1, max_length=20)
    entity_refs: list[str] = Field(default_factory=list, max_length=20)
    metric_ref: MetricClaimRef | None = None


class ProviderExplanationOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str = Field(..., min_length=1, max_length=2000)
    claims: list[ExplanationClaim] = Field(..., min_length=1, max_length=25)
    limitations_acknowledged: list[str] = Field(default_factory=list, max_length=20)
    uncertainty: str | None = Field(default=None, max_length=500)


class RenderedMetricClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric_id: str
    metric_name: str
    scanner_id: int | None = None
    experiment_id: int | None = None
    tolerance: str | None = None
    weakness_class: str | None = None
    authoritative_value: float | int | None = None
    numerator: int | None = None
    denominator: int | None = None
    source: str = "deterministic_service"


ValidationCategoryName = Literal[
    "schema",
    "citation",
    "numerical",
    "entity",
    "scope",
    "metric_association",
]


class ValidationCategoryResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: ValidationCategoryName
    passed: bool
    errors: list[str] = Field(default_factory=list)


class ValidationReport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    passed: bool
    categories: list[ValidationCategoryResult]
    note: str = (
        "Citation and structural validation verify grounding against supplied evidence; "
        "they do not prove natural-language entailment."
    )


class ExplainResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_status: Literal["verified"] = "verified"
    ai_status: Literal[
        "validated",
        "unavailable",
        "rate_limited",
        "provider_error",
        "validation_failed",
    ]
    validation_status: Literal["passed", "failed", "skipped"]
    explanation_type: ExplanationType
    evidence: EvidenceBundle
    explanation: ProviderExplanationOutput | None = None
    rendered_metrics: list[RenderedMetricClaim] = Field(default_factory=list)
    validation: ValidationReport | None = None
    limitations: list[str] = Field(default_factory=list)
    call_id: int | None = None
    error: dict[str, Any] | None = None
