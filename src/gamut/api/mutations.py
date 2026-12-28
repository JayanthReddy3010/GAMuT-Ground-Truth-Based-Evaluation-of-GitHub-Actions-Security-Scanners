"""Phase 2 pure live preview, target discovery, and validation endpoints (§23.2)."""

from __future__ import annotations

import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from gamut.api.deps import get_db
from gamut.api.schemas import (
    HealthResponse,
    PreviewRequest,
    PreviewResponse,
    TargetItem,
    TargetsRequest,
    TargetsResponse,
    ValidateEditRequest,
    ValidateEditResponse,
    ValidationCheckItem,
    ValidationReportSchema,
)
from gamut.config import PROJECT_ROOT
from gamut.db.models.workflow import Variant, Workflow
from gamut.mutate.engine import generate_mutation
from gamut.mutate.registry import OPERATORS, WEAKNESS_CLASSES, discover_targets, get_operator
from gamut.validate.predicates import evaluate_semantic_predicate
from gamut.validate.schema import parse_safe_yaml, validate_github_workflow_schema
from gamut.validate.validators import validate_mutation_artifact

router = APIRouter(prefix="/api/v1", tags=["mutations"])


def _load_workflow_yaml(db: Session, workflow_id: int) -> tuple[Workflow, str]:
    """Load stored original YAML content for a Workflow by its opaque ID."""
    wf = db.get(Workflow, workflow_id)
    if wf is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "workflow_not_found",
                "message": f"Workflow {workflow_id} not found",
                "details": {"workflow_id": workflow_id},
            },
        )

    orig_variant = db.scalars(
        select(Variant)
        .where(Variant.workflow_id == workflow_id, Variant.kind == "original")
        .order_by(Variant.id.asc())
        .limit(1)
    ).first()
    if orig_variant is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "workflow_content_not_found",
                "message": f"Original variant for workflow {workflow_id} not found",
                "details": {"workflow_id": workflow_id},
            },
        )

    from gamut.config import resolve_storage_path

    storage = resolve_storage_path(orig_variant.storage_path)
    if not storage.is_file():
        raise HTTPException(
            status_code=404,
            detail={
                "code": "workflow_file_missing",
                "message": f"Stored workflow file missing for workflow {workflow_id}",
                "details": {"workflow_id": workflow_id},
            },
        )
    return wf, storage.read_text(encoding="utf-8")


@router.get("/health", response_model=HealthResponse)
def health(
    request: Request, db: Annotated[Session, Depends(get_db)]
) -> HealthResponse | JSONResponse:
    """API, database, and worker readiness check endpoint (never exposes secrets)."""
    wm = getattr(request.app.state, "worker_manager", None)
    worker_summary = None
    if wm is not None:
        ws = wm.status()
        worker_summary = {
            "enabled": ws.get("enabled"),
            "alive": ws.get("alive"),
            "running": ws.get("running"),
            "processed_jobs": ws.get("processed_jobs"),
            "consecutive_errors": ws.get("consecutive_errors"),
        }
    fp = getattr(request.app.state, "source_fingerprint", None)
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content=HealthResponse(
                status="degraded",
                database="unavailable",
                pid=os.getpid(),
                repo_root=str(PROJECT_ROOT),
                source_fingerprint=fp,
                worker=worker_summary,
            ).model_dump(),
        )
    return HealthResponse(
        status="ok",
        database="ok",
        pid=os.getpid(),
        repo_root=str(PROJECT_ROOT),
        source_fingerprint=fp,
        worker=worker_summary,
    )


@router.post("/mutations/targets", response_model=TargetsResponse)
def list_mutation_targets(
    payload: TargetsRequest, db: Annotated[Session, Depends(get_db)]
) -> TargetsResponse:
    """Discover eligible mutation targets for a stored workflow_id without persisting."""
    if payload.operator_id is not None:
        if payload.operator_id not in OPERATORS:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "unknown_operator",
                    "message": f"Unknown operator_id: {payload.operator_id}",
                    "details": {},
                },
            )
        op_ids = [payload.operator_id]
    else:
        op_ids = list(OPERATORS.keys())

    _, workflow_yaml = _load_workflow_yaml(db, payload.workflow_id)
    _, parse_res = parse_safe_yaml(workflow_yaml)
    if not parse_res.passed:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_workflow_yaml",
                "message": parse_res.reason,
                "details": {"errors": list(parse_res.errors)},
            },
        )

    items: list[TargetItem] = []
    for op_id in op_ids:
        spec = get_operator(op_id)
        for cand in discover_targets(workflow_yaml, op_id):
            items.append(
                TargetItem(
                    operator_id=op_id,
                    weakness_class=spec.weakness_class,
                    target_path=cand.target_path,
                    region=cand.region,
                    summary=cand.summary,
                    line_start=cand.line_start,
                    line_end=cand.line_end,
                    metadata=cand.metadata,
                )
            )
    return TargetsResponse(targets=items)


@router.post("/mutations/preview", response_model=PreviewResponse)
def preview_mutation(
    payload: PreviewRequest, db: Annotated[Session, Depends(get_db)]
) -> PreviewResponse:
    """Pure live preview of hardening, mutant, twin, diffs, and validation (stores nothing)."""
    if payload.operator_id not in OPERATORS:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "unknown_operator",
                "message": f"Unknown operator_id: {payload.operator_id}",
                "details": {},
            },
        )

    wf, workflow_yaml = _load_workflow_yaml(db, payload.workflow_id)
    _, parse_res = parse_safe_yaml(workflow_yaml)
    if not parse_res.passed:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_workflow_yaml",
                "message": parse_res.reason,
                "details": {"errors": list(parse_res.errors)},
            },
        )

    try:
        artifact = generate_mutation(
            workflow_yaml=workflow_yaml,
            operator_id=payload.operator_id,
            target_path=payload.target,
            expected_file=wf.path or ".github/workflows/ci.yml",
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "mutation_target_error",
                "message": str(exc),
                "details": {
                    "workflow_id": payload.workflow_id,
                    "operator_id": payload.operator_id,
                    "target": payload.target,
                },
            },
        ) from exc

    report = validate_mutation_artifact(artifact)
    return PreviewResponse(
        workflow_id=payload.workflow_id,
        operator_id=artifact.operator_id,
        weakness_class=artifact.weakness_class,
        target_path=artifact.target_path,
        region=artifact.region,
        expected_file=artifact.expected_file,
        line_start=artifact.line_start,
        line_end=artifact.line_end,
        original_value=artifact.original_value,
        mutated_value=artifact.mutated_value,
        explanation=artifact.explanation,
        hardened_yaml=artifact.hardened_yaml,
        mutant_yaml=artifact.mutant_yaml,
        twin_yaml=artifact.twin_yaml,
        original_hash=artifact.original_hash,
        hardened_hash=artifact.hardened_hash,
        mutant_hash=artifact.mutant_hash,
        twin_hash=artifact.twin_hash,
        diff_original_to_hardened=artifact.diff_original_to_hardened,
        diff_hardened_to_mutant=artifact.diff_hardened_to_mutant,
        diff_mutant_to_twin=artifact.diff_mutant_to_twin,
        validation=ValidationReportSchema(
            valid=report.valid,
            review_status=report.review_status,
            checks=[
                ValidationCheckItem(
                    name=c.name, passed=c.passed, reason=c.reason, details=list(c.details)
                )
                for c in report.checks
            ],
            reasons=list(report.reasons),
        ),
    )


@router.post("/mutations/validate", response_model=ValidateEditResponse)
def validate_custom_edit(payload: ValidateEditRequest) -> ValidateEditResponse:
    """Validate a custom user-edited workflow YAML and flag it as unvalidated ground truth."""
    if payload.expected_class not in WEAKNESS_CLASSES:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "unknown_weakness_class",
                "message": f"Unknown expected_class: {payload.expected_class}",
                "details": {"allowed": sorted(WEAKNESS_CLASSES)},
            },
        )

    checks: list[ValidationCheckItem] = []
    reasons: list[str] = []

    _, parse_res = parse_safe_yaml(payload.content)
    checks.append(
        ValidationCheckItem(
            name="safe_yaml_edited",
            passed=parse_res.passed,
            reason=parse_res.reason,
            details=list(parse_res.errors),
        )
    )
    if not parse_res.passed:
        reasons.append(f"safe_yaml_edited:{parse_res.reason}")

    schema_res = validate_github_workflow_schema(payload.content)
    checks.append(
        ValidationCheckItem(
            name="github_schema_edited",
            passed=schema_res.passed,
            reason=schema_res.reason,
            details=list(schema_res.errors),
        )
    )
    if not schema_res.passed:
        reasons.append(f"github_schema_edited:{schema_res.reason}")

    class_ops = [
        op.operator_id for op in OPERATORS.values() if op.weakness_class == payload.expected_class
    ]
    pred_ok = False
    pred_reason = "no_matching_operator_predicate"
    for op_id in class_ops:
        ok, reason = evaluate_semantic_predicate(payload.content, op_id, payload.expected_region)
        if ok:
            pred_ok = True
            pred_reason = f"{op_id}:{reason}"
            break
        pred_reason = reason

    checks.append(
        ValidationCheckItem(
            name="semantic_predicate_edited",
            passed=pred_ok,
            reason=pred_reason,
            details=[],
        )
    )
    if not pred_ok:
        reasons.append(f"semantic_predicate_edited:{pred_reason}")

    return ValidateEditResponse(
        valid=parse_res.passed and schema_res.passed,
        custom_unvalidated_ground_truth=True,
        ground_truth_status="custom_unvalidated_ground_truth",
        expected_class=payload.expected_class,
        expected_region=payload.expected_region,
        predicate_matched=pred_ok,
        predicate_reason=pred_reason,
        checks=checks,
        reasons=reasons,
    )
