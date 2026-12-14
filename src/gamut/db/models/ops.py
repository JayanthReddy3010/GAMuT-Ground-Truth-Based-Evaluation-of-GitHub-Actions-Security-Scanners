"""Experiment, Job, and AiCall ORM models."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    and_,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import ColumnElement

from gamut.db.base import Base


class Experiment(Base):
    """Benchmark, interactive Lab, or upload experiment manifest."""

    __tablename__ = "experiment"
    __table_args__ = (
        UniqueConstraint("manifest_hash", name="uq_experiment_manifest_hash"),
        Index(
            "uq_experiment_promoted_from",
            "promoted_from_experiment_id",
            unique=True,
            postgresql_where=text("promoted_from_experiment_id IS NOT NULL"),
        ),
        CheckConstraint(
            "source IN ('benchmark', 'interactive', 'upload')", name="source"
        ),
        CheckConstraint(
            "source = 'benchmark' OR promoted_from_experiment_id IS NULL",
            name="promoted_only_benchmark",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    manifest: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    manifest_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    promoted_from_experiment_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("experiment.id", ondelete="RESTRICT"), nullable=True
    )
    promoted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    promotion_log: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


def part_a_benchmark_predicate() -> ColumnElement[bool]:
    """Match Part A benchmark experiments, excluding Part B (manifest.part == 'B')."""
    return and_(
        Experiment.source == "benchmark",
        Experiment.manifest["part"].astext.is_distinct_from("B"),
    )


class Job(Base):
    """PostgreSQL job queue row claimed via SELECT ... FOR UPDATE SKIP LOCKED."""

    __tablename__ = "job"
    __table_args__ = (
        CheckConstraint(
            "state IN ('queued', 'running', 'completed', 'failed', 'cancelled')",
            name="state",
        ),
        Index("ix_job_state_created", "state", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    experiment_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("experiment.id", ondelete="SET NULL"), nullable=True
    )
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    state: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="queued"
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    locked_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AiCall(Base):
    """Audit log of optional Part C AI-assisted analysis calls."""

    __tablename__ = "ai_call"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    purpose: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response: Mapped[str] = mapped_column(Text, nullable=False)
    number_check_result: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
