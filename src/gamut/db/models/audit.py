"""Audit and FindingLabel ORM models."""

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
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from gamut.db.base import Base


class Audit(Base):
    """Append-only human case audit submission and R3 adjudication."""

    __tablename__ = "audit"
    __table_args__ = (
        UniqueConstraint("case_id", "reviewer", "revision", name="uq_audit_case_rev"),
        CheckConstraint("revision >= 1", name="revision_positive"),
        CheckConstraint("realistic IN ('yes', 'no', 'unsure')", name="realistic"),
        CheckConstraint(
            "weakness_present IN ('yes', 'no', 'unsure')", name="weakness_present"
        ),
        CheckConstraint("twin_clean IN ('yes', 'no', 'unsure')", name="twin_clean"),
        CheckConstraint(
            "final_realistic IS NULL OR final_realistic IN ('yes', 'no', 'unsure')",
            name="final_realistic",
        ),
        CheckConstraint(
            "final_weakness_present IS NULL OR "
            "final_weakness_present IN ('yes', 'no', 'unsure')",
            name="final_weakness_present",
        ),
        CheckConstraint(
            "final_twin_clean IS NULL OR final_twin_clean IN ('yes', 'no', 'unsure')",
            name="final_twin_clean",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    case_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("case.id", ondelete="CASCADE"), nullable=False
    )
    reviewer: Mapped[str] = mapped_column(String(16), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    realistic: Mapped[str] = mapped_column(String(16), nullable=False)
    weakness_present: Mapped[str] = mapped_column(String(16), nullable=False)
    twin_clean: Mapped[str] = mapped_column(String(16), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_realistic: Mapped[str | None] = mapped_column(String(16), nullable=True)
    final_weakness_present: Mapped[str | None] = mapped_column(String(16), nullable=True)
    final_twin_clean: Mapped[str | None] = mapped_column(String(16), nullable=True)
    adjudicated_by: Mapped[str | None] = mapped_column(String(16), nullable=True)
    adjudicated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sampling_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class FindingLabel(Base):
    """Append-only Part B finding precision sample label and R3 adjudication."""

    __tablename__ = "finding_label"
    __table_args__ = (
        UniqueConstraint(
            "finding_id", "reviewer", "revision", name="uq_finding_label_rev"
        ),
        CheckConstraint("revision >= 1", name="revision_positive"),
        CheckConstraint(
            "label IN ('true_positive', 'false_alarm', 'unclear')", name="label"
        ),
        CheckConstraint(
            "final_label IS NULL OR "
            "final_label IN ('true_positive', 'false_alarm', 'unclear')",
            name="final_label",
        ),
        CheckConstraint(
            "false_alarm_reason IS NULL OR false_alarm_reason IN ("
            "'not_exploitable_in_context', 'informational_or_lint', "
            "'wrong_location', 'duplicate', 'other')",
            name="false_alarm_reason",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    finding_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("finding.id", ondelete="CASCADE"), nullable=False
    )
    reviewer: Mapped[str] = mapped_column(String(16), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    label: Mapped[str] = mapped_column(String(16), nullable=False)
    false_alarm_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    final_label: Mapped[str | None] = mapped_column(String(16), nullable=True)
    adjudicated_by: Mapped[str | None] = mapped_column(String(16), nullable=True)
    adjudicated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sampling_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    sample_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class FindingSampleItem(Base):
    """Persisted Part B finding-label sample queue item (§27.2)."""

    __tablename__ = "finding_sample_item"
    __table_args__ = (
        UniqueConstraint(
            "sample_id", "finding_id", name="uq_finding_sample_item_finding"
        ),
        Index("ix_finding_sample_item_sample_rank", "sample_id", "presentation_rank"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    sample_id: Mapped[str] = mapped_column(String(64), nullable=False)
    experiment_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("experiment.id", ondelete="CASCADE"), nullable=False
    )
    finding_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("finding.id", ondelete="CASCADE"), nullable=False
    )
    scanner_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("scanner.id", ondelete="RESTRICT"), nullable=False
    )
    weakness_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sampling_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    presentation_rank: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AiAdvisoryAssessment(Base):
    """Dedicated Part B AI-assisted advisory finding assessment (Decision 3, separate from finding_label)."""

    __tablename__ = "ai_advisory_assessment"
    __table_args__ = (
        UniqueConstraint(
            "finding_id",
            "prompt_version",
            "protocol_version",
            "provider",
            "model",
            name="uq_ai_advisory_finding_run",
        ),
        CheckConstraint(
            "advisory_label IN ('true_positive', 'false_alarm', 'unclear')",
            name="advisory_label",
        ),
        CheckConstraint(
            "review_status IN ('completed', 'failed')",
            name="review_status",
        ),
        Index("ix_ai_advisory_sample_id", "sample_id"),
        Index("ix_ai_advisory_workflow_id", "workflow_id"),
        Index("ix_ai_advisory_scanner_label", "scanner_id", "advisory_label"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    sample_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sampling_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    experiment_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("experiment.id", ondelete="CASCADE"), nullable=False
    )
    finding_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("finding.id", ondelete="CASCADE"), nullable=False
    )
    workflow_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("workflow.id", ondelete="CASCADE"), nullable=False
    )
    scanner_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("scanner.id", ondelete="RESTRICT"), nullable=False
    )
    weakness_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(128), nullable=False)
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    protocol_version: Mapped[str] = mapped_column(String(64), nullable=False)
    advisory_label: Mapped[str] = mapped_column(String(16), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_refs: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default="{}"
    )
    review_status: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="completed"
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    assessment_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
