"""Workflow, Variant, and Case ORM models."""

from __future__ import annotations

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
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gamut.db.base import Base


class Workflow(Base):
    """Source or uploaded GitHub Actions workflow record."""

    __tablename__ = "workflow"
    __table_args__ = (
        CheckConstraint("part IN ('A', 'B', 'upload', 'synthetic')", name="part"),
        Index("ix_workflow_part_valid", "part", "valid"),
        Index("ix_workflow_duplicate_of", "duplicate_of_workflow_id"),
        Index("ix_workflow_part_source_repo", "part", "source_repo"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    part: Mapped[str] = mapped_column(String(16), nullable=False)
    source_repo: Mapped[str | None] = mapped_column(Text, nullable=True)
    path: Mapped[str | None] = mapped_column(Text, nullable=True)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    licence: Mapped[str | None] = mapped_column(String(64), nullable=True)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    normalised_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    valid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    eligibility: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default="{}"
    )
    categories: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default="{}"
    )
    archetype: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dataset_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    import_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    collection_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    has_unresolved_local_refs: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    duplicate_of_workflow_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("workflow.id", ondelete="SET NULL"), nullable=True
    )

    variants: Mapped[list[Variant]] = relationship(back_populates="workflow")
    cases: Mapped[list[Case]] = relationship(back_populates="workflow")


class Variant(Base):
    """Workflow variant (original, hardened, mutant, or twin)."""

    __tablename__ = "variant"
    __table_args__ = (
        UniqueConstraint("workflow_id", "id", name="uq_variant_workflow_id_id"),
        CheckConstraint(
            "kind IN ('original', 'hardened', 'mutant', 'twin')", name="kind"
        ),
        ForeignKeyConstraint(
            ["workflow_id", "parent_id"],
            ["variant.workflow_id", "variant.id"],
            name="fk_variant_same_workflow_parent",
            ondelete="NO ACTION",
            deferrable=True,
            initially="DEFERRED",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    workflow_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("workflow.id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    bundle_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    storage_path: Mapped[str] = mapped_column(Text, nullable=False)

    workflow: Mapped[Workflow] = relationship(back_populates="variants")
    parent: Mapped[Variant | None] = relationship(
        remote_side=[workflow_id, id],
        foreign_keys=[workflow_id, parent_id],
        overlaps="variants,workflow",
    )


class Case(Base):
    """Part A / Lab ground-truth mutation case linking hardened, mutant, and twin."""

    __tablename__ = "case"
    __table_args__ = (
        CheckConstraint("line_start <= line_end", name="line_range"),
        ForeignKeyConstraint(
            ["workflow_id", "hardened_variant_id"],
            ["variant.workflow_id", "variant.id"],
            name="fk_case_hardened_variant",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workflow_id", "mutant_variant_id"],
            ["variant.workflow_id", "variant.id"],
            name="fk_case_mutant_variant",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workflow_id", "twin_variant_id"],
            ["variant.workflow_id", "variant.id"],
            name="fk_case_twin_variant",
            ondelete="CASCADE",
        ),
        Index("ix_case_workflow_id", "workflow_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    workflow_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("workflow.id", ondelete="CASCADE"), nullable=False
    )
    weakness_class: Mapped[str] = mapped_column("class", String(64), nullable=False)
    operator_id: Mapped[str] = mapped_column(String(32), nullable=False)
    target_path: Mapped[str] = mapped_column(Text, nullable=False)
    expected_file: Mapped[str] = mapped_column(Text, nullable=False)
    line_start: Mapped[int] = mapped_column(Integer, nullable=False)
    line_end: Mapped[int] = mapped_column(Integer, nullable=False)
    region: Mapped[str] = mapped_column(Text, nullable=False)
    original_value: Mapped[str] = mapped_column(Text, nullable=False)
    mutated_value: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    mutant_variant_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    twin_variant_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    hardened_variant_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    validation: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    review_status: Mapped[str] = mapped_column(String(48), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    workflow: Mapped[Workflow] = relationship(back_populates="cases")
    hardened_variant: Mapped[Variant] = relationship(
        foreign_keys=[workflow_id, hardened_variant_id],
        overlaps="cases,workflow",
    )
    mutant_variant: Mapped[Variant] = relationship(
        foreign_keys=[workflow_id, mutant_variant_id],
        overlaps="cases,hardened_variant,workflow",
    )
    twin_variant: Mapped[Variant] = relationship(
        foreign_keys=[workflow_id, twin_variant_id],
        overlaps="cases,hardened_variant,mutant_variant,workflow",
    )
