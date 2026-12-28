"""stage_d_ai_retrieval_chunks

Revision ID: a7b8c9d0e1f2
Revises: f1a2b3c4d5e6
Create Date: 2026-12-25 18:20:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "a7b8c9d0e1f2"
down_revision: str | Sequence[str] | None = "f1a2b3c4d5e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_UPGRADE_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS public.ai_retrieval_chunk (
  id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  chunk_id        VARCHAR(128) NOT NULL UNIQUE,
  source_type     VARCHAR(32) NOT NULL,
  source_id       VARCHAR(256) NOT NULL,
  title           VARCHAR(512) NOT NULL,
  section_path    VARCHAR(512) NOT NULL DEFAULT '',
  chunk_index     INTEGER NOT NULL DEFAULT 0,
  content         TEXT NOT NULL,
  content_hash    VARCHAR(64) NOT NULL,
  provenance      VARCHAR(32) NOT NULL DEFAULT 'documentation',
  part            VARCHAR(16) NULL,
  experiment_id   BIGINT NULL REFERENCES public.experiment(id) ON DELETE CASCADE,
  workflow_id     BIGINT NULL REFERENCES public.workflow(id) ON DELETE CASCADE,
  case_id         BIGINT NULL REFERENCES public."case"(id) ON DELETE CASCADE,
  finding_id      BIGINT NULL REFERENCES public.finding(id) ON DELETE CASCADE,
  scanner_id      BIGINT NULL REFERENCES public.scanner(id) ON DELETE CASCADE,
  route           VARCHAR(256) NULL,
  metadata_json   JSONB NOT NULL DEFAULT '{}'::jsonb,
  search_tsv      TSVECTOR GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(section_path, '')), 'B') ||
    setweight(to_tsvector('english', coalesce(content, '')), 'C')
  ) STORED,
  embedding       vector NULL,
  embedding_model VARCHAR(128) NULL,
  embedding_dim   INTEGER NULL,
  active          BOOLEAN NOT NULL DEFAULT true,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT ck_ai_retrieval_chunk_source_type CHECK (
    source_type IN (
      'documentation',
      'feature_registry',
      'workflow_summary',
      'case_summary',
      'finding_summary',
      'scanner_capability'
    )
  ),
  CONSTRAINT ck_ai_retrieval_chunk_provenance CHECK (
    provenance IN (
      'documentation',
      'app_feature',
      'part_a_benchmark',
      'part_b_corpus',
      'interactive_lab'
    )
  )
);

CREATE INDEX IF NOT EXISTS ix_ai_retrieval_chunk_tsv
  ON public.ai_retrieval_chunk USING GIN (search_tsv);

CREATE INDEX IF NOT EXISTS ix_ai_retrieval_chunk_active_prov
  ON public.ai_retrieval_chunk (active, provenance, experiment_id);

CREATE INDEX IF NOT EXISTS ix_ai_retrieval_chunk_source
  ON public.ai_retrieval_chunk (source_type, source_id);

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'gamut_app') THEN
    GRANT USAGE, SELECT ON SEQUENCE public.ai_retrieval_chunk_id_seq TO gamut_app;
    GRANT SELECT, INSERT, UPDATE, DELETE ON public.ai_retrieval_chunk TO gamut_app;
  END IF;
END
$$;
"""

_DOWNGRADE_SQL = """
DROP INDEX IF EXISTS public.ix_ai_retrieval_chunk_source;
DROP INDEX IF EXISTS public.ix_ai_retrieval_chunk_active_prov;
DROP INDEX IF EXISTS public.ix_ai_retrieval_chunk_tsv;
DROP TABLE IF EXISTS public.ai_retrieval_chunk;
"""


def upgrade() -> None:
    """Create Stage D AI retrieval chunk table with native FTS and pgvector."""
    op.execute(_UPGRADE_SQL)


def downgrade() -> None:
    """Drop Stage D AI retrieval chunk table."""
    op.execute(_DOWNGRADE_SQL)
