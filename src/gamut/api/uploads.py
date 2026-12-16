"""Phase 8 Secure Workflow Upload Sandbox endpoints (§8.5, §16, §23.2)."""

from __future__ import annotations

import logging
import re
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from gamut.api.deps import get_db
from gamut.config import PROJECT_ROOT
from gamut.db.models.workflow import Variant, Workflow
from gamut.part_a.provenance import normalized_yaml_hash, raw_yaml_hash
from gamut.validate.schema import (
    MAX_WORKFLOW_BYTES,
    parse_safe_yaml,
    validate_github_workflow_schema,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["uploads"])

UPLOAD_ROOT = PROJECT_ROOT / "data" / "uploads"
DEFAULT_UPLOAD_TTL_HOURS = 24
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9_.-]+")


def _safe_workflow_filename(raw_name: str | None) -> str:
    base = Path(raw_name or "workflow.yml").name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned:
        cleaned = "workflow.yml"
    if not (cleaned.endswith(".yml") or cleaned.endswith(".yaml")):
        cleaned = f"{cleaned}.yml"
    return cleaned[:96]


def _extract_upload_metadata(doc: dict[str, Any]) -> tuple[list[str], int]:
    raw_on = doc.get("on")
    triggers: list[str] = []
    if isinstance(raw_on, str):
        triggers = [raw_on]
    elif isinstance(raw_on, list):
        triggers = [str(x) for x in raw_on]
    elif isinstance(raw_on, dict):
        triggers = [str(k) for k in raw_on.keys()]
    jobs = doc.get("jobs")
    job_count = len(jobs) if isinstance(jobs, dict) else 0
    return triggers, job_count


@router.post("/uploads", status_code=status.HTTP_201_CREATED)
async def create_upload(
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File()],
    ttl_hours: int = Query(default=DEFAULT_UPLOAD_TTL_HOURS, ge=1, le=168),
) -> dict[str, Any]:
    """Validate and store a user-uploaded GitHub Actions workflow under §8.5 sandbox rules."""
    # Read bounded bytes (+1 to detect > MAX_WORKFLOW_BYTES without unbounded memory).
    raw_bytes = await file.read(MAX_WORKFLOW_BYTES + 1)
    if len(raw_bytes) > MAX_WORKFLOW_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={
                "code": "upload_too_large",
                "message": (
                    f"Uploaded file exceeds maximum allowed size of {MAX_WORKFLOW_BYTES} bytes"
                ),
                "details": {"max_bytes": MAX_WORKFLOW_BYTES},
            },
        )

    try:
        yaml_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_utf8",
                "message": "Uploaded file must be valid UTF-8 text",
                "details": {},
            },
        ) from exc

    # Never log uploaded YAML contents; log only opaque metadata if needed.
    doc, parse_res = parse_safe_yaml(yaml_text)
    if not parse_res.passed or doc is None:
        raise HTTPException(
            status_code=400,
            detail={
                "code": parse_res.reason,
                "message": f"Safe YAML validation failed: {parse_res.reason}",
                "details": {"errors": list(parse_res.errors)},
            },
        )

    schema_res = validate_github_workflow_schema(yaml_text)
    if not schema_res.passed:
        raise HTTPException(
            status_code=422,
            detail={
                "code": schema_res.reason,
                "message": f"GitHub Actions workflow schema validation failed: {schema_res.reason}",
                "details": {"errors": list(schema_res.errors)},
            },
        )

    safe_name = _safe_workflow_filename(file.filename)
    triggers, job_count = _extract_upload_metadata(doc)
    now = datetime.now(UTC)
    expires_at = now + timedelta(hours=ttl_hours)

    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    disk_name = f"{uuid.uuid4().hex}_{safe_name}"
    disk_path = UPLOAD_ROOT / disk_name
    disk_path.write_text(yaml_text, encoding="utf-8")

    wf = Workflow(
        part="upload",
        source_repo="user/upload",
        path=f".github/workflows/{safe_name}",
        commit_sha=None,
        licence=None,
        file_hash=raw_yaml_hash(yaml_text),
        normalised_hash=normalized_yaml_hash(yaml_text),
        valid=True,
        eligibility={"triggers": triggers, "job_count": job_count},
        categories={"triggers": triggers, "job_count": job_count},
        archetype="user_upload",
        dataset_id="user_upload",
        import_method="api_upload",
        collection_date=now,
        expires_at=expires_at,
    )
    db.add(wf)
    db.flush()

    var = Variant(
        workflow_id=wf.id,
        kind="original",
        content_hash=raw_yaml_hash(yaml_text),
        storage_path=str(disk_path),
    )
    db.add(var)
    db.commit()

    logger.info("Stored upload workflow_id=%s expires_at=%s", wf.id, expires_at.isoformat())
    return {
        "upload_id": wf.id,
        "variant_id": var.id,
        "filename": safe_name,
        "path": wf.path,
        "file_hash": wf.file_hash,
        "status": "uploaded",
        "valid": True,
        "triggers": triggers,
        "job_count": job_count,
        "expires_at": expires_at.isoformat(),
        "ground_truth_status": "native_scanner_findings_no_ground_truth",
        "warning": (
            "Do not upload real secrets or tokens. Results are native scanner findings "
            "with no ground truth and never enter Part A or Part B benchmark metrics."
        ),
    }


@router.delete("/uploads/{upload_id}")
def delete_upload(upload_id: int, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """Delete an uploaded workflow and its stored file without affecting benchmark records."""
    wf = db.get(Workflow, upload_id)
    if wf is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "upload_not_found",
                "message": f"Upload {upload_id} not found",
                "details": {"upload_id": upload_id},
            },
        )
    if wf.part != "upload":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "not_an_upload_workflow",
                "message": f"Workflow {upload_id} is not a user upload and cannot be deleted",
                "details": {"upload_id": upload_id, "part": wf.part},
            },
        )

    variants = db.scalars(select(Variant).where(Variant.workflow_id == wf.id)).all()
    resolved_root = UPLOAD_ROOT.resolve()
    for v in variants:
        try:
            p = Path(v.storage_path).resolve()
            if p.is_file() and (resolved_root in p.parents):
                p.unlink()
        except OSError:
            pass

    db.execute(text("SELECT public.gamut_delete_upload_workflow(:wid)"), {"wid": wf.id})
    db.commit()
    return {"deleted": True, "upload_id": upload_id}


@router.post("/uploads/cleanup")
def cleanup_expired_uploads(db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """Delete expired user uploads (expires_at < now) per short retention policy (§8.5)."""
    now = datetime.now(UTC)
    expired = db.scalars(
        select(Workflow).where(
            Workflow.part == "upload",
            Workflow.expires_at.is_not(None),
            Workflow.expires_at < now,
        )
    ).all()
    resolved_root = UPLOAD_ROOT.resolve()
    deleted_ids: list[int] = []
    for wf in expired:
        variants = db.scalars(select(Variant).where(Variant.workflow_id == wf.id)).all()
        for v in variants:
            try:
                p = Path(v.storage_path).resolve()
                if p.is_file() and (resolved_root in p.parents):
                    p.unlink()
            except OSError:
                pass
        deleted_ids.append(wf.id)
        db.execute(text("SELECT public.gamut_delete_upload_workflow(:wid)"), {"wid": wf.id})
    db.commit()
    return {"deleted_count": len(deleted_ids), "deleted_upload_ids": deleted_ids}
