-- Role separation and least-privilege grants for GAMuT (Revision 12.2)

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'gamut_owner') THEN
    CREATE ROLE gamut_owner NOLOGIN NOINHERIT;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'gamut_app') THEN
    CREATE ROLE gamut_app LOGIN NOINHERIT;
  END IF;
END
$$;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO gamut_owner, gamut_app;

-- Transfer ownership of all 14 tables (and identity sequences) to gamut_owner
ALTER TABLE public.workflow OWNER TO gamut_owner;
ALTER TABLE public.variant OWNER TO gamut_owner;
ALTER TABLE public."case" OWNER TO gamut_owner;
ALTER TABLE public.scanner OWNER TO gamut_owner;
ALTER TABLE public.capability OWNER TO gamut_owner;
ALTER TABLE public.rule_mapping OWNER TO gamut_owner;
ALTER TABLE public.execution OWNER TO gamut_owner;
ALTER TABLE public.finding OWNER TO gamut_owner;
ALTER TABLE public.match OWNER TO gamut_owner;
ALTER TABLE public.audit OWNER TO gamut_owner;
ALTER TABLE public.finding_label OWNER TO gamut_owner;
ALTER TABLE public.experiment OWNER TO gamut_owner;
ALTER TABLE public.job OWNER TO gamut_owner;
ALTER TABLE public.ai_call OWNER TO gamut_owner;

-- Reset gamut_app privileges cleanly
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM gamut_app;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM gamut_app;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;

-- Sequence access (excluding execution_id_seq, which only gamut_owner functions use)
GRANT USAGE, SELECT ON SEQUENCE
  public.workflow_id_seq,
  public.variant_id_seq,
  public.case_id_seq,
  public.scanner_id_seq,
  public.finding_id_seq,
  public.match_id_seq,
  public.audit_id_seq,
  public.finding_label_id_seq,
  public.experiment_id_seq,
  public.job_id_seq,
  public.ai_call_id_seq
TO gamut_app;

-- Table privileges
GRANT SELECT, INSERT ON
  public.workflow,
  public.variant,
  public."case",
  public.scanner,
  public.capability,
  public.rule_mapping,
  public.finding,
  public.match,
  public.audit,
  public.finding_label,
  public.experiment,
  public.job,
  public.ai_call
TO gamut_app;

-- execution: SELECT only for gamut_app (INSERT/UPDATE/DELETE revoked)
GRANT SELECT ON public.execution TO gamut_app;

-- Controlled UPDATE / DELETE grants
GRANT UPDATE (valid, eligibility, categories, archetype) ON public.workflow TO gamut_app;
GRANT UPDATE (review_status, validation) ON public."case" TO gamut_app;
GRANT UPDATE ON public.capability, public.rule_mapping, public.job TO gamut_app;
GRANT DELETE ON public.job TO gamut_app;
