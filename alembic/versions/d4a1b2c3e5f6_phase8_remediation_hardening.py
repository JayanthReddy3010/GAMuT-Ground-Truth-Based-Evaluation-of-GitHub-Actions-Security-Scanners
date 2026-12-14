"""phase8_remediation_hardening

Revision ID: d4a1b2c3e5f6
Revises: c3f9a12d4e80
Create Date: 2026-12-13 17:00:00.000000

"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "d4a1b2c3e5f6"
down_revision: str | Sequence[str] | None = "c3f9a12d4e80"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PROMOTION_AUDIT_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS public.promotion_audit_log (
  id                     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  experiment_id          BIGINT NOT NULL REFERENCES public.experiment(id) ON DELETE CASCADE,
  case_id                BIGINT NOT NULL REFERENCES public."case"(id) ON DELETE CASCADE,
  operator_id            VARCHAR(32) NOT NULL,
  manifest_hash          VARCHAR(64) NOT NULL,
  previous_review_status VARCHAR(48) NOT NULL,
  new_review_status      VARCHAR(48) NOT NULL,
  initiated_by           VARCHAR(64) NOT NULL,
  outcome                VARCHAR(32) NOT NULL,
  created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT uq_promotion_audit_case UNIQUE (case_id),
  CONSTRAINT ck_promotion_audit_status CHECK (new_review_status IN ('promoted_interactive'))
);
GRANT SELECT ON public.promotion_audit_log TO gamut_app;
"""

_HARDEN_DELETE_UPLOAD_SQL = """
REVOKE ALL ON FUNCTION public.gamut_delete_upload_workflow(BIGINT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.gamut_delete_upload_workflow(BIGINT) TO gamut_app;
"""

_ATOMIC_PROMOTE_SQL = """
DROP FUNCTION IF EXISTS public.gamut_promote_interactive_case(BIGINT, TEXT);
CREATE OR REPLACE FUNCTION public.gamut_promote_interactive_case(
  p_experiment_id BIGINT,
  p_case_id       BIGINT,
  p_new_status    TEXT DEFAULT 'promoted_interactive',
  p_initiated_by  TEXT DEFAULT 'api_user'
) RETURNS TABLE(previous_review_status TEXT, new_review_status TEXT, audit_id BIGINT, created_at TIMESTAMPTZ)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_exp  RECORD;
  v_case RECORD;
  v_aid  BIGINT;
  v_ts   TIMESTAMPTZ;
BEGIN
  IF p_new_status <> 'promoted_interactive' THEN
    RAISE EXCEPTION 'Disallowed promotion status: %', p_new_status;
  END IF;

  SELECT id, source, manifest, manifest_hash
    INTO v_exp
    FROM public.experiment
   WHERE id = p_experiment_id
     FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Unknown experiment %', p_experiment_id;
  END IF;
  IF v_exp.source <> 'interactive' THEN
    RAISE EXCEPTION 'Experiment % has source %, expected interactive', p_experiment_id, v_exp.source;
  END IF;
  IF (v_exp.manifest->>'ground_truth_status') = 'custom_unvalidated_ground_truth' THEN
    RAISE EXCEPTION 'Custom unvalidated edits cannot be promoted';
  END IF;
  IF (v_exp.manifest->>'case_id') IS NULL OR (v_exp.manifest->>'case_id')::BIGINT <> p_case_id THEN
    RAISE EXCEPTION 'Experiment % does not reference case %', p_experiment_id, p_case_id;
  END IF;

  SELECT id, operator_id, review_status, validation
    INTO v_case
    FROM public."case"
   WHERE id = p_case_id
     FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Unknown case %', p_case_id;
  END IF;
  IF v_case.review_status <> 'interactive_unreviewed' THEN
    RAISE EXCEPTION 'Case % has status % and cannot be promoted', p_case_id, v_case.review_status;
  END IF;
  IF COALESCE((v_case.validation->>'valid')::BOOLEAN, FALSE) IS NOT TRUE THEN
    RAISE EXCEPTION 'Case % failed validation and cannot be promoted', p_case_id;
  END IF;

  UPDATE public."case"
     SET review_status = p_new_status
   WHERE id = p_case_id;

  INSERT INTO public.promotion_audit_log (
    experiment_id, case_id, operator_id, manifest_hash,
    previous_review_status, new_review_status, initiated_by, outcome
  ) VALUES (
    p_experiment_id, p_case_id, v_case.operator_id, v_exp.manifest_hash,
    v_case.review_status, p_new_status, COALESCE(NULLIF(p_initiated_by, ''), 'api_user'), 'promoted'
  )
  RETURNING id, public.promotion_audit_log.created_at INTO v_aid, v_ts;

  RETURN QUERY SELECT v_case.review_status::TEXT, p_new_status::TEXT, v_aid, v_ts;
END;
$$;
REVOKE ALL ON FUNCTION public.gamut_promote_interactive_case(BIGINT, BIGINT, TEXT, TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.gamut_promote_interactive_case(BIGINT, BIGINT, TEXT, TEXT) TO gamut_app;
"""


def upgrade() -> None:
    op.execute(_PROMOTION_AUDIT_TABLE_SQL)
    op.execute(_HARDEN_DELETE_UPLOAD_SQL)
    op.execute(_ATOMIC_PROMOTE_SQL)


def downgrade() -> None:
    op.execute(
        "DROP FUNCTION IF EXISTS public.gamut_promote_interactive_case(BIGINT, BIGINT, TEXT, TEXT);"
    )
    op.execute("DROP TABLE IF EXISTS public.promotion_audit_log;")
