"""Pydantic v2 request and response schemas for Phase 2 API endpoints (§23.1, §23.2)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class HealthResponse(BaseModel):
    status: str = "ok"
    database: str = "ok"
    service: str = "gamut-api"
    pid: int | None = None
    repo_root: str | None = None
    source_fingerprint: str | None = None
    worker: dict[str, Any] | None = None


class TargetsRequest(BaseModel):
    workflow_id: int = Field(..., ge=1)
    operator_id: str | None = None


class TargetItem(BaseModel):
    operator_id: str
    weakness_class: str
    target_path: str
    region: str
    summary: str
    line_start: int
    line_end: int
    metadata: dict[str, Any] = Field(default_factory=dict)


class TargetsResponse(BaseModel):
    targets: list[TargetItem]


class PreviewRequest(BaseModel):
    workflow_id: int = Field(..., ge=1)
    operator_id: str = Field(..., min_length=2, max_length=16)
    target: str = Field(..., min_length=1)


class ValidationCheckItem(BaseModel):
    name: str
    passed: bool
    reason: str
    details: list[str] = Field(default_factory=list)


class ValidationReportSchema(BaseModel):
    valid: bool
    review_status: str
    checks: list[ValidationCheckItem]
    reasons: list[str]


class PreviewResponse(BaseModel):
    workflow_id: int
    operator_id: str
    weakness_class: str
    target_path: str
    region: str
    expected_file: str
    line_start: int
    line_end: int
    original_value: str
    mutated_value: str
    explanation: str
    hardened_yaml: str
    mutant_yaml: str
    twin_yaml: str
    original_hash: str
    hardened_hash: str
    mutant_hash: str
    twin_hash: str
    diff_original_to_hardened: str
    diff_hardened_to_mutant: str
    diff_mutant_to_twin: str
    validation: ValidationReportSchema


class ValidateEditRequest(BaseModel):
    content: str = Field(..., min_length=1)
    expected_class: str = Field(..., min_length=1, max_length=64)
    expected_region: str = Field(..., min_length=1)


class ValidateEditResponse(BaseModel):
    valid: bool
    custom_unvalidated_ground_truth: bool = True
    ground_truth_status: str = "custom_unvalidated_ground_truth"
    expected_class: str
    expected_region: str
    predicate_matched: bool
    predicate_reason: str
    checks: list[ValidationCheckItem]
    reasons: list[str]


class StructuredWorkflowFilter(BaseModel):
    """Closed, whitelisted §23.3 workflow filter schema (unknown keys rejected)."""

    model_config = ConfigDict(extra="forbid")

    part: Literal["A", "B", "upload", "synthetic"] | None = None
    triggers_any: list[str] = Field(default_factory=list)
    classes_eligible_any: list[
        Literal[
            "injection",
            "excessive_permissions",
            "unpinned_dependencies",
            "privileged_triggers",
            "secrets_exposure",
        ]
    ] = Field(default_factory=list)
    archetypes_any: list[str] = Field(default_factory=list)
    min_jobs: int | None = Field(default=None, ge=0, le=100)
    max_jobs: int | None = Field(default=None, ge=0, le=100)
    source_orgs_any: list[str] = Field(default_factory=list)
    licence_in: list[str] = Field(default_factory=list)
    has_reusable_workflow: bool | None = None
    has_matrix: bool | None = None
    text: str | None = Field(default=None, max_length=200)
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)
