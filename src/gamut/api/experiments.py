"""Phase 3 execution API endpoints: experiments, progress, results, scanners, jobs (§14, §23)."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from gamut.api.deps import get_db
from gamut.config import PROJECT_ROOT
from gamut.db.models.execution import Execution, Finding, Match
from gamut.db.models.ops import Experiment, Job
from gamut.db.models.scanner import Scanner
from gamut.db.models.workflow import Case, Variant, Workflow
from gamut.jobs.queue import enqueue_scan_jobs
from gamut.mutate.engine import generate_mutation
from gamut.mutate.registry import OPERATORS, WEAKNESS_CLASSES
from gamut.part_a.provenance import raw_yaml_hash
from gamut.scanners.registry import sync_scanners_to_db
from gamut.validate.schema import parse_safe_yaml, validate_github_workflow_schema
from gamut.validate.validators import validate_mutation_artifact

router = APIRouter(prefix="/api/v1", tags=["execution"])

LAB_DATA_ROOT = PROJECT_ROOT / "data" / "lab"


class CreateExperimentRequest(BaseModel):
    source: Literal["benchmark", "interactive", "upload"] = "interactive"
    workflow_ids: list[int] = Field(default_factory=list)
    upload_id: int | None = None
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
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> CreateExperimentResponse:
    """Create (or replay) an experiment manifest and enqueue scan jobs (never blocks)."""
    eff_source = payload.source
    if payload.upload_id is not None:
        if payload.source == "benchmark":
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "upload_cannot_be_benchmark",
                    "message": "Uploaded workflows cannot use source='benchmark'",
                    "details": {"upload_id": payload.upload_id},
                },
            )
        if payload.workflow_ids and set(payload.workflow_ids) != {payload.upload_id}:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "conflicting_upload_and_workflow_ids",
                    "message": "upload_id cannot be combined with other workflow_ids",
                    "details": {},
                },
            )
        eff_source = "upload"
        wf_ids = [payload.upload_id]
    else:
        wf_ids = sorted(set(payload.workflow_ids))

    raw_case_ids = payload.case_spec.get("case_ids")
    selected_cases: list[Case] = []
    if isinstance(raw_case_ids, list) and raw_case_ids:
        try:
            case_id_list = sorted({int(cid) for cid in raw_case_ids})
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "invalid_case_ids",
                    "message": "case_ids must be a list of integer IDs",
                    "details": {},
                },
            ) from exc
        selected_cases = db.scalars(
            select(Case).where(Case.id.in_(case_id_list)).order_by(Case.id.asc())
        ).all()
        if len(selected_cases) != len(case_id_list):
            missing_c = sorted(set(case_id_list) - {c.id for c in selected_cases})
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "case_not_found",
                    "message": f"Unknown case_ids: {missing_c}",
                    "details": {"missing_case_ids": missing_c},
                },
            )
        if not wf_ids:
            wf_ids = sorted({c.workflow_id for c in selected_cases})
        elif any(c.workflow_id not in wf_ids for c in selected_cases):
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "case_workflow_mismatch",
                    "message": "Selected case_ids do not belong to the provided workflow_ids",
                    "details": {},
                },
            )

    if not wf_ids:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "missing_workflow_or_upload",
                "message": "Provide workflow_ids or upload_id",
                "details": {},
            },
        )

    sc_ids = sorted(set(payload.scanner_ids))

    found_wfs = db.scalars(select(Workflow).where(Workflow.id.in_(wf_ids))).all()
    if len(found_wfs) != len(wf_ids):
        missing = sorted(set(wf_ids) - {w.id for w in found_wfs})
        raise HTTPException(
            status_code=404,
            detail={
                "code": "workflow_not_found",
                "message": f"Unknown workflow_ids: {missing}",
                "details": {"missing_workflow_ids": missing},
            },
        )

    if payload.upload_id is not None:
        up_wf = found_wfs[0]
        if up_wf.part != "upload":
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "not_an_upload_workflow",
                    "message": f"Workflow {payload.upload_id} is not an upload",
                    "details": {"upload_id": payload.upload_id},
                },
            )
        if up_wf.expires_at is not None and up_wf.expires_at < datetime.now(UTC):
            raise HTTPException(
                status_code=410,
                detail={
                    "code": "upload_expired",
                    "message": f"Upload {payload.upload_id} has expired",
                    "details": {"upload_id": payload.upload_id},
                },
            )
    elif eff_source == "upload":
        if any(w.part != "upload" for w in found_wfs):
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "upload_source_requires_upload_workflow",
                    "message": "source='upload' may only reference upload workflows",
                    "details": {"workflow_ids": wf_ids},
                },
            )
    elif eff_source == "interactive":
        if any(w.part == "upload" for w in found_wfs):
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "upload_workflow_requires_upload_source",
                    "message": "Upload workflows must use source='upload' or upload_id",
                    "details": {"workflow_ids": wf_ids},
                },
            )
    elif eff_source == "benchmark":
        if (
            payload.case_spec.get("custom_edit")
            or payload.case_spec.get("operator_id")
            or any(w.part not in ("A", "synthetic") for w in found_wfs)
        ):
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "benchmark_source_not_allowed",
                    "message": (
                        "Interactive/custom/Part-B inputs cannot create source='benchmark' "
                        "experiments"
                    ),
                    "details": {"workflow_ids": wf_ids},
                },
            )

    if eff_source == "upload" and (
        payload.case_spec.get("custom_edit") or payload.case_spec.get("operator_id")
    ):
        raise HTTPException(
            status_code=409,
            detail={
                "code": "upload_cannot_contain_mutations",
                "message": "Upload experiments scan uploaded YAML directly without mutations",
                "details": {},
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

    manifest: dict[str, Any] = {
        "source": eff_source,
        "workflow_ids": wf_ids,
        "scanner_ids": sc_ids,
        "case_spec": payload.case_spec,
    }
    mhash = _manifest_hash(manifest)

    existing = db.scalars(select(Experiment).where(Experiment.manifest_hash == mhash)).first()
    if existing is not None:
        existing_jobs = db.scalars(
            select(Job.id).where(Job.experiment_id == existing.id).order_by(Job.id.asc())
        ).all()
        queued_replay = db.scalars(
            select(Job.id).where(Job.experiment_id == existing.id, Job.state == "queued").limit(1)
        ).first()
        if queued_replay is not None:
            wm = getattr(request.app.state, "worker_manager", None)
            if wm is not None:
                wm.notify_experiment(existing.id)
        return CreateExperimentResponse(
            experiment_id=existing.id,
            job_ids=list(existing_jobs),
            idempotent_replay=True,
        )

    explicit_variant_ids = payload.case_spec.get("variant_ids")
    custom_edit = payload.case_spec.get("custom_edit")
    op_id = payload.case_spec.get("operator_id")
    op_target = payload.case_spec.get("target")

    if isinstance(explicit_variant_ids, list) and explicit_variant_ids:
        req_vids = sorted({int(v) for v in explicit_variant_ids})
        variants = db.scalars(
            select(Variant)
            .where(
                Variant.id.in_(req_vids),
                Variant.workflow_id.in_(wf_ids),
            )
            .order_by(Variant.id.asc())
        ).all()
        if len(variants) != len(req_vids):
            missing_v = sorted(set(req_vids) - {v.id for v in variants})
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "variant_not_found",
                    "message": f"Unknown or mismatched variant_ids: {missing_v}",
                    "details": {"missing_variant_ids": missing_v},
                },
            )
    elif selected_cases:
        if eff_source == "benchmark" and any(
            not (c.validation or {}).get("valid", False) for c in selected_cases
        ):
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "invalid_case_cannot_be_benchmark",
                    "message": "Invalid cases cannot be run with source='benchmark'",
                    "details": {},
                },
            )
        case_vids: list[int] = []
        for c in selected_cases:
            case_vids.extend([c.hardened_variant_id, c.mutant_variant_id, c.twin_variant_id])
        variants = db.scalars(
            select(Variant).where(Variant.id.in_(sorted(set(case_vids)))).order_by(Variant.id.asc())
        ).all()
        manifest["case_ids"] = [c.id for c in selected_cases]
        if len(selected_cases) == 1:
            manifest["case_id"] = selected_cases[0].id
        manifest["ground_truth_status"] = (
            "operator_validated"
            if all((c.validation or {}).get("valid", False) for c in selected_cases)
            else "operator_invalid"
        )
    elif isinstance(custom_edit, dict) and custom_edit.get("content"):
        if eff_source == "benchmark":
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "custom_edit_cannot_be_benchmark",
                    "message": "Custom unvalidated edits cannot use source='benchmark'",
                    "details": {},
                },
            )
        exp_cls = str(custom_edit.get("expected_class") or "")
        if exp_cls and exp_cls not in WEAKNESS_CLASSES:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "unknown_weakness_class",
                    "message": f"Unknown expected_class: {exp_cls}",
                    "details": {"allowed": sorted(WEAKNESS_CLASSES)},
                },
            )
        yaml_txt = str(custom_edit["content"])
        _, pr = parse_safe_yaml(yaml_txt)
        if not pr.passed:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": pr.reason,
                    "message": f"Safe YAML validation failed: {pr.reason}",
                    "details": {"errors": list(pr.errors)},
                },
            )
        sr = validate_github_workflow_schema(yaml_txt)
        if not sr.passed:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": sr.reason,
                    "message": f"Workflow schema validation failed: {sr.reason}",
                    "details": {"errors": list(sr.errors)},
                },
            )
        lab_dir = LAB_DATA_ROOT / f"exp_{mhash[:12]}"
        lab_dir.mkdir(parents=True, exist_ok=True)
        custom_path = lab_dir / "custom_edit.yml"
        custom_path.write_text(yaml_txt, encoding="utf-8")
        v_custom = Variant(
            workflow_id=wf_ids[0],
            kind="mutant",
            content_hash=raw_yaml_hash(yaml_txt),
            storage_path=str(custom_path),
        )
        db.add(v_custom)
        db.flush()
        variants = [v_custom]
        manifest["ground_truth_status"] = "custom_unvalidated_ground_truth"
    elif op_id or op_target:
        if not (op_id and op_target and len(wf_ids) == 1):
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "operator_requires_single_workflow_and_target",
                    "message": "Operator mutation requires exactly 1 workflow_id, operator_id, and target",
                    "details": {"workflow_ids": wf_ids},
                },
            )
        if op_id not in OPERATORS:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "unknown_operator",
                    "message": f"Unknown operator_id: {op_id}",
                    "details": {},
                },
            )
        orig_var = db.scalars(
            select(Variant)
            .where(Variant.workflow_id == wf_ids[0], Variant.kind == "original")
            .order_by(Variant.id.asc())
            .limit(1)
        ).first()
        from gamut.config import resolve_storage_path

        orig_path = resolve_storage_path(orig_var.storage_path) if orig_var is not None else None
        if orig_var is None or orig_path is None or not orig_path.is_file():
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "workflow_content_not_found",
                    "message": f"Original workflow file missing for workflow {wf_ids[0]}",
                    "details": {},
                },
            )
        wf_yaml = orig_path.read_text(encoding="utf-8")
        try:
            artifact = generate_mutation(
                workflow_yaml=wf_yaml,
                operator_id=str(op_id),
                target_path=str(op_target),
                expected_file=found_wfs[0].path or ".github/workflows/ci.yml",
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "mutation_target_error",
                    "message": str(exc),
                    "details": {},
                },
            ) from exc
        report = validate_mutation_artifact(artifact)
        lab_dir = LAB_DATA_ROOT / f"exp_{mhash[:12]}"
        lab_dir.mkdir(parents=True, exist_ok=True)
        hard_p = lab_dir / "hardened.yml"
        mut_p = lab_dir / "mutant.yml"
        twin_p = lab_dir / "twin.yml"
        hard_p.write_text(artifact.hardened_yaml, encoding="utf-8")
        mut_p.write_text(artifact.mutant_yaml, encoding="utf-8")
        twin_p.write_text(artifact.twin_yaml, encoding="utf-8")
        v_hard = Variant(
            workflow_id=wf_ids[0],
            kind="hardened",
            parent_id=orig_var.id,
            content_hash=artifact.hardened_hash,
            storage_path=str(hard_p),
        )
        v_mut = Variant(
            workflow_id=wf_ids[0],
            kind="mutant",
            parent_id=orig_var.id,
            content_hash=artifact.mutant_hash,
            storage_path=str(mut_p),
        )
        v_twin = Variant(
            workflow_id=wf_ids[0],
            kind="twin",
            parent_id=orig_var.id,
            content_hash=artifact.twin_hash,
            storage_path=str(twin_p),
        )
        db.add_all([v_hard, v_mut, v_twin])
        db.flush()

        case_row = Case(
            workflow_id=wf_ids[0],
            weakness_class=artifact.weakness_class,
            operator_id=artifact.operator_id,
            target_path=artifact.target_path,
            expected_file=artifact.expected_file,
            line_start=artifact.line_start,
            line_end=artifact.line_end,
            region=artifact.region,
            original_value=artifact.original_value,
            mutated_value=artifact.mutated_value,
            explanation=artifact.explanation,
            hardened_variant_id=v_hard.id,
            mutant_variant_id=v_mut.id,
            twin_variant_id=v_twin.id,
            validation={
                "valid": report.valid,
                "review_status": report.review_status,
                "checks": [
                    {"name": c.name, "passed": c.passed, "reason": c.reason} for c in report.checks
                ],
                "reasons": list(report.reasons),
            },
            review_status="interactive_unreviewed",
        )
        db.add(case_row)
        db.flush()
        manifest["case_id"] = case_row.id
        manifest["ground_truth_status"] = (
            "operator_validated" if report.valid else "operator_invalid"
        )
        variants = [v_hard, v_mut, v_twin]
    else:
        variants = db.scalars(
            select(Variant)
            .where(Variant.workflow_id.in_(wf_ids), Variant.kind == "original")
            .order_by(Variant.id.asc())
        ).all()
        if eff_source == "upload":
            manifest["ground_truth_status"] = "native_scanner_findings_no_ground_truth"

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
        source=eff_source,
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

    wm = getattr(request.app.state, "worker_manager", None)
    if wm is not None:
        wm.notify_experiment(exp.id)

    return CreateExperimentResponse(
        experiment_id=exp.id,
        job_ids=[j.id for j in jobs],
        idempotent_replay=False,
    )


@router.get("/experiments/{experiment_id}")
def get_experiment(experiment_id: int, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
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


@router.get("/worker/status")
def get_worker_status(request: Request) -> dict[str, Any]:
    """Return status of the supervised background scanner worker, if configured."""
    wm = getattr(request.app.state, "worker_manager", None)
    if wm is None:
        return {
            "enabled": False,
            "running": False,
            "alive": False,
            "worker_id": None,
            "last_error": None,
        }
    return wm.status()


@router.get("/experiments/{experiment_id}/progress")
def get_experiment_progress(
    experiment_id: int,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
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

    job_errors = [
        {
            "job_id": j.id,
            "state": j.state,
            "attempts": j.attempts,
            "error": j.error,
        }
        for j in jobs
        if j.error
    ][:20]
    all_terminal = (
        bool(jobs)
        and job_counts.get("queued", 0) == 0
        and job_counts.get("running", 0) == 0
    )
    queued_without_worker = (
        bool(jobs)
        and job_counts.get("queued", 0) == len(jobs)
        and job_counts.get("running", 0) == 0
    )

    wm = getattr(request.app.state, "worker_manager", None)
    return {
        "experiment_id": experiment_id,
        "total_jobs": len(jobs),
        "job_states": job_counts,
        "execution_statuses": exec_counts,
        "job_errors": job_errors,
        "all_terminal": all_terminal,
        "queued_without_worker": queued_without_worker,
        "worker_status": wm.status() if wm is not None else None,
    }


@router.get("/experiments")
def list_experiments(
    db: Annotated[Session, Depends(get_db)],
    source: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """List experiments with pagination and optional source filter (§23.2)."""
    base = select(Experiment)
    cnt_stmt = select(func.count()).select_from(Experiment)
    if source:
        base = base.where(Experiment.source == source)
        cnt_stmt = cnt_stmt.where(Experiment.source == source)
    total = int(db.scalar(cnt_stmt) or 0)
    rows = db.scalars(base.order_by(Experiment.id.desc()).limit(limit).offset(offset)).all()
    return {
        "items": [
            {
                "id": e.id,
                "source": e.source,
                "manifest": e.manifest,
                "manifest_hash": e.manifest_hash,
                "created_at": e.created_at.isoformat(),
            }
            for e in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/experiments/{experiment_id}/results")
def get_experiment_results(
    experiment_id: int, db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    """Return canonical execution records, normalised findings, and match outcomes."""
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
    scanners_by_id = {s.id: s for s in db.scalars(select(Scanner)).all()}
    execs = db.scalars(
        select(Execution)
        .where(Execution.experiment_id == experiment_id, Execution.is_canonical.is_(True))
        .order_by(Execution.id.asc())
    ).all()
    var_ids = [e.variant_id for e in execs]
    variants_by_id = (
        {v.id: v for v in db.scalars(select(Variant).where(Variant.id.in_(var_ids))).all()}
        if var_ids
        else {}
    )
    items: list[dict[str, Any]] = []
    for ex in execs:
        findings = db.scalars(
            select(Finding).where(Finding.execution_id == ex.id).order_by(Finding.id.asc())
        ).all()
        sc = scanners_by_id.get(ex.scanner_id)
        var = variants_by_id.get(ex.variant_id)
        items.append(
            {
                "execution_id": ex.id,
                "scanner_id": ex.scanner_id,
                "scanner_name": sc.name if sc else f"scanner_{ex.scanner_id}",
                "scanner_version": sc.version if sc else None,
                "variant_id": ex.variant_id,
                "variant_kind": var.kind if var else None,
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
    matches = db.scalars(
        select(Match).where(Match.experiment_id == experiment_id).order_by(Match.id.asc())
    ).all()
    match_items = [
        {
            "id": m.id,
            "case_id": m.case_id,
            "scanner_id": m.scanner_id,
            "scanner_name": scanners_by_id[m.scanner_id].name
            if m.scanner_id in scanners_by_id
            else f"scanner_{m.scanner_id}",
            "tolerance_used": m.tolerance_used,
            "outcome": m.outcome,
            "matched_finding_id": m.matched_finding_id,
            "hardened_matching_finding_id": m.hardened_matching_finding_id,
            "twin_matching_finding_id": m.twin_matching_finding_id,
        }
        for m in matches
    ]
    manifest = exp.manifest or {}
    return {
        "experiment_id": experiment_id,
        "source": exp.source,
        "ground_truth_status": manifest.get("ground_truth_status"),
        "case_id": manifest.get("case_id"),
        "executions": items,
        "matches": match_items,
    }


@router.get("/executions/{execution_id}/raw")
def get_execution_raw(execution_id: int, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """Return stored execution metadata and raw output/log evidence for an opaque execution_id."""
    ex = db.get(Execution, execution_id)
    if ex is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "execution_not_found",
                "message": f"Execution {execution_id} not found",
                "details": {},
            },
        )
    sc = db.get(Scanner, ex.scanner_id)
    findings = db.scalars(
        select(Finding).where(Finding.execution_id == ex.id).order_by(Finding.id.asc())
    ).all()
    raw_records = [
        {
            "finding_id": f.id,
            "rule_id": f.rule_id,
            "mapped_class": f.mapped_class,
            "file": f.file,
            "line_start": f.line_start,
            "line_end": f.line_end,
            "raw": f.raw,
        }
        for f in findings
    ]
    return {
        "execution_id": ex.id,
        "experiment_id": ex.experiment_id,
        "scanner_id": ex.scanner_id,
        "scanner_name": sc.name if sc else None,
        "scanner_version": sc.version if sc else None,
        "variant_id": ex.variant_id,
        "status": ex.status,
        "exit_code": ex.exit_code,
        "runtime_ms": ex.runtime_ms,
        "input_hash": ex.input_hash,
        "config_hash": ex.config_hash,
        "raw_output_hash": ex.raw_output_hash,
        "error": ex.error,
        "raw_finding_records": raw_records,
    }


@router.get("/experiments/{experiment_id}/export")
def export_experiment(
    experiment_id: int,
    db: Annotated[Session, Depends(get_db)],
    export_format: Literal["json", "csv"] = Query(default="json", alias="format"),
) -> Any:
    """Export an experiment with full manifest, workflow, scanner digest, and findings."""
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
    res_payload = get_experiment_results(experiment_id, db)
    wf_ids = (exp.manifest or {}).get("workflow_ids") or []
    wfs = db.scalars(select(Workflow).where(Workflow.id.in_(wf_ids))).all() if wf_ids else []
    sc_ids = (exp.manifest or {}).get("scanner_ids") or []
    scanners = db.scalars(select(Scanner).where(Scanner.id.in_(sc_ids))).all() if sc_ids else []

    if export_format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "experiment_id",
                "source",
                "execution_id",
                "scanner_name",
                "scanner_version",
                "variant_id",
                "variant_kind",
                "status",
                "runtime_ms",
                "raw_output_hash",
                "finding_id",
                "rule_id",
                "mapped_class",
                "file",
                "line_start",
                "line_end",
                "severity",
            ]
        )
        for ex in res_payload["executions"]:
            if not ex["findings"]:
                writer.writerow(
                    [
                        exp.id,
                        exp.source,
                        ex["execution_id"],
                        ex["scanner_name"],
                        ex["scanner_version"],
                        ex["variant_id"],
                        ex["variant_kind"],
                        ex["status"],
                        ex["runtime_ms"],
                        ex["raw_output_hash"],
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                        "",
                    ]
                )
            else:
                for f in ex["findings"]:
                    writer.writerow(
                        [
                            exp.id,
                            exp.source,
                            ex["execution_id"],
                            ex["scanner_name"],
                            ex["scanner_version"],
                            ex["variant_id"],
                            ex["variant_kind"],
                            ex["status"],
                            ex["runtime_ms"],
                            ex["raw_output_hash"],
                            f["id"],
                            f["rule_id"],
                            f["mapped_class"] or "",
                            f["file"],
                            f["line_start"] or "",
                            f["line_end"] or "",
                            f["severity"] or "",
                        ]
                    )
        return PlainTextResponse(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="experiment_{exp.id}.csv"'},
        )

    export_doc: dict[str, Any] = {
        "experiment": {
            "id": exp.id,
            "source": exp.source,
            "idempotency_hash": exp.manifest_hash,
            "manifest": exp.manifest,
            "manifest_hash": exp.manifest_hash,
            "created_at": exp.created_at.isoformat(),
        },
        "workflows": [
            {
                "id": w.id,
                "part": w.part,
                "source_repo": w.source_repo,
                "path": w.path,
                "commit_sha": w.commit_sha,
                "licence": w.licence,
                "file_hash": w.file_hash,
                "normalised_hash": w.normalised_hash,
            }
            for w in wfs
        ],
        "scanners": [
            {
                "id": s.id,
                "name": s.name,
                "version": s.version,
                "image_digest": s.image_digest,
                "config_hash": s.config_hash,
                "adapter_version": s.adapter_version,
            }
            for s in scanners
        ],
        **res_payload,
    }
    export_doc["reproducibility_manifest_hash"] = _manifest_hash(export_doc)
    return JSONResponse(
        content=export_doc,
        headers={"Content-Disposition": f'attachment; filename="experiment_{exp.id}.json"'},
    )


@router.post("/experiments/{experiment_id}/promote")
def promote_experiment(
    experiment_id: int, db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    """Explicitly promote a valid interactive operator-generated case and record in audit log."""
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
    if exp.source != "interactive":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "promotion_not_allowed_for_source",
                "message": (
                    f"Only interactive experiments can be promoted (got source='{exp.source}')"
                ),
                "details": {"experiment_id": experiment_id, "source": exp.source},
            },
        )
    manifest = exp.manifest or {}
    if manifest.get("ground_truth_status") == "custom_unvalidated_ground_truth":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "cannot_promote_custom_edit",
                "message": "Custom unvalidated edits cannot be promoted to benchmark ground truth",
                "details": {"experiment_id": experiment_id},
            },
        )
    case_id = manifest.get("case_id")
    if not case_id:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "no_case_to_promote",
                "message": "Interactive experiment does not reference a valid Case",
                "details": {"experiment_id": experiment_id},
            },
        )
    case_row = db.get(Case, int(case_id))
    if case_row is None or not bool((case_row.validation or {}).get("valid")):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_case_cannot_be_promoted",
                "message": "Only a validated Case may be promoted",
                "details": {"case_id": case_id},
            },
        )
    if case_row.review_status != "interactive_unreviewed":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "case_already_promoted_or_ineligible",
                "message": (
                    f"Case {case_row.id} has review_status='{case_row.review_status}' "
                    "and cannot be promoted again"
                ),
                "details": {"case_id": case_row.id, "review_status": case_row.review_status},
            },
        )

    row = db.execute(
        text(
            "SELECT previous_review_status, new_review_status, audit_id, created_at "
            "FROM public.gamut_promote_interactive_case(:eid, :cid, :st, :by)"
        ),
        {
            "eid": exp.id,
            "cid": case_row.id,
            "st": "promoted_interactive",
            "by": "api_user",
        },
    ).one()
    db.commit()

    audit_entry = {
        "audit_id": int(row.audit_id),
        "timestamp": row.created_at.isoformat(),
        "action": "promote_interactive_experiment",
        "experiment_id": exp.id,
        "manifest_hash": exp.manifest_hash,
        "case_id": case_row.id,
        "operator_id": case_row.operator_id,
        "previous_review_status": row.previous_review_status,
        "new_review_status": row.new_review_status,
        "initiated_by": "api_user",
        "outcome": "promoted",
    }
    return {"promoted": True, **audit_entry}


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
    rows = db.scalars(select(Scanner).order_by(Scanner.id.asc()).limit(limit).offset(offset)).all()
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
