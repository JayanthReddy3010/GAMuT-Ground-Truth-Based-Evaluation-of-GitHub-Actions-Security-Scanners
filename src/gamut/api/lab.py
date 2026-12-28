"""Phase 8 Interactive Lab endpoints: workflows list/detail/content and operator catalogue."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Integer, cast, exists, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from gamut.api.deps import get_db
from gamut.api.schemas import StructuredWorkflowFilter
from gamut.db.models.workflow import Case, Variant, Workflow
from gamut.mutate.registry import OPERATORS, discover_targets
from gamut.validate.schema import parse_safe_yaml

router = APIRouter(prefix="/api/v1", tags=["lab"])


def _workflow_triggers(wf: Workflow) -> list[str]:
    cats = wf.categories or {}
    triggers = cats.get("triggers")
    if isinstance(triggers, list):
        return [str(t) for t in triggers]
    elig = wf.eligibility or {}
    triggers = elig.get("triggers")
    if isinstance(triggers, list):
        return [str(t) for t in triggers]
    return []


def _workflow_job_count(wf: Workflow) -> int | None:
    cats = wf.categories or {}
    val = cats.get("job_count")
    if isinstance(val, int):
        return val
    elig = wf.eligibility or {}
    val = elig.get("job_count")
    return val if isinstance(val, int) else None


def _workflow_eligible_classes(wf: Workflow) -> list[str]:
    elig = wf.eligibility or {}
    classes = elig.get("classes") or elig.get("eligible_classes")
    if isinstance(classes, list):
        return [str(c) for c in classes]
    return []


def _workflow_size_bucket(job_count: int | None) -> str:
    if job_count is None:
        return "unknown"
    if job_count <= 1:
        return "small"
    if job_count <= 4:
        return "medium"
    return "large"


def _workflow_source_kind(wf: Workflow) -> str:
    if wf.part == "upload":
        return "upload"
    if wf.part == "synthetic" or (wf.source_repo or "").startswith("synthetic/"):
        return "synthetic"
    return "real"


@router.get("/workflows")
def list_workflows(
    db: Annotated[Session, Depends(get_db)],
    part: str | None = Query(default=None),
    q: str | None = Query(default=None),
    org: str | None = Query(default=None),
    repo: str | None = Query(default=None),
    trigger: str | None = Query(default=None),
    size: str | None = Query(default=None),
    weakness_class: str | None = Query(default=None, alias="class"),
    archetype: str | None = Query(default=None),
    source: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Server-side SQL-filtered and paginated workflow list across Part A, Part B, and uploads."""
    stmt = select(Workflow).where(Workflow.valid.is_(True))
    if part:
        stmt = stmt.where(Workflow.part == part)
    if org:
        stmt = stmt.where(Workflow.source_repo.ilike(f"{org}/%"))
    if repo:
        stmt = stmt.where(Workflow.source_repo.ilike(f"%{repo}%"))
    if q:
        stmt = stmt.where(Workflow.source_repo.ilike(f"%{q}%") | Workflow.path.ilike(f"%{q}%"))
    if archetype:
        stmt = stmt.where(Workflow.archetype == archetype)
    if source == "upload":
        stmt = stmt.where(Workflow.part == "upload")
    elif source == "synthetic":
        stmt = stmt.where(
            or_(Workflow.part == "synthetic", Workflow.source_repo.ilike("synthetic/%"))
        )
    elif source == "real":
        stmt = stmt.where(
            Workflow.part.notin_(["upload", "synthetic"]),
            or_(
                Workflow.source_repo.is_(None),
                ~Workflow.source_repo.ilike("synthetic/%"),
            ),
        )
    elif source is not None:
        return {"items": [], "total": 0, "limit": limit, "offset": offset}

    if trigger:
        trig_json = cast([trigger], JSONB)
        stmt = stmt.where(
            or_(
                Workflow.categories["triggers"].contains(trig_json),
                Workflow.eligibility["triggers"].contains(trig_json),
            )
        )

    if size:
        job_cnt_expr = cast(
            func.coalesce(
                Workflow.categories["job_count"].astext,
                Workflow.eligibility["job_count"].astext,
            ),
            Integer,
        )
        if size == "small":
            stmt = stmt.where(job_cnt_expr <= 1)
        elif size == "medium":
            stmt = stmt.where(job_cnt_expr.between(2, 4))
        elif size == "large":
            stmt = stmt.where(job_cnt_expr > 4)
        elif size == "unknown":
            stmt = stmt.where(job_cnt_expr.is_(None))
        else:
            return {"items": [], "total": 0, "limit": limit, "offset": offset}

    if weakness_class:
        cls_json = cast([weakness_class], JSONB)
        stmt = stmt.where(
            or_(
                Workflow.eligibility["classes"].contains(cls_json),
                Workflow.eligibility["eligible_classes"].contains(cls_json),
                exists(
                    select(1).where(
                        Case.workflow_id == Workflow.id,
                        Case.weakness_class == weakness_class,
                    )
                ),
            )
        )

    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(stmt.order_by(Workflow.id.asc()).limit(limit).offset(offset)).all()

    wf_ids = [w.id for w in rows]
    case_classes_by_wf: dict[int, set[str]] = {}
    if wf_ids:
        for wid, cls in db.execute(
            select(Case.workflow_id, Case.weakness_class).where(Case.workflow_id.in_(wf_ids))
        ).all():
            case_classes_by_wf.setdefault(wid, set()).add(cls)

    items = [
        {
            "id": w.id,
            "part": w.part,
            "source_repo": w.source_repo,
            "org": (w.source_repo or "").split("/")[0] if w.source_repo else None,
            "path": w.path,
            "licence": w.licence,
            "source_kind": _workflow_source_kind(w),
            "archetype": w.archetype,
            "triggers": _workflow_triggers(w),
            "job_count": _workflow_job_count(w),
            "size_bucket": _workflow_size_bucket(_workflow_job_count(w)),
            "eligible_classes": sorted(
                set(_workflow_eligible_classes(w)) | case_classes_by_wf.get(w.id, set())
            ),
            "expires_at": w.expires_at.isoformat() if w.expires_at else None,
        }
        for w in rows
    ]

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/workflows/filter")
def execute_structured_workflow_filter(
    flt: StructuredWorkflowFilter,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Execute a validated §23.3 StructuredWorkflowFilter via deterministic parameterized SQL."""
    stmt = select(Workflow).where(Workflow.valid.is_(True))
    if flt.part is not None:
        stmt = stmt.where(Workflow.part == flt.part)
    if flt.triggers_any:
        stmt = stmt.where(
            or_(
                *[
                    or_(
                        Workflow.categories["triggers"].contains(cast([t], JSONB)),
                        Workflow.eligibility["triggers"].contains(cast([t], JSONB)),
                    )
                    for t in flt.triggers_any
                ]
            )
        )
    if flt.classes_eligible_any:
        stmt = stmt.where(
            or_(
                *[
                    or_(
                        Workflow.eligibility["classes"].contains(cast([c], JSONB)),
                        Workflow.eligibility["eligible_classes"].contains(cast([c], JSONB)),
                        exists(
                            select(1).where(
                                Case.workflow_id == Workflow.id,
                                Case.weakness_class == c,
                            )
                        ),
                    )
                    for c in flt.classes_eligible_any
                ]
            )
        )
    if flt.archetypes_any:
        stmt = stmt.where(Workflow.archetype.in_(flt.archetypes_any))
    job_cnt_expr = cast(
        func.coalesce(
            Workflow.categories["job_count"].astext,
            Workflow.eligibility["job_count"].astext,
        ),
        Integer,
    )
    if flt.min_jobs is not None:
        stmt = stmt.where(job_cnt_expr >= flt.min_jobs)
    if flt.max_jobs is not None:
        stmt = stmt.where(job_cnt_expr <= flt.max_jobs)
    if flt.source_orgs_any:
        stmt = stmt.where(
            or_(*[Workflow.source_repo.ilike(f"{org}/%") for org in flt.source_orgs_any])
        )
    if flt.licence_in:
        stmt = stmt.where(Workflow.licence.in_(flt.licence_in))
    if flt.has_reusable_workflow is not None:
        rw_expr = func.coalesce(
            Workflow.categories["has_reusable_workflow"].astext,
            Workflow.eligibility["has_reusable_workflow"].astext,
            "false",
        )
        stmt = stmt.where(rw_expr == ("true" if flt.has_reusable_workflow else "false"))
    if flt.has_matrix is not None:
        mx_expr = func.coalesce(
            Workflow.categories["has_matrix"].astext,
            Workflow.eligibility["has_matrix"].astext,
            "false",
        )
        stmt = stmt.where(mx_expr == ("true" if flt.has_matrix else "false"))
    if flt.text:
        stmt = stmt.where(
            Workflow.source_repo.ilike(f"%{flt.text}%") | Workflow.path.ilike(f"%{flt.text}%")
        )

    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = db.scalars(stmt.order_by(Workflow.id.asc()).limit(flt.limit).offset(flt.offset)).all()
    wf_ids = [w.id for w in rows]
    case_classes_by_wf: dict[int, set[str]] = {}
    if wf_ids:
        for wid, cls in db.execute(
            select(Case.workflow_id, Case.weakness_class).where(Case.workflow_id.in_(wf_ids))
        ).all():
            case_classes_by_wf.setdefault(wid, set()).add(cls)
    items = [
        {
            "id": w.id,
            "part": w.part,
            "source_repo": w.source_repo,
            "org": (w.source_repo or "").split("/")[0] if w.source_repo else None,
            "path": w.path,
            "licence": w.licence,
            "source_kind": _workflow_source_kind(w),
            "archetype": w.archetype,
            "triggers": _workflow_triggers(w),
            "job_count": _workflow_job_count(w),
            "size_bucket": _workflow_size_bucket(_workflow_job_count(w)),
            "eligible_classes": sorted(
                set(_workflow_eligible_classes(w)) | case_classes_by_wf.get(w.id, set())
            ),
            "expires_at": w.expires_at.isoformat() if w.expires_at else None,
        }
        for w in rows
    ]
    return {
        "items": items,
        "total": total,
        "limit": flt.limit,
        "offset": flt.offset,
    }


@router.get("/workflows/{workflow_id}")
def get_workflow_detail(
    workflow_id: int, db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    """Return metadata and provenance for one workflow."""
    w = db.get(Workflow, workflow_id)
    if w is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "workflow_not_found",
                "message": f"Workflow {workflow_id} not found",
                "details": {"workflow_id": workflow_id},
            },
        )
    case_count = int(db.scalar(select(func.count(Case.id)).where(Case.workflow_id == w.id)) or 0)
    return {
        "id": w.id,
        "part": w.part,
        "source_repo": w.source_repo,
        "path": w.path,
        "commit_sha": w.commit_sha,
        "licence": w.licence,
        "file_hash": w.file_hash,
        "normalised_hash": w.normalised_hash,
        "valid": w.valid,
        "archetype": w.archetype,
        "triggers": _workflow_triggers(w),
        "job_count": _workflow_job_count(w),
        "eligible_classes": _workflow_eligible_classes(w),
        "case_count": case_count,
        "expires_at": w.expires_at.isoformat() if w.expires_at else None,
    }


@router.get("/workflows/{workflow_id}/content")
def get_workflow_content(
    workflow_id: int,
    db: Annotated[Session, Depends(get_db)],
    variant: Literal["original", "hardened"] = Query(default="original"),
) -> dict[str, Any]:
    """Return stored YAML text for a workflow's original or hardened variant."""
    w = db.get(Workflow, workflow_id)
    if w is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "workflow_not_found",
                "message": f"Workflow {workflow_id} not found",
                "details": {"workflow_id": workflow_id},
            },
        )
    var = db.scalars(
        select(Variant)
        .where(Variant.workflow_id == workflow_id, Variant.kind == variant)
        .order_by(Variant.id.asc())
        .limit(1)
    ).first()
    from gamut.config import resolve_storage_path

    resolved = resolve_storage_path(var.storage_path) if var is not None else None
    if var is None or resolved is None or not resolved.is_file():
        raise HTTPException(
            status_code=404,
            detail={
                "code": "variant_content_not_found",
                "message": f"Variant '{variant}' content not found for workflow {workflow_id}",
                "details": {"workflow_id": workflow_id, "variant": variant},
            },
        )
    return {
        "workflow_id": workflow_id,
        "variant": variant,
        "content_hash": var.content_hash,
        "content": resolved.read_text(encoding="utf-8"),
    }


@router.get("/operators")
def list_operators(
    db: Annotated[Session, Depends(get_db)],
    weakness_class: str | None = Query(default=None, alias="class"),
    workflow_id: int | None = Query(default=None),
) -> dict[str, Any]:
    """Return frozen 14-operator catalogue, optionally annotated with eligibility for a workflow."""
    wf_yaml: str | None = None
    if workflow_id is not None:
        w = db.get(Workflow, workflow_id)
        if w is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "workflow_not_found",
                    "message": f"Workflow {workflow_id} not found",
                    "details": {"workflow_id": workflow_id},
                },
            )
        var = db.scalars(
            select(Variant)
            .where(Variant.workflow_id == workflow_id, Variant.kind == "original")
            .order_by(Variant.id.asc())
            .limit(1)
        ).first()
        if var is not None:
            from gamut.config import resolve_storage_path

            vp = resolve_storage_path(var.storage_path)
            if vp.is_file():
                txt = vp.read_text(encoding="utf-8")
                _, pr = parse_safe_yaml(txt)
                if pr.passed:
                    wf_yaml = txt

    items: list[dict[str, Any]] = []
    for op_id in sorted(OPERATORS.keys()):
        spec = OPERATORS[op_id]
        if weakness_class and spec.weakness_class != weakness_class:
            continue
        entry: dict[str, Any] = {
            "operator_id": spec.operator_id,
            "weakness_class": spec.weakness_class,
            "name": spec.name,
            "description": spec.description,
            "twin_description": spec.twin_description,
            "status": spec.status,
        }
        if wf_yaml is not None:
            cands = discover_targets(wf_yaml, op_id)
            entry["eligible_target_count"] = len(cands)
            entry["eligible"] = len(cands) > 0
            entry["ineligible_reason"] = (
                None
                if len(cands) > 0
                else (
                    f"No eligible targets on workflow #{workflow_id} for "
                    f"{spec.operator_id} ({spec.description})"
                )
            )
        items.append(entry)

    return {"items": items, "total": len(items)}
