"""Phase 4 read-only evaluation and benchmark metrics endpoints (§10, §23.2)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.api.deps import get_db
from gamut.db.models.ops import Experiment, part_a_benchmark_predicate
from gamut.match.models import ALLOWED_TOLERANCES
from gamut.metrics.bootstrap import DEFAULT_BOOTSTRAP_REPLICATES, DEFAULT_BOOTSTRAP_SEED
from gamut.metrics.service import compute_benchmark_metrics, get_case_evaluation

router = APIRouter(prefix="/api/v1", tags=["evaluation"])


class CaseMatchItem(BaseModel):
    id: int
    experiment_id: int
    scanner_id: int
    capability_level: str | None
    evaluable: bool
    outcome: str
    tolerance_used: str
    mutant_execution_id: int | None
    mutant_status: str | None
    hardened_execution_id: int | None
    hardened_status: str | None
    twin_execution_id: int | None
    twin_status: str | None
    matched_finding_id: int | None
    hardened_matching_finding_id: int | None
    twin_matching_finding_id: int | None


class CaseEvaluationResponse(BaseModel):
    case_id: int
    workflow_id: int
    weakness_class: str
    operator_id: str
    expected_file: str
    line_start: int
    line_end: int
    review_status: str
    tolerance: str
    matches: list[CaseMatchItem]


class BenchmarkMetricsResponse(BaseModel):
    part: str
    experiment_id: int | None = None
    included_scanner_ids: list[int] | None = None
    unexecuted_scanners: list[dict[str, Any]] | None = None
    tolerance: str
    bootstrap_config: dict[str, int]
    recall: list[dict[str, Any]]
    twin_control: list[dict[str, Any]]
    jaccard_overlap: list[dict[str, Any]]
    sensitivity: list[dict[str, Any]]
    execution: dict[str, Any]


@router.get("/cases/{case_id}/evaluation", response_model=CaseEvaluationResponse)
def read_case_evaluation(
    case_id: int,
    db: Annotated[Session, Depends(get_db)],
    scanner_id: int | None = Query(default=None, ge=1),
    tolerance: str = Query(default="overlap"),
) -> CaseEvaluationResponse:
    """Return traceable evaluation inputs and match outcomes for one case (read-only)."""
    if tolerance not in ALLOWED_TOLERANCES:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_tolerance",
                "message": f"Invalid tolerance: {tolerance}",
                "details": {"allowed": list(ALLOWED_TOLERANCES)},
            },
        )
    try:
        data = get_case_evaluation(
            db, case_id=case_id, scanner_id=scanner_id, tolerance=tolerance
        )
        return CaseEvaluationResponse(**data)
    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "case_not_found", "message": str(exc), "details": {}},
        ) from exc


@router.get("/metrics/benchmark", response_model=BenchmarkMetricsResponse)
def read_benchmark_metrics(
    db: Annotated[Session, Depends(get_db)],
    experiment_id: int | None = Query(default=None, ge=1),
    weakness_class: str | None = Query(default=None, alias="class"),
    scanner_id: int | None = Query(default=None, ge=1),
    tolerance: str = Query(default="overlap"),
    replicates: int = Query(default=DEFAULT_BOOTSTRAP_REPLICATES, ge=1, le=10000),
    seed: int = Query(default=DEFAULT_BOOTSTRAP_SEED),
) -> BenchmarkMetricsResponse:
    """Return Part A benchmark metrics with Wilson & cluster-bootstrap intervals (read-only)."""
    if tolerance not in ALLOWED_TOLERANCES:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_tolerance",
                "message": f"Invalid tolerance: {tolerance}",
                "details": {"allowed": list(ALLOWED_TOLERANCES)},
            },
        )
    resolved_exp_id = experiment_id
    if resolved_exp_id is None:
        bench_ids = db.scalars(
            select(Experiment.id)
            .where(part_a_benchmark_predicate())
            .order_by(Experiment.id.asc())
        ).all()
        if len(bench_ids) > 1:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "ambiguous_benchmark_experiment",
                    "message": "Multiple benchmark experiments exist; specify experiment_id.",
                    "details": {"available_experiment_ids": [int(x) for x in bench_ids]},
                },
            )
        if len(bench_ids) == 1:
            resolved_exp_id = int(bench_ids[0])
    try:
        data = compute_benchmark_metrics(
            db,
            weakness_class=weakness_class,
            scanner_id=scanner_id,
            tolerance=tolerance,
            replicates=replicates,
            seed=seed,
            experiment_id=resolved_exp_id,
        )
    except KeyError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "experiment_not_found", "message": str(exc), "details": {}},
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_experiment_source", "message": str(exc), "details": {}},
        ) from exc
    return BenchmarkMetricsResponse(**data)
