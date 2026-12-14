"""part_b_corpus_and_finding_sample

Revision ID: b2e4c19a7f01
Revises: 85070695e5ac
Create Date: 2026-12-13 13:50:00.000000

"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b2e4c19a7f01"
down_revision: str | Sequence[str] | None = "85070695e5ac"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "workflow",
        sa.Column(
            "has_unresolved_local_refs",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.add_column(
        "workflow",
        sa.Column(
            "duplicate_of_workflow_id",
            sa.BigInteger(),
            sa.ForeignKey("workflow.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_workflow_duplicate_of", "workflow", ["duplicate_of_workflow_id"]
    )
    op.create_index(
        "ix_workflow_part_source_repo", "workflow", ["part", "source_repo"]
    )

    op.add_column("finding_label", sa.Column("notes", sa.Text(), nullable=True))
    op.add_column(
        "finding_label", sa.Column("sample_id", sa.String(length=64), nullable=True)
    )
    op.create_index("ix_finding_label_sample_id", "finding_label", ["sample_id"])

    op.create_table(
        "finding_sample_item",
        sa.Column(
            "id", sa.BigInteger(), sa.Identity(always=True), primary_key=True
        ),
        sa.Column("sample_id", sa.String(length=64), nullable=False),
        sa.Column(
            "experiment_id",
            sa.BigInteger(),
            sa.ForeignKey("experiment.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "finding_id",
            sa.BigInteger(),
            sa.ForeignKey("finding.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "scanner_id",
            sa.BigInteger(),
            sa.ForeignKey("scanner.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("weakness_class", sa.String(length=64), nullable=True),
        sa.Column("sampling_seed", sa.Integer(), nullable=False),
        sa.Column("presentation_rank", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "sample_id", "finding_id", name="uq_finding_sample_item_finding"
        ),
    )
    op.create_index(
        "ix_finding_sample_item_sample_rank",
        "finding_sample_item",
        ["sample_id", "presentation_rank"],
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.finding_sample_item TO gamut_app"
    )
    op.execute(
        "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO gamut_app"
    )


def downgrade() -> None:
    op.drop_index(
        "ix_finding_sample_item_sample_rank", table_name="finding_sample_item"
    )
    op.drop_table("finding_sample_item")
    op.drop_index("ix_finding_label_sample_id", table_name="finding_label")
    op.drop_column("finding_label", "sample_id")
    op.drop_column("finding_label", "notes")
    op.drop_index("ix_workflow_part_source_repo", table_name="workflow")
    op.drop_index("ix_workflow_duplicate_of", table_name="workflow")
    op.drop_column("workflow", "duplicate_of_workflow_id")
    op.drop_column("workflow", "has_unresolved_local_refs")
