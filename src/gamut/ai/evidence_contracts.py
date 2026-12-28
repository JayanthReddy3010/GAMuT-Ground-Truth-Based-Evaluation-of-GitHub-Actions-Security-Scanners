"""Typed Pydantic contracts for Stage 1 Unified Evidence API and deterministic analytics."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from gamut.ai.schemas import ProvenanceInfo
from gamut.match.models import ALLOWED_TOLERANCES
from gamut.mutate.registry import WEAKNESS_CLASSES

MAX_PAGE_SIZE = 20
MAX_SCANNER_FILTER = 8

EvidenceScopeLiteral = Literal["part_a", "part_b"]
EntityKindLiteral = Literal["workflow", "case", "finding"]


def _validate_tolerance(val: str) -> str:
    if val not in ALLOWED_TOLERANCES:
        raise ValueError(f"Unsupported tolerance: {val!r}. Allowed: {ALLOWED_TOLERANCES}")
    return val


def _validate_weakness_class(val: str | None) -> str | None:
    if val is None:
        return None
    if val not in WEAKNESS_CLASSES:
        raise ValueError(f"Unsupported weakness_class: {val!r}")
    return val


class PaginationMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: int = Field(..., ge=1)
    page_size: int = Field(..., ge=1, le=MAX_PAGE_SIZE)
    total: int = Field(..., ge=0)
    total_pages: int = Field(..., ge=0)
    has_next: bool
    omitted_count: int = Field(default=0, ge=0)


class ResolvedExperimentMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    experiment_id: int = Field(..., ge=1)
    experiment_ref: str
    source: str
    part: Literal["A", "B"]
    manifest_hash: str | None = None
    created_at: str | None = None


class ExecutionReliabilitySummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    total_executions: int = Field(..., ge=0)
    completed: int = Field(default=0, ge=0)
    completed_with_findings: int = Field(default=0, ge=0)
    completed_zero_findings: int = Field(default=0, ge=0)
    failed: int = Field(default=0, ge=0)
    timed_out: int = Field(default=0, ge=0)
    unsupported: int = Field(default=0, ge=0)
    skipped: int = Field(default=0, ge=0)
    incomplete: int = Field(default=0, ge=0)
    success_rate: float | None = None


class ScannerOverviewRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scanner_id: int = Field(..., ge=1)
    scanner_ref: str
    scanner_name: str
    version: str
    evaluable_classes: int = Field(..., ge=0)
    supported_classes: list[str] = Field(default_factory=list)
    unsupported_classes: list[str] = Field(default_factory=list)
    total_tp: int = Field(default=0, ge=0)
    total_evaluable_denominator: int = Field(default=0, ge=0)
    micro_evaluable_recall: float | None = None
    twin_control_passed: int = Field(default=0, ge=0)
    twin_control_total: int = Field(default=0, ge=0)
    executed: bool = True


class BenchmarkOverviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    experiment_id: int | None = Field(default=None, ge=1)
    tolerance: str = Field(default="overlap", min_length=1, max_length=32)

    @field_validator("tolerance")
    @classmethod
    def _check_tolerance(cls, v: str) -> str:
        return _validate_tolerance(v)


class BenchmarkOverviewResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["part_a"] = "part_a"
    tolerance: str
    experiment: ResolvedExperimentMeta
    provenance: ProvenanceInfo
    workflow_count: int = Field(..., ge=0)
    variant_count: int = Field(..., ge=0)
    accepted_case_count: int = Field(..., ge=0)
    scanner_count: int = Field(..., ge=0)
    unexecuted_scanners: list[str] = Field(default_factory=list)
    execution_reliability: ExecutionReliabilitySummary
    scanners: list[ScannerOverviewRow] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    partial: bool = False
    omitted_sections: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class RecallCellSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scanner_id: int = Field(..., ge=1)
    scanner_ref: str
    scanner_name: str
    weakness_class: str
    capability_level: str
    evaluable: bool
    tp: int = Field(..., ge=0)
    denominator: int = Field(..., ge=0)
    recall: float | None = None
    wilson_95: dict[str, Any] | None = None
    bootstrap_95: dict[str, Any] | None = None


class TwinControlSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scanner_id: int = Field(..., ge=1)
    scanner_ref: str
    scanner_name: str
    weakness_class: str
    passed: int = Field(..., ge=0)
    total: int = Field(..., ge=0)
    pass_rate: float | None = None


class ScannerClassMatrixRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    experiment_id: int | None = Field(default=None, ge=1)
    tolerance: str = Field(default="overlap", min_length=1, max_length=32)
    scanner_ids: list[int] | None = Field(default=None, max_length=MAX_SCANNER_FILTER)
    weakness_classes: list[str] | None = Field(default=None, max_length=10)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=MAX_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)

    @field_validator("tolerance")
    @classmethod
    def _check_tolerance(cls, v: str) -> str:
        return _validate_tolerance(v)

    @field_validator("scanner_ids")
    @classmethod
    def _check_scanner_ids(cls, v: list[int] | None) -> list[int] | None:
        if v is None:
            return None
        for sid in v:
            if sid < 1:
                raise ValueError("All scanner_ids must be >= 1.")
        return sorted(set(v))

    @field_validator("weakness_classes")
    @classmethod
    def _check_weakness_classes(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        cleaned: list[str] = []
        for wc in v:
            checked = _validate_weakness_class(wc)
            if checked and checked not in cleaned:
                cleaned.append(checked)
        return cleaned


class ScannerClassMatrixResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["part_a"] = "part_a"
    tolerance: str
    experiment: ResolvedExperimentMeta
    provenance: ProvenanceInfo
    unexecuted_scanners: list[str] = Field(default_factory=list)
    cells: list[RecallCellSummary] = Field(default_factory=list)
    twin_controls: list[TwinControlSummary] = Field(default_factory=list)
    execution_reliability: ExecutionReliabilitySummary
    pagination: PaginationMeta
    evidence_refs: list[str] = Field(default_factory=list)
    partial: bool = False
    omitted_sections: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ScannerDisagreementsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: EvidenceScopeLiteral = "part_a"
    scanner_a: str | int
    scanner_b: str | int
    experiment_id: int | None = Field(default=None, ge=1)
    tolerance: str = Field(default="overlap", min_length=1, max_length=32)
    weakness_class: str | None = Field(default=None, max_length=64)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=MAX_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)

    @field_validator("tolerance")
    @classmethod
    def _check_tolerance(cls, v: str) -> str:
        return _validate_tolerance(v)

    @field_validator("weakness_class")
    @classmethod
    def _check_weakness_class(cls, v: str | None) -> str | None:
        return _validate_weakness_class(v)


class DisagreementItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: int = Field(..., ge=1)
    case_ref: str
    workflow_id: int = Field(..., ge=1)
    workflow_ref: str
    weakness_class: str
    operator_id: str
    scanner_a_outcome: str
    scanner_a_finding_ref: str | None = None
    scanner_b_outcome: str
    scanner_b_finding_ref: str | None = None


class PairwiseJaccardSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scanner_a: str
    scanner_b: str
    intersection: int = Field(..., ge=0)
    union: int = Field(..., ge=0)
    jaccard: float | None = None


class ScannerDisagreementsResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: EvidenceScopeLiteral
    tolerance: str | None = None
    experiment: ResolvedExperimentMeta
    provenance: ProvenanceInfo
    scanner_a: str
    scanner_a_ref: str
    scanner_b: str
    scanner_b_ref: str
    items: list[DisagreementItem] = Field(default_factory=list)
    corpus_jaccard: PairwiseJaccardSummary | None = None
    pagination: PaginationMeta
    evidence_refs: list[str] = Field(default_factory=list)
    partial: bool = False
    limitations: list[str] = Field(default_factory=list)


class CorpusOverviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    experiment_id: int | None = Field(default=None, ge=1)
    dataset_id: str | None = Field(default=None, min_length=1, max_length=128)


class CorpusScannerSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scanner_id: int = Field(..., ge=1)
    scanner_ref: str
    scanner_name: str
    version: str
    attempted: int = Field(..., ge=0)
    completed: int = Field(..., ge=0)
    success_rate: float | None = None
    finding_count: int = Field(..., ge=0)
    finding_density_per_100_workflows: float | None = None
    status_counts: dict[str, int] = Field(default_factory=dict)
    coverage_by_class: dict[str, Any] = Field(default_factory=dict)


class CorpusOverviewResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["part_b"] = "part_b"
    experiment: ResolvedExperimentMeta
    provenance: ProvenanceInfo
    total_workflows: int = Field(..., ge=0)
    eligible_workflows: int = Field(..., ge=0)
    excluded_workflows: int = Field(..., ge=0)
    repository_count: int = Field(..., ge=0)
    organisation_count: int = Field(..., ge=0)
    total_native_findings: int = Field(..., ge=0)
    scanner_count: int = Field(..., ge=0)
    scanners: list[CorpusScannerSummary] = Field(default_factory=list)
    pairwise_workflow_jaccard: list[PairwiseJaccardSummary] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    partial: bool = False
    omitted_sections: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class SearchCasesOrFindingsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: EvidenceScopeLiteral = "part_a"
    entity_kind: EntityKindLiteral = "case"
    experiment_id: int | None = Field(default=None, ge=1)
    workflow_id: int | None = Field(default=None, ge=1)
    case_id: int | None = Field(default=None, ge=1)
    finding_id: int | None = Field(default=None, ge=1)
    scanner_id: int | None = Field(default=None, ge=1)
    weakness_class: str | None = Field(default=None, max_length=64)
    query: str | None = Field(default=None, max_length=128)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=MAX_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)

    @field_validator("weakness_class")
    @classmethod
    def _check_weakness_class(cls, v: str | None) -> str | None:
        return _validate_weakness_class(v)


class SearchResultItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity_kind: EntityKindLiteral
    entity_id: int = Field(..., ge=1)
    entity_ref: str
    workflow_id: int | None = None
    workflow_ref: str | None = None
    case_id: int | None = None
    case_ref: str | None = None
    scanner_id: int | None = None
    scanner_ref: str | None = None
    weakness_class: str | None = None
    label: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class SearchCasesOrFindingsResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: EvidenceScopeLiteral
    entity_kind: EntityKindLiteral
    experiment: ResolvedExperimentMeta
    provenance: ProvenanceInfo
    items: list[SearchResultItem] = Field(default_factory=list)
    pagination: PaginationMeta
    evidence_refs: list[str] = Field(default_factory=list)
    partial: bool = False
    limitations: list[str] = Field(default_factory=list)


RetrievalSourceTypeLiteral = Literal[
    "documentation",
    "feature_registry",
    "scanner_capability",
    "workflow_summary",
    "case_summary",
    "finding_summary",
]
HybridRetrievalModeLiteral = Literal["hybrid", "lexical", "semantic", "exact_only", "unavailable"]


class HybridRetrievalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(..., min_length=2, max_length=500, pattern=r"\S")
    dashboard_id: str | None = Field(default=None, max_length=32)
    part: Literal["A", "B", "lab", "reference"] | None = None
    experiment_id: int | None = Field(default=None, ge=1)
    workflow_id: int | None = Field(default=None, ge=1)
    case_id: int | None = Field(default=None, ge=1)
    finding_id: int | None = Field(default=None, ge=1)
    scanner_id: int | None = Field(default=None, ge=1)
    source_types: list[RetrievalSourceTypeLiteral] | None = Field(default=None, max_length=6)
    top_k: int = Field(default=8, ge=1, le=12)
    use_semantic: bool = True


class RetrievedEvidenceChunk(BaseModel):
    model_config = ConfigDict(extra="forbid")
    chunk_id: str
    source_type: str
    source_id: str
    title: str
    section_path: str
    provenance: str
    citation_ref: str
    snippet: str
    retrieval_channels: list[str] = Field(default_factory=list)
    fts_rank: int | None = None
    semantic_rank: int | None = None
    rrf_score: float = 0.0
    workflow_id: int | None = None
    case_id: int | None = None
    finding_id: int | None = None
    scanner_id: int | None = None


class HybridRetrievalResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Literal["part_a", "part_b", "reference"] = "reference"
    retrieval_mode: HybridRetrievalModeLiteral
    exact_count: int = Field(..., ge=0)
    fts_count: int = Field(..., ge=0)
    semantic_count: int = Field(..., ge=0)
    semantic_available: bool
    semantic_reason: str | None = None
    fts_available: bool = True
    fts_reason: str | None = None
    items: list[RetrievedEvidenceChunk] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    partial: bool = False
    omitted_sections: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
