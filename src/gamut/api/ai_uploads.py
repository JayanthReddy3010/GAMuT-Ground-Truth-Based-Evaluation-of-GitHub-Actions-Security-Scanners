"""Stage E session-scoped temporary upload API endpoints."""

from __future__ import annotations

import json
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.ai.service import get_ai_config, is_external_provider
from gamut.ai.uploads.config import get_upload_limits
from gamut.ai.uploads.storage import (
    create_or_get_session,
    delete_upload_item,
    delete_upload_session,
    get_active_session,
    store_upload_in_session,
)
from gamut.ai.uploads.validation import UploadValidationError, validate_upload_bytes
from gamut.api.deps import get_db
from gamut.db.models.upload import AiUploadItem

router = APIRouter(prefix="/api/v1/ai/uploads", tags=["ai-uploads"])


class UploadSessionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_token: str | None = Field(default=None, max_length=64)


class UploadItemOut(BaseModel):
    upload_uid: str
    display_name: str
    media_kind: str
    declared_mime: str
    detected_mime: str
    size_bytes: int
    sha256: str
    status: str
    metadata: dict[str, Any]
    created_at: str


class UploadSessionOut(BaseModel):
    session_token: str
    status: str
    total_bytes: int
    file_count: int
    expires_at: str
    external_provider_configured: bool
    external_consent_required: bool
    limits: dict[str, int]
    items: list[UploadItemOut] = []


def _serialize_item(item: AiUploadItem) -> UploadItemOut:
    return UploadItemOut(
        upload_uid=item.upload_uid,
        display_name=item.display_name,
        media_kind=item.media_kind,
        declared_mime=item.declared_mime,
        detected_mime=item.detected_mime,
        size_bytes=item.size_bytes,
        sha256=item.sha256,
        status=item.status,
        metadata=dict(item.metadata_json or {}),
        created_at=item.created_at.isoformat(),
    )


def _list_session_items(db: Session, session_id: int) -> list[UploadItemOut]:
    items = list(
        db.scalars(
            select(AiUploadItem)
            .where(AiUploadItem.session_id == session_id, AiUploadItem.status == "ready")
            .order_by(AiUploadItem.id.asc())
        ).all()
    )
    return [_serialize_item(it) for it in items]


def _resolve_token(header_token: str | None, param_token: str | None) -> str | None:
    return (header_token or param_token or "").strip() or None


@router.post("/sessions", response_model=UploadSessionOut)
def create_upload_session(
    db: Annotated[Session, Depends(get_db)],
    payload: UploadSessionCreateRequest | None = None,
) -> UploadSessionOut:
    """Create or resume an isolated temporary upload session."""
    limits = get_upload_limits()
    token = payload.session_token if payload else None
    sess = create_or_get_session(db, token, limits=limits)
    db.commit()
    db.refresh(sess)
    ai_cfg = get_ai_config()
    ext_required = is_external_provider(ai_cfg)
    return UploadSessionOut(
        session_token=sess.session_token,
        status=sess.status,
        total_bytes=sess.total_bytes,
        file_count=sess.file_count,
        expires_at=sess.expires_at.isoformat(),
        external_provider_configured=ext_required,
        external_consent_required=ext_required,
        limits={
            "max_file_bytes": limits.max_file_bytes,
            "max_session_bytes": limits.max_session_bytes,
            "max_files_per_session": limits.max_files_per_session,
            "max_pdf_pages": limits.max_pdf_pages,
            "max_image_pixels": limits.max_image_pixels,
            "session_ttl_minutes": limits.session_ttl_minutes,
        },
        items=_list_session_items(db, sess.id),
    )


@router.get("", response_model=UploadSessionOut)
def list_uploads(
    db: Annotated[Session, Depends(get_db)],
    x_upload_session_token: Annotated[str | None, Header()] = None,
    session_token: Annotated[str | None, Query()] = None,
) -> UploadSessionOut:
    """List ready uploads in the active session."""
    limits = get_upload_limits()
    token = _resolve_token(x_upload_session_token, session_token)
    sess = get_active_session(db, token, limits=limits)
    if sess is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "UPLOAD_SESSION_NOT_FOUND",
                "message": "Upload session not found or expired.",
            },
        )
    ai_cfg = get_ai_config()
    ext_required = is_external_provider(ai_cfg)
    return UploadSessionOut(
        session_token=sess.session_token,
        status=sess.status,
        total_bytes=sess.total_bytes,
        file_count=sess.file_count,
        expires_at=sess.expires_at.isoformat(),
        external_provider_configured=ext_required,
        external_consent_required=ext_required,
        limits={
            "max_file_bytes": limits.max_file_bytes,
            "max_session_bytes": limits.max_session_bytes,
            "max_files_per_session": limits.max_files_per_session,
            "max_pdf_pages": limits.max_pdf_pages,
            "max_image_pixels": limits.max_image_pixels,
            "session_ttl_minutes": limits.session_ttl_minutes,
        },
        items=_list_session_items(db, sess.id),
    )


@router.post("", response_model=UploadItemOut)
async def upload_file(
    file: Annotated[UploadFile, File(...)],
    db: Annotated[Session, Depends(get_db)],
    session_token: Annotated[str | None, Form()] = None,
    x_upload_session_token: Annotated[str | None, Header()] = None,
) -> UploadItemOut:
    """Validate, store, and index a file or image into the active upload session."""
    limits = get_upload_limits()
    token = _resolve_token(x_upload_session_token, session_token)
    sess = get_active_session(db, token, limits=limits)
    if sess is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "UPLOAD_SESSION_NOT_FOUND",
                "message": "Upload session not found or expired.",
            },
        )

    raw = await file.read(limits.max_file_bytes + 1)
    if len(raw) > limits.max_file_bytes:
        raise HTTPException(
            status_code=413,
            detail={
                "code": "FILE_TOO_LARGE",
                "message": f"File exceeds maximum allowed size of {limits.max_file_bytes} bytes.",
            },
        )

    try:
        validated = validate_upload_bytes(
            filename=file.filename,
            declared_mime=file.content_type,
            data=raw,
            limits=limits,
        )
        item, _extraction = store_upload_in_session(db, sess, validated, limits=limits)
        db.commit()
        db.refresh(item)
    except UploadValidationError as exc:
        db.rollback()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    return _serialize_item(item)


@router.delete("/sessions/current")
def delete_current_session(
    db: Annotated[Session, Depends(get_db)],
    x_upload_session_token: Annotated[str | None, Header()] = None,
    session_token: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    """Delete the entire active upload session and purge all stored bytes and chunks."""
    limits = get_upload_limits()
    token = _resolve_token(x_upload_session_token, session_token)
    sess = get_active_session(db, token, limits=limits)
    if sess is None:
        return {"deleted": False, "status": "not_found"}
    delete_upload_session(db, sess, limits=limits)
    db.commit()
    return {"deleted": True, "status": "deleted"}


@router.post("/sessions/expire")
async def expire_session_beacon(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    x_upload_session_token: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Best-effort session cleanup endpoint for browser pagehide/beforeunload sendBeacon."""
    limits = get_upload_limits()
    token = (x_upload_session_token or "").strip() or None
    if token is None:
        try:
            body = await request.body()
            if body:
                parsed = json.loads(body.decode("utf-8"))
                if isinstance(parsed, dict) and isinstance(parsed.get("session_token"), str):
                    token = parsed["session_token"].strip() or None
        except Exception:
            token = None
    sess = get_active_session(db, token, limits=limits)
    if sess is None:
        return {"deleted": False, "status": "not_found"}
    delete_upload_session(db, sess, limits=limits)
    db.commit()
    return {"deleted": True, "status": "deleted"}


@router.delete("/{upload_uid}")
def delete_single_upload(
    upload_uid: str,
    db: Annotated[Session, Depends(get_db)],
    x_upload_session_token: Annotated[str | None, Header()] = None,
    session_token: Annotated[str | None, Query()] = None,
) -> dict[str, Any]:
    """Delete one upload item from its owning session."""
    limits = get_upload_limits()
    token = _resolve_token(x_upload_session_token, session_token)
    sess = get_active_session(db, token, limits=limits)
    if sess is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "UPLOAD_SESSION_NOT_FOUND",
                "message": "Upload session not found or expired.",
            },
        )
    deleted = delete_upload_item(db, sess, upload_uid, limits=limits)
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "UPLOAD_NOT_FOUND",
                "message": "Upload item not found in this session.",
            },
        )
    db.commit()
    return {"deleted": True, "upload_uid": upload_uid}
