"""Part B Corpus, Batch Scan, Metrics, Exports, and Finding-Label API (§8, §23, §26, §27.2)."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gamut.api.deps import get_db
from gamut.db.models import (
    Capability,
    Execution,
    Experiment,
    Finding,
    FindingLabel,
    FindingSampleItem,
    Scanner,
    Variant,
    Workflow,
)
from gamut.part_b.batch import enqueue_part_b_scan
from gamut.part_b.metrics import PART_B_CAPTION, compute_part_b_metrics
from gamut.part_b.sampling import (
    compute_finding_label_summary,
    generate_finding_label_sample,
    submit_finding_label,
)

router = APIRouter(prefix="/api/v1", tags=["part_b"])


class EnqueuePartBScanRequest(BaseModel):
    experiment_name: str = Field(min_length=1, max_length=128)
    dataset_id: str | None = None
    scanner_names: list[str] | None = None
    batch_size: int = Field(default=25, ge=1, le=200)


class GenerateSampleRequest(BaseModel):
    experiment_id: int = Field(ge=1)
    sample_id: str | None = None
    seed: int = 42
    target_per_scanner: int = Field(default=30, ge=1, le=200)


class SubmitFindingLabelRequest(BaseModel):
    finding_id: int = Field(ge=1)
    reviewer: str = Field(min_length=1, max_length=16)
    label: Literal["true_positive", "false_alarm", "unclear"]
    false_alarm_reason: (
        Literal[
            "not_exploitable_in_context",
            "informational_or_lint",
            "wrong_location",
            "duplicate",
            "other",
        ]
        | None
    ) = None
    notes: str | None = None
    sampling_seed: int = 42
    sample_id: str | None = None


@router.get("/corpus/overview")
def get_corpus_overview(
    dataset_id: str | None = None,
    experiment_id: int | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return Part B corpus overview counts, execution reliability, and mandatory caption."""
    return compute_part_b_metrics(db, experiment_id=experiment_id, dataset_id=dataset_id)


@router.get("/corpus/workflows")
def list_corpus_workflows(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = None,
    org: str | None = None,
    repo: str | None = None,
    trigger: str | None = None,
    min_jobs: int | None = Query(default=None, ge=0),
    max_jobs: int | None = Query(default=None, ge=0),
    weakness_class: str | None = None,
    licence: str | None = None,
    dataset_id: str | None = None,
    dedup_status: str | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Server-side paginated Part B workflow explorer (§9.2)."""
    q = select(Workflow).where(Workflow.part == "B")
    if search:
        like = f"%{search.strip()}%"
        q = q.where(Workflow.source_repo.ilike(like) | Workflow.path.ilike(like))
    if org:
        q = q.where(Workflow.source_repo.ilike(f"{org.strip()}/%"))
    if repo:
        q = q.where(Workflow.source_repo == repo.strip())
    if licence:
        q = q.where(Workflow.licence == licence.strip())
    if dataset_id:
        q = q.where(Workflow.dataset_id == dataset_id.strip())
    if dedup_status == "unique":
        q = q.where(Workflow.valid.is_(True), Workflow.duplicate_of_workflow_id.is_(None))
    elif dedup_status == "duplicate":
        q = q.where(Workflow.duplicate_of_workflow_id.is_not(None))
    elif dedup_status == "invalid":
        q = q.where(Workflow.valid.is_(False))

    all_matching = db.execute(q.order_by(Workflow.id)).scalars().all()
    filtered: list[Workflow] = []
    for wf in all_matching:
        cats = wf.categories or {}
        elig = wf.eligibility or {}
        if trigger and trigger not in (cats.get("triggers") or []):
            continue
        jc = int(cats.get("job_count") or 0)
        if min_jobs is not None and jc < min_jobs:
            continue
        if max_jobs is not None and jc > max_jobs:
            continue
        if weakness_class and not elig.get(weakness_class, False):
            continue
        filtered.append(wf)

    total = len(filtered)
    start = (page - 1) * page_size
    page_items = filtered[start : start + page_size]

    # Attach native finding counts for page items only
    wf_ids = [w.id for w in page_items]
    finding_counts: dict[int, int] = {}
    if wf_ids:
        fc_rows = db.execute(
            select(Variant.workflow_id, func.count(Finding.id))
            .join(Execution, Execution.variant_id == Variant.id)
            .join(Finding, Finding.execution_id == Execution.id)
            .where(
                Variant.workflow_id.in_(wf_ids),
                Execution.is_canonical.is_(True),
            )
            .group_by(Variant.workflow_id)
        ).all()
        finding_counts = {int(wid): int(cnt) for wid, cnt in fc_rows}

    return {
        "caption": PART_B_CAPTION,
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [
            {
                "id": w.id,
                "source_repo": w.source_repo,
                "path": w.path,
                "commit_sha": w.commit_sha,
                "licence": w.licence,
                "dataset_id": w.dataset_id,
                "valid": w.valid,
                "has_unresolved_local_refs": w.has_unresolved_local_refs,
                "duplicate_of_workflow_id": w.duplicate_of_workflow_id,
                "triggers": (w.categories or {}).get("triggers", []),
                "job_count": (w.categories or {}).get("job_count", 0),
                "dedup_status": (w.categories or {}).get("dedup_status", "unique"),
                "eligibility": w.eligibility,
                "native_finding_count": finding_counts.get(w.id, 0),
            }
            for w in page_items
        ],
    }


@router.get("/corpus/workflows/{workflow_id}")
def get_corpus_workflow_detail(
    workflow_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return full provenance, original YAML, executions, and native findings for one Part B workflow."""
    wf = db.get(Workflow, workflow_id)
    if wf is None or wf.part != "B":
        raise HTTPException(
            status_code=404,
            detail={
                "code": "workflow_not_found",
                "message": f"Part B workflow {workflow_id} not found",
            },
        )

    var = db.execute(
        select(Variant).where(Variant.workflow_id == wf.id, Variant.kind == "original")
    ).scalar_one_or_none()

    yaml_content = ""
    if var and var.storage_path and Path(var.storage_path).is_file():
        yaml_content = Path(var.storage_path).read_text(encoding="utf-8", errors="replace")

    exec_rows = []
    finding_rows = []
    if var is not None:
        ex_list = db.execute(
            select(Execution, Scanner)
            .join(Scanner, Scanner.id == Execution.scanner_id)
            .where(Execution.variant_id == var.id, Execution.is_canonical.is_(True))
            .order_by(Scanner.name)
        ).all()
        for ex, sc in ex_list:
            exec_rows.append(
                {
                    "execution_id": ex.id,
                    "scanner": sc.name,
                    "scanner_version": sc.version,
                    "status": ex.status,
                    "runtime_ms": ex.runtime_ms,
                    "exit_code": ex.exit_code,
                    "raw_output_hash": ex.raw_output_hash,
                    "error": ex.error,
                }
            )
        f_list = db.execute(
            select(Finding, Scanner.name, Scanner.version)
            .join(Execution, Execution.id == Finding.execution_id)
            .join(Scanner, Scanner.id == Finding.scanner_id)
            .where(Execution.variant_id == var.id, Execution.is_canonical.is_(True))
            .order_by(Scanner.name, Finding.line_start)
        ).all()
        for f, sc_name, sc_ver in f_list:
            finding_rows.append(
                {
                    "id": f.id,
                    "finding_classification": "native_finding_unverified",
                    "scanner": sc_name,
                    "scanner_version": sc_ver,
                    "rule_id": f.rule_id,
                    "mapped_class": f.mapped_class,
                    "file": f.file,
                    "line_start": f.line_start,
                    "line_end": f.line_end,
                    "severity": f.severity,
                    "message": f.message,
                }
            )

    return {
        "caption": PART_B_CAPTION,
        "workflow": {
            "id": wf.id,
            "source_repo": wf.source_repo,
            "path": wf.path,
            "commit_sha": wf.commit_sha,
            "licence": wf.licence,
            "file_hash": wf.file_hash,
            "normalised_hash": wf.normalised_hash,
            "valid": wf.valid,
            "has_unresolved_local_refs": wf.has_unresolved_local_refs,
            "duplicate_of_workflow_id": wf.duplicate_of_workflow_id,
            "dataset_id": wf.dataset_id,
            "import_method": wf.import_method,
            "collection_date": wf.collection_date.isoformat() if wf.collection_date else None,
            "categories": wf.categories,
            "eligibility": wf.eligibility,
        },
        "yaml_content": yaml_content,
        "executions": exec_rows,
        "native_findings": finding_rows,
    }


@router.post("/corpus/scans", status_code=202)
def post_corpus_scan(
    req: EnqueuePartBScanRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Enqueue a Part B batch scan job (never runs scanners in-process)."""
    res = enqueue_part_b_scan(
        db,
        experiment_name=req.experiment_name,
        dataset_id=req.dataset_id,
        scanner_names=req.scanner_names,
        batch_size=req.batch_size,
    )
    db.commit()
    return {"status": "queued", **res}


@router.get("/corpus/metrics")
def get_corpus_metrics(
    experiment_id: int | None = None,
    dataset_id: str | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return permitted Part B metrics, coverage, Jaccard agreement, and reliability."""
    return compute_part_b_metrics(db, experiment_id=experiment_id, dataset_id=dataset_id)


@router.get("/corpus/capabilities")
def get_corpus_capabilities(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Return frozen scanner capability matrix alongside Part B comparisons."""
    scanners = db.execute(select(Scanner).order_by(Scanner.name)).scalars().all()
    caps = db.execute(select(Capability)).scalars().all()
    by_scanner: dict[int, dict[str, str]] = {}
    for c in caps:
        by_scanner.setdefault(c.scanner_id, {})[c.weakness_class] = c.level
    return {
        "scanners": [
            {
                "id": s.id,
                "name": s.name,
                "version": s.version,
                "image_digest": s.image_digest,
                "config_hash": s.config_hash,
                "capabilities": by_scanner.get(s.id, {}),
            }
            for s in scanners
        ]
    }


@router.get("/corpus/exports/json")
def export_corpus_json(
    experiment_id: int | None = None,
    dataset_id: str | None = None,
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Export anonymised aggregate Part B metrics & provenance metadata (§26 compliant)."""
    metrics = compute_part_b_metrics(db, experiment_id=experiment_id, dataset_id=dataset_id)
    scanners = db.execute(select(Scanner).order_by(Scanner.name)).scalars().all()
    exp = db.get(Experiment, experiment_id) if experiment_id is not None else None
    payload = {
        "export_policy": "Section 26 compliant: aggregate metrics only; no named repository finding lists.",
        "experiment": {
            "id": exp.id,
            "source": exp.source,
            "manifest_hash": exp.manifest_hash,
            "created_at": exp.created_at.isoformat(),
        }
        if exp
        else None,
        "scanner_provenance": [
            {
                "name": s.name,
                "version": s.version,
                "image_digest": s.image_digest,
                "config_hash": s.config_hash,
            }
            for s in scanners
        ],
        **metrics,
    }
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": 'attachment; filename="part_b_corpus_metrics.json"'},
    )


@router.get("/corpus/exports/csv")
def export_corpus_csv(
    experiment_id: int | None = None,
    dataset_id: str | None = None,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Export anonymised per-scanner Part B reliability & finding counts as CSV (§26 compliant)."""
    metrics = compute_part_b_metrics(db, experiment_id=experiment_id, dataset_id=dataset_id)
    scanners = {s.name: s for s in db.execute(select(Scanner)).scalars().all()}
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "scanner",
            "version",
            "config_hash",
            "attempted",
            "completed",
            "success_rate",
            "finding_count",
            "density_per_100_workflows",
            "median_runtime_ms",
            "caption",
        ]
    )
    for name, st in sorted(metrics["scanners"].items()):
        sc = scanners.get(name)
        writer.writerow(
            [
                name,
                st["version"],
                sc.config_hash if sc else "",
                st["attempted"],
                st["completed"],
                st["success_rate"],
                st["finding_count"],
                st["finding_density_per_100_workflows"],
                st["runtime_ms"]["median"],
                PART_B_CAPTION,
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="part_b_corpus_summary.csv"'},
    )


@router.post("/finding-labels/sample", status_code=201)
def post_finding_label_sample(
    req: GenerateSampleRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Generate a stratified Part B finding-label sample (~30/scanner), unlabelled (§27.2)."""
    try:
        res = generate_finding_label_sample(
            db,
            experiment_id=req.experiment_id,
            sample_id=req.sample_id,
            seed=req.seed,
            target_per_scanner=req.target_per_scanner,
        )
        db.commit()
        return res
    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail={"code": "sample_conflict", "message": str(exc)},
        ) from exc


@router.get("/finding-labels/queue")
def get_finding_label_queue(
    sample_id: str | None = None,
    blinded: bool = True,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return the Part B finding-label sample queue with workflow context and flagged lines."""
    q = (
        select(
            FindingSampleItem,
            Finding,
            Scanner.name,
            Variant.storage_path,
            Workflow.source_repo,
            Workflow.path,
        )
        .join(Finding, Finding.id == FindingSampleItem.finding_id)
        .join(Scanner, Scanner.id == FindingSampleItem.scanner_id)
        .join(Execution, Execution.id == Finding.execution_id)
        .join(Variant, Variant.id == Execution.variant_id)
        .join(Workflow, Workflow.id == Variant.workflow_id)
        .order_by(FindingSampleItem.presentation_rank)
    )
    if sample_id:
        q = q.where(FindingSampleItem.sample_id == sample_id)
    rows = db.execute(q).all()

    items = []
    for item, f, sc_name, spath, srepo, wpath in rows:
        context_excerpt = ""
        if spath and Path(spath).is_file():
            all_lines = Path(spath).read_text(encoding="utf-8", errors="replace").splitlines()
            ls = max(1, (f.line_start or 1) - 3)
            le = min(len(all_lines), (f.line_end or f.line_start or 1) + 3)
            context_excerpt = "\n".join(f"L{i}: {all_lines[i - 1]}" for i in range(ls, le + 1))

        latest_label = (
            db.execute(
                select(FindingLabel)
                .where(FindingLabel.finding_id == f.id)
                .order_by(FindingLabel.revision.desc())
            )
            .scalars()
            .first()
        )

        items.append(
            {
                "sample_id": item.sample_id,
                "presentation_rank": item.presentation_rank,
                "finding_id": f.id,
                "scanner": None if blinded else sc_name,
                "scanner_blinded": blinded,
                "weakness_class": item.weakness_class,
                "rule_id": f.rule_id,
                "file": f.file,
                "line_start": f.line_start,
                "line_end": f.line_end,
                "message": f.message,
                "source_repo": None if blinded else srepo,
                "workflow_path": wpath,
                "context_excerpt": context_excerpt,
                "latest_label": {
                    "reviewer": latest_label.reviewer,
                    "revision": latest_label.revision,
                    "label": latest_label.label,
                    "false_alarm_reason": latest_label.false_alarm_reason,
                    "notes": latest_label.notes,
                    "created_at": latest_label.created_at.isoformat(),
                }
                if latest_label
                else None,
            }
        )

    return {"sample_id": sample_id, "blinded": blinded, "total": len(items), "items": items}


@router.post("/finding-labels", status_code=201)
def post_finding_label(
    req: SubmitFindingLabelRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Submit a human finding label (append-only revision history)."""
    finding = db.get(Finding, req.finding_id)
    if finding is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "finding_not_found", "message": f"Finding {req.finding_id} not found"},
        )
    row = submit_finding_label(
        db,
        finding_id=req.finding_id,
        reviewer=req.reviewer,
        label=req.label,
        false_alarm_reason=req.false_alarm_reason,
        notes=req.notes,
        sampling_seed=req.sampling_seed,
        sample_id=req.sample_id,
    )
    db.commit()
    return {
        "id": row.id,
        "finding_id": row.finding_id,
        "reviewer": row.reviewer,
        "revision": row.revision,
        "label": row.label,
        "false_alarm_reason": row.false_alarm_reason,
        "notes": row.notes,
        "created_at": row.created_at.isoformat(),
    }


@router.get("/finding-labels/summary")
def get_finding_label_summary_endpoint(
    sample_id: str | None = None,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return finding-label progress; precision is null until actual human labels exist."""
    return compute_finding_label_summary(db, sample_id=sample_id)
