"""Execution, Finding, and Match ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gamut.db.base import Base

EXECUTION_STATUSES = (
    "('completed_with_findings', 'completed_zero_findings', "
    "'unsupported', 'skipped', 'failed', 'timed_out', 'incomplete')"
)
MATCH_OUTCOMES = (
    "('correct_detection', 'wrong_location', 'related_non_matching', "
    "'missed', 'spurious_on_twin', 'unsupported', 'failed_or_timed_out')"
)


class Execution(Base):
    """Single scanner execution attempt against a variant within an experiment."""

    __tablename__ = "execution"
    __table_args__ = (
        UniqueConstraint("id", "scanner_id", name="uq_execution_id_scanner_id"),
        UniqueConstraint(
            "id", "experiment_id", "scanner_id", name="uq_execution_id_exp_scanner"
        ),
        UniqueConstraint(
            "experiment_id",
            "scanner_id",
            "variant_id",
            "attempt_number",
            name="uq_execution_attempt",
        ),
        Index(
            "uq_execution_canonical",
            "experiment_id",
            "scanner_id",
            "variant_id",
            unique=True,
            postgresql_where=text("is_canonical = true"),
        ),
        CheckConstraint("attempt_number >= 1", name="attempt_positive"),
        CheckConstraint(f"status IN {EXECUTION_STATUSES}", name="status"),
        CheckConstraint(
            "runtime_ms >= 0 AND files_analysed >= 0", name="non_negative_counts"
        ),
        CheckConstraint(
            "(status NOT IN ('completed_with_findings', 'completed_zero_findings')) "
            "OR (raw_output_hash IS NOT NULL)",
            name="raw_output_required_on_completed",
        ),
        Index("ix_execution_scanner_status", "scanner_id", "status"),
        Index("ix_execution_cache", "scanner_id", "input_hash", "config_hash"),
        Index("ix_execution_batch_id", "batch_id"),
        Index("ix_execution_experiment_id", "experiment_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    experiment_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("experiment.id", ondelete="CASCADE"), nullable=False
    )
    scanner_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("scanner.id", ondelete="RESTRICT"), nullable=False
    )
    variant_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("variant.id", ondelete="CASCADE"), nullable=False
    )
    attempt_number: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="1"
    )
    is_canonical: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    worker_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    batch_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    batch_raw_output_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    exit_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    runtime_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    files_analysed: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    raw_output_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    findings: Mapped[list[Finding]] = relationship(back_populates="execution")


class Finding(Base):
    """Normalized scanner finding belonging to an execution."""

    __tablename__ = "finding"
    __table_args__ = (
        ForeignKeyConstraint(
            ["execution_id", "scanner_id"],
            ["execution.id", "execution.scanner_id"],
            name="fk_finding_execution_scanner",
            ondelete="CASCADE",
        ),
        UniqueConstraint("id", "scanner_id", name="uq_finding_id_scanner_id"),
        UniqueConstraint(
            "id", "execution_id", "scanner_id", name="uq_finding_id_exec_scanner"
        ),
        CheckConstraint(
            "(line_start IS NULL AND line_end IS NULL) OR "
            "(line_start IS NOT NULL AND line_end IS NOT NULL AND line_start <= line_end)",
            name="line_range",
        ),
        Index("ix_finding_execution_id", "execution_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    execution_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    scanner_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    rule_id: Mapped[str] = mapped_column(String(128), nullable=False)
    mapped_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    file: Mapped[str] = mapped_column(Text, nullable=False)
    line_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    line_end: Mapped[int | None] = mapped_column(Integer, nullable=True)
    severity: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confidence: Mapped[str | None] = mapped_column(String(32), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    raw: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    execution: Mapped[Execution] = relationship(back_populates="findings")


class Match(Base):
    """Three-way differential detection outcome for a (experiment, case, scanner, tolerance)."""

    __tablename__ = "match"
    __table_args__ = (
        UniqueConstraint(
            "experiment_id",
            "case_id",
            "scanner_id",
            "tolerance_used",
            name="uq_match_exp_case_scanner_tol",
        ),
        CheckConstraint(f"outcome IN {MATCH_OUTCOMES}", name="outcome"),
        CheckConstraint(
            "tolerance_used IN ('overlap', 'lines_2', 'lines_5', 'whole_step')",
            name="tolerance",
        ),
        CheckConstraint(
            "("
            "  outcome = 'correct_detection' AND "
            "  mutant_execution_id IS NOT NULL AND hardened_execution_id IS NOT NULL AND "
            "  twin_execution_id IS NOT NULL AND matched_finding_id IS NOT NULL AND "
            "  hardened_matching_finding_id IS NULL AND twin_matching_finding_id IS NULL"
            ") OR ("
            "  outcome = 'spurious_on_twin' AND "
            "  mutant_execution_id IS NOT NULL AND hardened_execution_id IS NOT NULL AND "
            "  twin_execution_id IS NOT NULL AND hardened_matching_finding_id IS NULL AND "
            "  twin_matching_finding_id IS NOT NULL"
            ") OR ("
            "  outcome IN ('wrong_location', 'related_non_matching') AND "
            "  mutant_execution_id IS NOT NULL AND hardened_execution_id IS NOT NULL AND "
            "  twin_execution_id IS NOT NULL AND matched_finding_id IS NOT NULL AND "
            "  hardened_matching_finding_id IS NULL AND twin_matching_finding_id IS NULL"
            ") OR ("
            "  outcome = 'missed' AND "
            "  mutant_execution_id IS NOT NULL AND hardened_execution_id IS NOT NULL AND "
            "  twin_execution_id IS NOT NULL"
            ") OR ("
            "  outcome IN ('unsupported', 'failed_or_timed_out') AND "
            "  matched_finding_id IS NULL AND hardened_matching_finding_id IS NULL AND "
            "  twin_matching_finding_id IS NULL"
            ")",
            name="evidence_shape",
        ),
        ForeignKeyConstraint(
            ["mutant_execution_id", "experiment_id", "scanner_id"],
            ["execution.id", "execution.experiment_id", "execution.scanner_id"],
            name="fk_match_mutant_exec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["hardened_execution_id", "experiment_id", "scanner_id"],
            ["execution.id", "execution.experiment_id", "execution.scanner_id"],
            name="fk_match_hardened_exec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["twin_execution_id", "experiment_id", "scanner_id"],
            ["execution.id", "execution.experiment_id", "execution.scanner_id"],
            name="fk_match_twin_exec",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["matched_finding_id", "mutant_execution_id", "scanner_id"],
            ["finding.id", "finding.execution_id", "finding.scanner_id"],
            name="fk_match_mutant_finding",
            ondelete="NO ACTION",
            deferrable=True,
            initially="DEFERRED",
        ),
        ForeignKeyConstraint(
            ["hardened_matching_finding_id", "hardened_execution_id", "scanner_id"],
            ["finding.id", "finding.execution_id", "finding.scanner_id"],
            name="fk_match_hardened_finding",
            ondelete="NO ACTION",
            deferrable=True,
            initially="DEFERRED",
        ),
        ForeignKeyConstraint(
            ["twin_matching_finding_id", "twin_execution_id", "scanner_id"],
            ["finding.id", "finding.execution_id", "finding.scanner_id"],
            name="fk_match_twin_finding",
            ondelete="NO ACTION",
            deferrable=True,
            initially="DEFERRED",
        ),
        Index("ix_match_case_scanner", "case_id", "scanner_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    experiment_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("experiment.id", ondelete="CASCADE"), nullable=False
    )
    case_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("case.id", ondelete="CASCADE"), nullable=False
    )
    scanner_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("scanner.id", ondelete="RESTRICT"), nullable=False
    )
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    tolerance_used: Mapped[str] = mapped_column(String(16), nullable=False)
    mutant_execution_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    hardened_execution_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    twin_execution_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    matched_finding_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    hardened_matching_finding_id: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
    twin_matching_finding_id: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True
    )
