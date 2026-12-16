"""part_b_ai_advisory_assessment

Revision ID: e5f6a7b8c9d0
Revises: b2e4c19a7f01
Create Date: 2026-12-15 18:30:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "e5f6a7b8c9d0"
down_revision: str | Sequence[str] | None = "b2e4c19a7f01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CREATE_SQL = """
CREATE TABLE IF NOT EXISTS public.ai_advisory_assessment (
  id                   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  sample_id            VARCHAR(64) NOT NULL,
  sampling_seed        INTEGER NOT NULL,
  experiment_id        BIGINT NOT NULL REFERENCES public.experiment(id) ON DELETE CASCADE,
  finding_id           BIGINT NOT NULL REFERENCES public.finding(id) ON DELETE CASCADE,
  workflow_id          BIGINT NOT NULL REFERENCES public.workflow(id) ON DELETE CASCADE,
  scanner_id           BIGINT NOT NULL REFERENCES public.scanner(id) ON DELETE RESTRICT,
  weakness_class       VARCHAR(64) NULL,
  provider             VARCHAR(32) NOT NULL,
  model                VARCHAR(128) NOT NULL,
  model_version        VARCHAR(128) NOT NULL,
  prompt_version       VARCHAR(64) NOT NULL,
  protocol_version     VARCHAR(64) NOT NULL,
  advisory_label       VARCHAR(16) NOT NULL,
  explanation          TEXT NOT NULL,
  evidence_refs        JSONB NOT NULL DEFAULT '{}'::jsonb,
  review_status        VARCHAR(32) NOT NULL DEFAULT 'completed',
  error                TEXT NULL,
  assessment_timestamp TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT uq_ai_advisory_finding_run UNIQUE (
    finding_id, prompt_version, protocol_version, provider, model
  ),
  CONSTRAINT ck_ai_advisory_label CHECK (
    advisory_label IN ('true_positive', 'false_alarm', 'unclear')
  ),
  CONSTRAINT ck_ai_advisory_review_status CHECK (
    review_status IN ('completed', 'failed')
  )
);

CREATE INDEX IF NOT EXISTS ix_ai_advisory_sample_id
  ON public.ai_advisory_assessment (sample_id);
CREATE INDEX IF NOT EXISTS ix_ai_advisory_workflow_id
  ON public.ai_advisory_assessment (workflow_id);
CREATE INDEX IF NOT EXISTS ix_ai_advisory_scanner_label
  ON public.ai_advisory_assessment (scanner_id, advisory_label);

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'gamut_app') THEN
    GRANT SELECT, INSERT ON public.ai_advisory_assessment TO gamut_app;
  END IF;
END
$$;
"""

_DROP_SQL = """
DROP INDEX IF EXISTS public.ix_ai_advisory_scanner_label;
DROP INDEX IF EXISTS public.ix_ai_advisory_workflow_id;
DROP INDEX IF EXISTS public.ix_ai_advisory_sample_id;
DROP TABLE IF EXISTS public.ai_advisory_assessment;
"""


def upgrade() -> None:
    """Create dedicated Part B AI advisory assessment table (Decision 3)."""
    op.execute(_CREATE_SQL)


def downgrade() -> None:
    """Drop dedicated Part B AI advisory assessment table."""
    op.execute(_DROP_SQL)
