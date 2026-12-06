"""Scanner, Capability, and RuleMapping ORM models."""

from __future__ import annotations

from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from gamut.db.base import Base


class Scanner(Base):
    """Pinned scanner version, container digest, and adapter configuration."""

    __tablename__ = "scanner"
    __table_args__ = (
        UniqueConstraint(
            "name",
            "version",
            "image_digest",
            "config_hash",
            name="uq_scanner_identity",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    image_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    adapter_version: Mapped[str] = mapped_column(String(32), nullable=False)

    capabilities: Mapped[list[Capability]] = relationship(back_populates="scanner")
    rule_mappings: Mapped[list[RuleMapping]] = relationship(back_populates="scanner")


class Capability(Base):
    """Pre-registered scanner-to-class capability matrix."""

    __tablename__ = "capability"
    __table_args__ = (
        CheckConstraint("level IN ('yes', 'partial', 'no')", name="level"),
    )

    scanner_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("scanner.id", ondelete="CASCADE"), primary_key=True
    )
    weakness_class: Mapped[str] = mapped_column("class", String(64), primary_key=True)
    level: Mapped[str] = mapped_column(String(16), nullable=False)
    rule_ids: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
    evidence_ref: Mapped[str] = mapped_column(Text, nullable=False)

    scanner: Mapped[Scanner] = relationship(back_populates="capabilities")


class RuleMapping(Base):
    """Human-verified mapping from scanner rule ID to GAMuT weakness class."""

    __tablename__ = "rule_mapping"

    scanner_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("scanner.id", ondelete="CASCADE"), primary_key=True
    )
    rule_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    weakness_class: Mapped[str] = mapped_column("class", String(64), primary_key=True)
    reviewed_by: Mapped[str] = mapped_column(String(64), nullable=False)

    scanner: Mapped[Scanner] = relationship(back_populates="rule_mappings")
