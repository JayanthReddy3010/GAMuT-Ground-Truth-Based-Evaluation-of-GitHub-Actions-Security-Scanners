"""Phase 3 execution API endpoints: experiments, progress, results, scanners, jobs (§14, §23)."""

from __future__ import annotations

import hashlib
import json
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gamut.api.deps import get_db
from gamut.db.models.execution import Execution, Finding
from gamut.db.models.ops import Experiment, Job
from gamut.db.models.scanner import Scanner
from gamut.db.models.workflow import Variant, Workflow
from gamut.jobs.queue import enqueue_scan_jobs
from gamut.scanners.registry import sync_scanners_to_db

router = APIRouter(prefix="/api/v1", tags=["execution"])


class CreateExperimentRequest(BaseModel):
    source: Literal["benchmark", "interactive", "upload"] = "interactive"
    workflow_ids: list[int] = Field(..., min_length=1)
    case_spec: dict[str, Any] = Field(default_factory=dict)
    scanner_ids: list[int] = Field(..., min_length=1)


class CreateExperimentResponse(BaseModel):
    experiment_id: int
    job_ids: list[int]
    idempotent_replay: bool = False


def _manifest_hash(manifest: dict[str, Any]) -> str:
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@router.post(
    "/experiments",
    response_model=CreateExperimentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_experiment(
    payload: CreateExperimentRequest,
    db: Annotated[Session, Depends(get_db)],
) -> CreateExperimentResponse:
    """Create (or replay) an experiment manifest and enqueue scan jobs (never blocks)."""
    wf_ids = sorted(set(payload.workflow_ids))
    sc_ids = sorted(set(payload.scanner_ids))

    found_wfs = db.scalars(select(Workflow.id).where(Workflow.id.in_(wf_ids))).all()
    if len(found_wfs) != len(wf_ids):
        missing = sorted(set(wf_ids) - set(found_wfs))
        raise HTTPException(
            status_code=404,
            detail={
                "code": "workflow_not_found",
                "message": f"Unknown workflow_ids: {missing}",
                "details": {"missing_workflow_ids": missing},
            },
        )

    found_sc = db.scalars(select(Scanner.id).where(Scanner.id.in_(sc_ids))).all()
    if len(found_sc) != len(sc_ids):
        missing_sc = sorted(set(sc_ids) - set(found_sc))
        raise HTTPException(
            status_code=404,
            detail={
                "code": "scanner_not_found",
                "message": f"Unknown scanner_ids: {missing_sc}",
                "details": {"missing_scanner_ids": missing_sc},
            },
        )

    manifest = {
        "source": payload.source,
        "workflow_ids": wf_ids,
        "scanner_ids": sc_ids,
        "case_spec": payload.case_spec,
    }
    mhash = _manifest_hash(manifest)

    existing = db.scalars(
        select(Experiment).where(Experiment.manifest_hash == mhash)
    ).first()
    if existing is not None:
        existing_jobs = db.scalars(
            select(Job.id).where(Job.experiment_id == existing.id).order_by(Job.id.asc())
        ).all()
        return CreateExperimentResponse(
            experiment_id=existing.id,
            job_ids=list(existing_jobs),
            idempotent_replay=True,
        )

    explicit_variant_ids = payload.case_spec.get("variant_ids")
    if isinstance(explicit_variant_ids, list) and explicit_variant_ids:
        variants = db.scalars(
            select(Variant)
            .where(
                Variant.id.in_([int(v) for v in explicit_variant_ids]),
                Variant.workflow_id.in_(wf_ids),
            )
            .order_by(Variant.id.asc())
        ).all()
    else:
        variants = db.scalars(
            select(Variant)
            .where(Variant.workflow_id.in_(wf_ids), Variant.kind == "original")
            .order_by(Variant.id.asc())
        ).all()

    if not variants:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "no_variants_for_experiment",
                "message": "No matching variants found for workflow_ids",
                "details": {"workflow_ids": wf_ids},
            },
        )

    exp = Experiment(
        source=payload.source,
        manifest=manifest,
        manifest_hash=mhash,
    )
    db.add(exp)
    db.flush()

    tasks = [
        {
            "experiment_id": exp.id,
            "scanner_id": sid,
            "variant_id": v.id,
        }
        for v in variants
        for sid in sc_ids
    ]
    jobs = enqueue_scan_jobs(db, experiment_id=exp.id, tasks=tasks)
    db.commit()

    return CreateExperimentResponse(
        experiment_id=exp.id,
        job_ids=[j.id for j in jobs],
        idempotent_replay=False,
    )


@router.get("/experiments/{experiment_id}")
def get_experiment(
    experiment_id: int, db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    """Return experiment metadata and manifest."""
    exp = db.get(Experiment, experiment_id)
    if exp is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "experiment_not_found",
                "message": f"Experiment {experiment_id} not found",
                "details": {},
            },
        )
    return {
        "id": exp.id,
        "source": exp.source,
        "manifest": exp.manifest,
        "manifest_hash": exp.manifest_hash,
        "created_at": exp.created_at.isoformat(),
    }


@router.get("/experiments/{experiment_id}/progress")
def get_experiment_progress(
    experiment_id: int, db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    """Return per-state job counts and execution status counts for an experiment."""
    if db.get(Experiment, experiment_id) is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "experiment_not_found",
                "message": f"Experiment {experiment_id} not found",
                "details": {},
            },
        )
    jobs = db.scalars(select(Job).where(Job.experiment_id == experiment_id)).all()
    job_counts: dict[str, int] = {}
    for j in jobs:
        job_counts[j.state] = job_counts.get(j.state, 0) + 1

    execs = db.scalars(
        select(Execution).where(
            Execution.experiment_id == experiment_id, Execution.is_canonical.is_(True)
        )
    ).all()
    exec_counts: dict[str, int] = {}
    for ex in execs:
        exec_counts[ex.status] = exec_counts.get(ex.status, 0) + 1

    return {
        "experiment_id": experiment_id,
        "total_jobs": len(jobs),
        "job_states": job_counts,
        "execution_statuses": exec_counts,
    }


@router.get("/experiments/{experiment_id}/results")
def get_experiment_results(
    experiment_id: int, db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    """Return canonical execution records and normalised findings for an experiment."""
    if db.get(Experiment, experiment_id) is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "experiment_not_found",
                "message": f"Experiment {experiment_id} not found",
                "details": {},
            },
        )
    execs = db.scalars(
        select(Execution)
        .where(Execution.experiment_id == experiment_id, Execution.is_canonical.is_(True))
        .order_by(Execution.id.asc())
    ).all()
    items: list[dict[str, Any]] = []
    for ex in execs:
        findings = db.scalars(
            select(Finding).where(Finding.execution_id == ex.id).order_by(Finding.id.asc())
        ).all()
        items.append(
            {
                "execution_id": ex.id,
                "scanner_id": ex.scanner_id,
                "variant_id": ex.variant_id,
                "status": ex.status,
                "exit_code": ex.exit_code,
                "runtime_ms": ex.runtime_ms,
                "files_analysed": ex.files_analysed,
                "raw_output_hash": ex.raw_output_hash,
                "error": ex.error,
                "findings": [
                    {
                        "id": f.id,
                        "rule_id": f.rule_id,
                        "mapped_class": f.mapped_class,
                        "file": f.file,
                        "line_start": f.line_start,
                        "line_end": f.line_end,
                        "severity": f.severity,
                        "message": f.message,
                    }
                    for f in findings
                ],
            }
        )
    return {"experiment_id": experiment_id, "executions": items}


@router.get("/scanners")
def list_scanners(
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    """List registered pinned scanners with pagination (§23.1)."""
    sync_scanners_to_db(db)
    db.commit()
    total = db.scalar(select(func.count()).select_from(Scanner)) or 0
    rows = db.scalars(
        select(Scanner).order_by(Scanner.id.asc()).limit(limit).offset(offset)
    ).all()
    return {
        "items": [
            {
                "id": s.id,
                "name": s.name,
                "version": s.version,
                "image_digest": s.image_digest,
                "config_hash": s.config_hash,
                "adapter_version": s.adapter_version,
            }
            for s in rows
        ],
        "total": int(total),
        "limit": limit,
        "offset": offset,
    }


@router.get("/jobs")
def list_jobs(
    db: Annotated[Session, Depends(get_db)],
    state: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    """List queued/running/completed/failed jobs with pagination (§23.1)."""
    base = select(Job)
    cnt_stmt = select(func.count()).select_from(Job)
    if state is not None:
        base = base.where(Job.state == state)
        cnt_stmt = cnt_stmt.where(Job.state == state)
    total = db.scalar(cnt_stmt) or 0
    rows = db.scalars(base.order_by(Job.id.asc()).limit(limit).offset(offset)).all()
    return {
        "items": [
            {
                "id": j.id,
                "experiment_id": j.experiment_id,
                "type": j.type,
                "state": j.state,
                "attempts": j.attempts,
                "locked_by": j.locked_by,
                "error": j.error,
                "created_at": j.created_at.isoformat(),
            }
            for j in rows
        ],
        "total": int(total),
        "limit": limit,
        "offset": offset,
    }
