"""Stage E session-scoped temporary upload ORM models."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from gamut.db.base import Base
from gamut.db.models.retrieval import PgVector


class AiUploadSession(Base):
    """Isolated temporary upload session bound to a browser session."""

    __tablename__ = "ai_upload_session"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'deleted', 'expired')", name="status"),
        Index("ix_ai_upload_session_expires", "status", "expires_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    session_token: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    total_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AiUploadItem(Base):
    """Single validated user-supplied file or image within an upload session."""

    __tablename__ = "ai_upload_item"
    __table_args__ = (
        CheckConstraint(
            "media_kind IN ('yaml', 'json', 'sarif', 'markdown', 'text', 'pdf', 'image')",
            name="media_kind",
        ),
        CheckConstraint(
            "status IN ('created', 'validated', 'processing', 'ready', "
            "'rejected', 'deleted', 'expired')",
            name="status",
        ),
        Index("ix_ai_upload_item_session_status", "session_id", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    upload_uid: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    session_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("ai_upload_session.id", ondelete="CASCADE"), nullable=False
    )
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    media_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    declared_mime: Mapped[str] = mapped_column(String(128), nullable=False)
    detected_mime: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_relpath: Mapped[str | None] = mapped_column(String(256), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="created")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AiUploadChunk(Base):
    """Session-isolated extracted chunk from an uploaded document."""

    __tablename__ = "ai_upload_chunk"
    __table_args__ = (
        Index("ix_ai_upload_chunk_tsv", "search_tsv", postgresql_using="gin"),
        Index("ix_ai_upload_chunk_session_active", "session_id", "active", "upload_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    chunk_uid: Mapped[str] = mapped_column(String(96), nullable=False, unique=True)
    session_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("ai_upload_session.id", ondelete="CASCADE"), nullable=False
    )
    upload_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("ai_upload_item.id", ondelete="CASCADE"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    location_label: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    search_tsv: Mapped[Any] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', coalesce(location_label, '')), 'A') || "
            "setweight(to_tsvector('english', coalesce(content, '')), 'C')",
            persisted=True,
        ),
        nullable=False,
    )
    embedding: Mapped[list[float] | None] = mapped_column(PgVector(), nullable=True)
    embedding_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    embedding_dim: Mapped[int | None] = mapped_column(Integer, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
