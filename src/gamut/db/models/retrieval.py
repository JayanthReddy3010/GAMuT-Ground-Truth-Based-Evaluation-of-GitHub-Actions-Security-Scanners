"""Stage D retrieval chunk ORM model with PostgreSQL FTS (tsvector) and pgvector."""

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
from sqlalchemy.types import UserDefinedType

from gamut.db.base import Base


class PgVector(UserDefinedType):
    """Lightweight SQLAlchemy UserDefinedType for pgvector `vector` columns."""

    cache_ok = True

    def __init__(self, dimensions: int | None = None) -> None:
        self.dimensions = dimensions

    def get_col_spec(self, **kw: Any) -> str:
        if self.dimensions is not None:
            return f"vector({self.dimensions})"
        return "vector"

    def bind_processor(self, dialect: Any):
        def process(value: list[float] | str | None) -> str | None:
            if value is None:
                return None
            if isinstance(value, str):
                return value
            return "[" + ",".join(f"{float(v):.8f}" for v in value) + "]"

        return process

    def result_processor(self, dialect: Any, coltype: Any):
        def process(value: str | list[float] | None) -> list[float] | None:
            if value is None:
                return None
            if isinstance(value, list):
                return [float(v) for v in value]
            text_val = str(value).strip()
            if text_val.startswith("[") and text_val.endswith("]"):
                inner = text_val[1:-1].strip()
                if not inner:
                    return []
                return [float(x) for x in inner.split(",")]
            return None

        return process


class AiRetrievalChunk(Base):
    """Indexed documentation and approved structured evidence chunks for Stage D RAG."""

    __tablename__ = "ai_retrieval_chunk"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('documentation', 'feature_registry', 'workflow_summary', "
            "'case_summary', 'finding_summary', 'scanner_capability')",
            name="source_type",
        ),
        CheckConstraint(
            "provenance IN ('documentation', 'app_feature', 'part_a_benchmark', "
            "'part_b_corpus', 'interactive_lab')",
            name="provenance",
        ),
        Index("ix_ai_retrieval_chunk_tsv", "search_tsv", postgresql_using="gin"),
        Index(
            "ix_ai_retrieval_chunk_active_prov",
            "active",
            "provenance",
            "experiment_id",
        ),
        Index("ix_ai_retrieval_chunk_source", "source_type", "source_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    chunk_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[str] = mapped_column(String(256), nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    section_path: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    provenance: Mapped[str] = mapped_column(
        String(32), nullable=False, default="documentation"
    )
    part: Mapped[str | None] = mapped_column(String(16), nullable=True)
    experiment_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("experiment.id", ondelete="CASCADE"), nullable=True
    )
    workflow_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("workflow.id", ondelete="CASCADE"), nullable=True
    )
    case_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("case.id", ondelete="CASCADE"), nullable=True
    )
    finding_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("finding.id", ondelete="CASCADE"), nullable=True
    )
    scanner_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("scanner.id", ondelete="CASCADE"), nullable=True
    )
    route: Mapped[str | None] = mapped_column(String(256), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    search_tsv: Mapped[Any] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', coalesce(title, '')), 'A') || "
            "setweight(to_tsvector('english', coalesce(section_path, '')), 'B') || "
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
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
