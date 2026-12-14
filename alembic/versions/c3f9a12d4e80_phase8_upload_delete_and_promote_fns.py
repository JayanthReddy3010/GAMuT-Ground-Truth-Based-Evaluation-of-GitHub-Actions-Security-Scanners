"""phase8_upload_delete_and_promote_fns

Revision ID: c3f9a12d4e80
Revises: b2e4c19a7f01
Create Date: 2026-12-13 15:32:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "c3f9a12d4e80"
down_revision: str | Sequence[str] | None = "b2e4c19a7f01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_DELETE_UPLOAD_SQL = """
CREATE OR REPLACE FUNCTION public.gamut_delete_upload_workflow(
  p_workflow_id BIGINT
) RETURNS BOOLEAN
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_part TEXT;
BEGIN
  SELECT part INTO v_part FROM public.workflow WHERE id = p_workflow_id FOR UPDATE;
  IF NOT FOUND THEN
    RETURN FALSE;
  END IF;
  IF v_part <> 'upload' THEN
    RAISE EXCEPTION 'Workflow % is not an upload workflow', p_workflow_id;
  END IF;
  DELETE FROM public.workflow WHERE id = p_workflow_id AND part = 'upload';
  RETURN TRUE;
END;
$$;
GRANT EXECUTE ON FUNCTION public.gamut_delete_upload_workflow(BIGINT) TO gamut_app;
"""

_PROMOTE_CASE_SQL = """
CREATE OR REPLACE FUNCTION public.gamut_promote_interactive_case(
  p_case_id BIGINT,
  p_new_status TEXT
) RETURNS TEXT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_prev TEXT;
BEGIN
  SELECT review_status INTO v_prev FROM public."case" WHERE id = p_case_id FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Unknown case %', p_case_id;
  END IF;
  UPDATE public."case" SET review_status = p_new_status WHERE id = p_case_id;
  RETURN v_prev;
END;
$$;
GRANT EXECUTE ON FUNCTION public.gamut_promote_interactive_case(BIGINT, TEXT) TO gamut_app;
"""


def upgrade() -> None:
    op.execute(_DELETE_UPLOAD_SQL)
    op.execute(_PROMOTE_CASE_SQL)


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS public.gamut_promote_interactive_case(BIGINT, TEXT);")
    op.execute("DROP FUNCTION IF EXISTS public.gamut_delete_upload_workflow(BIGINT);")
