"""stage_e_ai_upload_sessions

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
Create Date: 2026-12-25 19:30:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "b8c9d0e1f2a3"
down_revision: str | Sequence[str] | None = "a7b8c9d0e1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_UPGRADE_SQL = """
CREATE TABLE IF NOT EXISTS public.ai_upload_session (
  id             BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  session_token  VARCHAR(64) NOT NULL UNIQUE,
  status         VARCHAR(16) NOT NULL DEFAULT 'active',
  total_bytes    BIGINT NOT NULL DEFAULT 0,
  file_count     INTEGER NOT NULL DEFAULT 0,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at     TIMESTAMPTZ NOT NULL,
  deleted_at     TIMESTAMPTZ NULL,
  CONSTRAINT ck_ai_upload_session_status CHECK (status IN ('active', 'deleted', 'expired'))
);

CREATE INDEX IF NOT EXISTS ix_ai_upload_session_expires
  ON public.ai_upload_session (status, expires_at);

CREATE TABLE IF NOT EXISTS public.ai_upload_item (
  id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  upload_uid      VARCHAR(64) NOT NULL UNIQUE,
  session_id      BIGINT NOT NULL REFERENCES public.ai_upload_session(id) ON DELETE CASCADE,
  display_name    VARCHAR(255) NOT NULL,
  media_kind      VARCHAR(16) NOT NULL,
  declared_mime   VARCHAR(128) NOT NULL,
  detected_mime   VARCHAR(128) NOT NULL,
  size_bytes      BIGINT NOT NULL,
  sha256          VARCHAR(64) NOT NULL,
  storage_relpath VARCHAR(256) NULL,
  status          VARCHAR(16) NOT NULL DEFAULT 'created',
  error_code      VARCHAR(64) NULL,
  error_message   TEXT NULL,
  metadata_json   JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  deleted_at      TIMESTAMPTZ NULL,
  CONSTRAINT ck_ai_upload_item_media_kind CHECK (
    media_kind IN ('yaml', 'json', 'sarif', 'markdown', 'text', 'pdf', 'image')
  ),
  CONSTRAINT ck_ai_upload_item_status CHECK (
    status IN ('created', 'validated', 'processing', 'ready', 'rejected', 'deleted', 'expired')
  )
);

CREATE INDEX IF NOT EXISTS ix_ai_upload_item_session_status
  ON public.ai_upload_item (session_id, status);

CREATE TABLE IF NOT EXISTS public.ai_upload_chunk (
  id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  chunk_uid       VARCHAR(96) NOT NULL UNIQUE,
  session_id      BIGINT NOT NULL REFERENCES public.ai_upload_session(id) ON DELETE CASCADE,
  upload_id       BIGINT NOT NULL REFERENCES public.ai_upload_item(id) ON DELETE CASCADE,
  chunk_index     INTEGER NOT NULL DEFAULT 0,
  location_label  VARCHAR(256) NOT NULL DEFAULT '',
  content         TEXT NOT NULL,
  content_hash    VARCHAR(64) NOT NULL,
  search_tsv      TSVECTOR GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(location_label, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(content, '')), 'C')
  ) STORED,
  embedding       vector NULL,
  embedding_model VARCHAR(128) NULL,
  embedding_dim   INTEGER NULL,
  active          BOOLEAN NOT NULL DEFAULT true,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS ix_ai_upload_chunk_tsv
  ON public.ai_upload_chunk USING GIN (search_tsv);

CREATE INDEX IF NOT EXISTS ix_ai_upload_chunk_session_active
  ON public.ai_upload_chunk (session_id, active, upload_id);

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'gamut_app') THEN
    GRANT USAGE, SELECT ON SEQUENCE
      public.ai_upload_session_id_seq,
      public.ai_upload_item_id_seq,
      public.ai_upload_chunk_id_seq
    TO gamut_app;
    GRANT SELECT, INSERT, UPDATE, DELETE ON
      public.ai_upload_session,
      public.ai_upload_item,
      public.ai_upload_chunk
    TO gamut_app;
  END IF;
END
$$;
"""

_DOWNGRADE_SQL = """
DROP INDEX IF EXISTS public.ix_ai_upload_chunk_session_active;
DROP INDEX IF EXISTS public.ix_ai_upload_chunk_tsv;
DROP TABLE IF EXISTS public.ai_upload_chunk;
DROP INDEX IF EXISTS public.ix_ai_upload_item_session_status;
DROP TABLE IF EXISTS public.ai_upload_item;
DROP INDEX IF EXISTS public.ix_ai_upload_session_expires;
DROP TABLE IF EXISTS public.ai_upload_session;
"""


def upgrade() -> None:
    """Create Stage E session-scoped AI upload tables."""
    op.execute(_UPGRADE_SQL)


def downgrade() -> None:
    """Drop Stage E session-scoped AI upload tables."""
    op.execute(_DOWNGRADE_SQL)
