"""allow_incomplete_in_complete_execution

Revision ID: 85070695e5ac
Revises: 413b93f6b257
Create Date: 2026-12-06 23:02:10.000000

"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "85070695e5ac"
down_revision: str | Sequence[str] | None = "413b93f6b257"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COMPLETE_EXEC_SQL = """
CREATE OR REPLACE FUNCTION public.gamut_complete_execution(
  p_execution_id          BIGINT,
  p_worker_id             TEXT,
  p_status                TEXT,
  p_exit_code             INT,
  p_runtime_ms            INT,
  p_files_analysed        INT,
  p_raw_output_hash       CHAR(64),
  p_batch_raw_output_hash CHAR(64) DEFAULT NULL,
  p_error                 TEXT DEFAULT NULL
) RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_row RECORD;
BEGIN
  IF p_status NOT IN ({allowed_statuses}) THEN
    RAISE EXCEPTION 'Invalid terminal execution status %', p_status;
  END IF;
  SELECT id, status, is_canonical, worker_id, lease_expires_at
    INTO v_row FROM public.execution WHERE id = p_execution_id FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Unknown execution %', p_execution_id;
  END IF;
  IF v_row.status <> 'incomplete' OR NOT v_row.is_canonical THEN
    RAISE EXCEPTION 'Execution % is not an active canonical incomplete attempt', p_execution_id;
  END IF;
  IF v_row.worker_id IS DISTINCT FROM p_worker_id THEN
    RAISE EXCEPTION 'Worker % does not own execution %', p_worker_id, p_execution_id;
  END IF;
  IF v_row.lease_expires_at <= now() THEN
    RAISE EXCEPTION 'Cannot complete execution % after lease expiration', p_execution_id;
  END IF;

  UPDATE public.execution
     SET status = p_status,
         exit_code = p_exit_code,
         runtime_ms = p_runtime_ms,
         files_analysed = p_files_analysed,
         raw_output_hash = p_raw_output_hash,
         batch_raw_output_hash = p_batch_raw_output_hash,
         error = p_error,
         worker_id = NULL,
         lease_expires_at = NULL
   WHERE id = p_execution_id;
END;
$$;

ALTER FUNCTION public.gamut_complete_execution(BIGINT, TEXT, TEXT, INT, INT, INT, CHAR(64), CHAR(64), TEXT) OWNER TO gamut_owner;
REVOKE ALL ON FUNCTION public.gamut_complete_execution(BIGINT, TEXT, TEXT, INT, INT, INT, CHAR(64), CHAR(64), TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.gamut_complete_execution(BIGINT, TEXT, TEXT, INT, INT, INT, CHAR(64), CHAR(64), TEXT) TO gamut_app;
"""


def upgrade() -> None:
    """Allow all seven §6.7 statuses (including 'incomplete') in gamut_complete_execution."""
    statuses = (
        "'completed_with_findings', 'completed_zero_findings', "
        "'unsupported', 'skipped', 'failed', 'timed_out', 'incomplete'"
    )
    op.execute(_COMPLETE_EXEC_SQL.format(allowed_statuses=statuses))


def downgrade() -> None:
    """Restore six-status check in gamut_complete_execution."""
    statuses = (
        "'completed_with_findings', 'completed_zero_findings', "
        "'unsupported', 'skipped', 'failed', 'timed_out'"
    )
    op.execute(_COMPLETE_EXEC_SQL.format(allowed_statuses=statuses))
