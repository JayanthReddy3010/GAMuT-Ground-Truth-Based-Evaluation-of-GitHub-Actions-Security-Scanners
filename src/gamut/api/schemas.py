"""Pydantic v2 request and response schemas for Phase 2 API endpoints (§23.1, §23.2)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class HealthResponse(BaseModel):
    status: str = "ok"
    database: str = "ok"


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
