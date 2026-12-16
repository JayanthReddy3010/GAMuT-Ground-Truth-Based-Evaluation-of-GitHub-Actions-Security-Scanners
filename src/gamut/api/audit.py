"""Phase 5 §27.1 two-reviewer human audit endpoints (blinded & completion-locked)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from gamut.api.deps import get_db
from gamut.audit.service import (
    adjudicate_audit_case,
    get_audit_summary,
    get_blinded_audit_queue,
    submit_audit_label,
)

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])

AnswerLiteral = Literal["yes", "no", "unsure"]


class AuditLabelRequest(BaseModel):
    case_id: int = Field(ge=1)
    reviewer: Literal["R1", "R2"]
    realistic: AnswerLiteral
    weakness_present: AnswerLiteral
    twin_clean: AnswerLiteral
    notes: str | None = None


class AuditLabelResponse(BaseModel):
    id: int
    case_id: int
    reviewer: str
    revision: int
    realistic: str
    weakness_present: str
    twin_clean: str
    notes: str | None


class AuditAdjudicateRequest(BaseModel):
    case_id: int = Field(ge=1)
    adjudicated_by: str = Field(min_length=2, max_length=16)
    final_realistic: AnswerLiteral
    final_weakness_present: AnswerLiteral
    final_twin_clean: AnswerLiteral
    reason: str | None = None


@router.get("/queue")
def read_audit_queue(
    db: Annotated[Session, Depends(get_db)],
    reviewer: Literal["R1", "R2"] = Query(...),
) -> dict[str, Any]:
    """Return the blinded, randomized stratified audit queue for R1 or R2."""
    try:
        return get_blinded_audit_queue(db, reviewer=reviewer)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "audit_sample_not_found", "message": str(exc), "details": {}},
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_reviewer", "message": str(exc), "details": {}},
        ) from exc


@router.post("/labels", response_model=AuditLabelResponse)
def post_audit_label(
    payload: AuditLabelRequest,
    db: Annotated[Session, Depends(get_db)],
) -> AuditLabelResponse:
    """Append an independent R1 or R2 audit submission (creates new revision on edit)."""
    try:
        row = submit_audit_label(
            db,
            case_id=payload.case_id,
            reviewer=payload.reviewer,
            realistic=payload.realistic,
            weakness_present=payload.weakness_present,
            twin_clean=payload.twin_clean,
            notes=payload.notes,
        )
        db.commit()
        return AuditLabelResponse(
            id=row.id,
            case_id=row.case_id,
            reviewer=row.reviewer,
            revision=row.revision,
            realistic=row.realistic,
            weakness_present=row.weakness_present,
            twin_clean=row.twin_clean,
            notes=row.notes,
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "case_not_found", "message": str(exc), "details": {}},
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_audit_submission", "message": str(exc), "details": {}},
        ) from exc


@router.post("/adjudicate")
def post_audit_adjudication(
    payload: AuditAdjudicateRequest,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Record R3 adjudication for a disagreed case and exclude failed/unsure cases."""
    try:
        res = adjudicate_audit_case(
            db,
            case_id=payload.case_id,
            adjudicated_by=payload.adjudicated_by,
            final_realistic=payload.final_realistic,
            final_weakness_present=payload.final_weakness_present,
            final_twin_clean=payload.final_twin_clean,
            reason=payload.reason,
        )
        db.commit()
        return res
    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "audit_not_found", "message": str(exc), "details": {}},
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_adjudication", "message": str(exc), "details": {}},
        ) from exc


@router.get("/summary")
def read_audit_summary(
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Return progress and completion-locked Cohen's kappa summary."""
    try:
        return get_audit_summary(db)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "audit_sample_not_found", "message": str(exc), "details": {}},
        ) from exc
