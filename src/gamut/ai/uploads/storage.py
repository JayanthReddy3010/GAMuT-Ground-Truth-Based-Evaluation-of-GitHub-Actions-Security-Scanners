"""Session-scoped upload storage, lifecycle, quota enforcement, and cleanup."""

from __future__ import annotations

import secrets
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from gamut.ai.embeddings import EmbeddingError, EmbeddingProvider, get_embedding_provider
from gamut.ai.uploads.config import UploadLimits, get_upload_limits
from gamut.ai.uploads.extraction import ExtractionResult, extract_document_chunks
from gamut.ai.uploads.validation import UploadValidationError, ValidatedUpload
from gamut.db.models.upload import AiUploadChunk, AiUploadItem, AiUploadSession


def _utcnow() -> datetime:
    return datetime.now(UTC)


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def generate_upload_uid() -> str:
    return f"upl_{secrets.token_hex(12)}"


def _session_dir(upload_root: Path, session_token: str) -> Path:
    root = upload_root.resolve()
    candidate = (root / session_token).resolve()
    if not candidate.is_relative_to(root) or candidate == root:
        raise UploadValidationError(
            "INVALID_SESSION_TOKEN", "Invalid upload session token.", status_code=400
        )
    return candidate


def cleanup_expired_sessions(
    db: Session,
    *,
    limits: UploadLimits | None = None,
) -> int:
    """Expire and purge any active upload sessions past their TTL."""
    cfg = limits or get_upload_limits()
    now = _utcnow()
    expired_sessions = list(
        db.scalars(
            select(AiUploadSession).where(
                AiUploadSession.status == "active",
                AiUploadSession.expires_at <= now,
            )
        ).all()
    )
    if not expired_sessions:
        return 0

    for sess in expired_sessions:
        _purge_session_disk(cfg.upload_root, sess.session_token)
        db.execute(delete(AiUploadChunk).where(AiUploadChunk.session_id == sess.id))
        items = list(
            db.scalars(
                select(AiUploadItem).where(
                    AiUploadItem.session_id == sess.id,
                    AiUploadItem.status.notin_(("deleted", "expired")),
                )
            ).all()
        )
        for item in items:
            item.status = "expired"
            item.deleted_at = now
            item.storage_relpath = None
        sess.status = "expired"
        sess.deleted_at = now
        sess.file_count = 0
        sess.total_bytes = 0
    db.flush()
    return len(expired_sessions)


def _purge_session_disk(upload_root: Path, session_token: str) -> None:
    try:
        sdir = _session_dir(upload_root, session_token)
    except UploadValidationError:
        return
    if sdir.exists():
        shutil.rmtree(sdir, ignore_errors=True)


def get_active_session(
    db: Session,
    session_token: str | None,
    *,
    limits: UploadLimits | None = None,
) -> AiUploadSession | None:
    """Return active non-expired session for token, or None."""
    cfg = limits or get_upload_limits()
    cleanup_expired_sessions(db, limits=cfg)
    if not session_token or not session_token.strip():
        return None
    token = session_token.strip()
    if len(token) > 64:
        return None
    return db.scalar(
        select(AiUploadSession).where(
            AiUploadSession.session_token == token,
            AiUploadSession.status == "active",
            AiUploadSession.expires_at > _utcnow(),
        )
    )


def create_or_get_session(
    db: Session,
    session_token: str | None = None,
    *,
    limits: UploadLimits | None = None,
) -> AiUploadSession:
    """Return existing active session for token, or create a new isolated session."""
    cfg = limits or get_upload_limits()
    existing = get_active_session(db, session_token, limits=cfg)
    if existing is not None:
        return existing

    now = _utcnow()
    sess = AiUploadSession(
        session_token=generate_session_token(),
        status="active",
        total_bytes=0,
        file_count=0,
        expires_at=now + timedelta(minutes=cfg.session_ttl_minutes),
    )
    db.add(sess)
    db.flush()
    return sess


def store_upload_in_session(
    db: Session,
    session: AiUploadSession,
    validated: ValidatedUpload,
    *,
    limits: UploadLimits | None = None,
    embedding_provider: EmbeddingProvider | None = None,
) -> tuple[AiUploadItem, ExtractionResult]:
    """Persist validated upload bytes to session temp storage and index extracted chunks."""
    cfg = limits or get_upload_limits()
    if session.status != "active":
        raise UploadValidationError(
            "SESSION_INACTIVE", "Upload session is no longer active.", status_code=410
        )
    if session.file_count + 1 > cfg.max_files_per_session:
        raise UploadValidationError(
            "SESSION_FILE_LIMIT_EXCEEDED",
            f"Session cannot exceed {cfg.max_files_per_session} files.",
            status_code=413,
        )
    if session.total_bytes + validated.size_bytes > cfg.max_session_bytes:
        raise UploadValidationError(
            "SESSION_BYTE_LIMIT_EXCEEDED",
            f"Session storage limit of {cfg.max_session_bytes} bytes exceeded.",
            status_code=413,
        )

    upload_uid = generate_upload_uid()
    sdir = _session_dir(cfg.upload_root, session.session_token)
    sdir.mkdir(parents=True, exist_ok=True)
    disk_name = f"{upload_uid}_{validated.display_name}"
    dest = (sdir / disk_name).resolve()
    if not dest.is_relative_to(sdir):
        raise UploadValidationError("INVALID_FILENAME", "Unsafe upload destination path.")
    dest.write_bytes(validated.raw_bytes)
    relpath = f"{session.session_token}/{disk_name}"

    meta = dict(validated.metadata)
    item = AiUploadItem(
        upload_uid=upload_uid,
        session_id=session.id,
        display_name=validated.display_name,
        media_kind=validated.media_kind,
        declared_mime=validated.declared_mime,
        detected_mime=validated.detected_mime,
        size_bytes=validated.size_bytes,
        sha256=validated.sha256,
        storage_relpath=relpath,
        status="processing",
        metadata_json=meta,
    )
    db.add(item)
    db.flush()

    extraction = extract_document_chunks(validated, limits=cfg)
    embeddings: list[list[float]] | None = None
    embed_model: str | None = None
    embed_dim: int | None = None
    if extraction.chunks:
        provider = (
            embedding_provider if embedding_provider is not None else get_embedding_provider()[0]
        )
        if provider is not None:
            try:
                embeddings = provider.embed_texts([c.content for c in extraction.chunks])
                cfg_obj = getattr(provider, "cfg", None)
                embed_model = (
                    getattr(provider, "model_name", None)
                    or getattr(cfg_obj, "model", None)
                    or getattr(provider, "model", None)
                )
                if embeddings and len(embeddings) == len(extraction.chunks):
                    embed_dim = len(embeddings[0])
                else:
                    embeddings = None
            except EmbeddingError:
                embeddings = None

    for idx, chunk in enumerate(extraction.chunks):
        vec = embeddings[idx] if embeddings is not None else None
        db.add(
            AiUploadChunk(
                chunk_uid=f"{upload_uid}:{chunk.chunk_index}",
                session_id=session.id,
                upload_id=item.id,
                chunk_index=chunk.chunk_index,
                location_label=chunk.location_label,
                content=chunk.content,
                content_hash=chunk.content_hash,
                embedding=vec,
                embedding_model=embed_model if vec is not None else None,
                embedding_dim=embed_dim if vec is not None else None,
                active=True,
            )
        )

    meta["chunk_count"] = len(extraction.chunks)
    meta["extracted_chars"] = extraction.extracted_chars
    if extraction.warning:
        meta["extraction_warning"] = extraction.warning
    item.metadata_json = meta
    item.status = "ready"

    session.file_count += 1
    session.total_bytes += validated.size_bytes
    db.flush()
    return item, extraction


def read_upload_bytes(
    item: AiUploadItem,
    *,
    limits: UploadLimits | None = None,
) -> bytes | None:
    """Read stored bytes for an active upload item, verifying path containment."""
    if item.status != "ready" or not item.storage_relpath:
        return None
    cfg = limits or get_upload_limits()
    root = cfg.upload_root.resolve()
    target = (root / item.storage_relpath).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return None
    return target.read_bytes()


def delete_upload_item(
    db: Session,
    session: AiUploadSession,
    upload_uid: str,
    *,
    limits: UploadLimits | None = None,
) -> bool:
    """Delete a single upload item (disk bytes, DB chunks, metadata) inside its owning session."""
    cfg = limits or get_upload_limits()
    item = db.scalar(
        select(AiUploadItem).where(
            AiUploadItem.session_id == session.id,
            AiUploadItem.upload_uid == upload_uid,
            AiUploadItem.status != "deleted",
        )
    )
    if item is None:
        return False

    if item.storage_relpath:
        root = cfg.upload_root.resolve()
        target = (root / item.storage_relpath).resolve()
        if target.is_relative_to(root) and target.is_file():
            target.unlink(missing_ok=True)

    db.execute(delete(AiUploadChunk).where(AiUploadChunk.upload_id == item.id))
    item.status = "deleted"
    item.deleted_at = _utcnow()
    item.storage_relpath = None

    session.file_count = max(0, session.file_count - 1)
    session.total_bytes = max(0, session.total_bytes - item.size_bytes)
    db.flush()
    return True


def delete_upload_session(
    db: Session,
    session: AiUploadSession,
    *,
    limits: UploadLimits | None = None,
) -> None:
    """Delete an entire upload session (all disk bytes, DB chunks, and item metadata)."""
    cfg = limits or get_upload_limits()
    now = _utcnow()
    _purge_session_disk(cfg.upload_root, session.session_token)
    db.execute(delete(AiUploadChunk).where(AiUploadChunk.session_id == session.id))
    items = list(
        db.scalars(
            select(AiUploadItem).where(
                AiUploadItem.session_id == session.id,
                AiUploadItem.status.notin_(("deleted", "expired")),
            )
        ).all()
    )
    for item in items:
        item.status = "deleted"
        item.deleted_at = now
        item.storage_relpath = None
    session.status = "deleted"
    session.deleted_at = now
    session.file_count = 0
    session.total_bytes = 0
    db.flush()
