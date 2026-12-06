-- Clean teardown for Alembic downgrade (keeps roles intact if shared, drops functions/triggers)

DROP TRIGGER IF EXISTS trg_match_validate_differential ON public.match;
DROP TRIGGER IF EXISTS trg_finding_label_immutability ON public.finding_label;
DROP TRIGGER IF EXISTS trg_audit_immutability ON public.audit;
DROP TRIGGER IF EXISTS trg_experiment_update_guard ON public.experiment;
DROP TRIGGER IF EXISTS trg_experiment_insert_guard ON public.experiment;
DROP TRIGGER IF EXISTS trg_execution_immutability ON public.execution;
DROP TRIGGER IF EXISTS trg_case_lock_accepted ON public."case";
DROP TRIGGER IF EXISTS trg_workflow_protect_delete ON public.workflow;
DROP TRIGGER IF EXISTS trg_workflow_lock_fields ON public.workflow;

DROP FUNCTION IF EXISTS public.gamut_adjudicate_finding_label(BIGINT, TEXT, TEXT);
DROP FUNCTION IF EXISTS public.gamut_adjudicate_audit(BIGINT, TEXT, TEXT, TEXT, TEXT);
DROP FUNCTION IF EXISTS public.gamut_delete_upload_workflow(BIGINT);
DROP FUNCTION IF EXISTS public.gamut_promote_experiment(BIGINT, BIGINT[], TEXT);
DROP FUNCTION IF EXISTS public.gamut_create_benchmark_experiment(JSONB, CHAR(64));
DROP FUNCTION IF EXISTS public.gamut_retry_execution(BIGINT, BIGINT, BIGINT, TEXT, INT);
DROP FUNCTION IF EXISTS public.gamut_complete_execution(BIGINT, TEXT, TEXT, INT, INT, INT, CHAR(64), CHAR(64), TEXT);
DROP FUNCTION IF EXISTS public.gamut_heartbeat_execution(BIGINT, TEXT, INT);
DROP FUNCTION IF EXISTS public.gamut_claim_execution(BIGINT, BIGINT, BIGINT, CHAR(64), CHAR(64), TEXT, INT, UUID);

DROP FUNCTION IF EXISTS public.trg_fn_match_validate_differential();
DROP FUNCTION IF EXISTS public._gamut_finding_matches_case(BIGINT, BIGINT, TEXT);
DROP FUNCTION IF EXISTS public.trg_fn_finding_label_immutability();
DROP FUNCTION IF EXISTS public.trg_fn_audit_immutability();
DROP FUNCTION IF EXISTS public.trg_fn_experiment_update_guard();
DROP FUNCTION IF EXISTS public.trg_fn_experiment_insert_guard();
DROP FUNCTION IF EXISTS public.trg_fn_execution_immutability();
DROP FUNCTION IF EXISTS public.trg_fn_case_lock_accepted();
DROP FUNCTION IF EXISTS public.trg_fn_workflow_protect_delete();
DROP FUNCTION IF EXISTS public.trg_fn_workflow_lock_fields();
