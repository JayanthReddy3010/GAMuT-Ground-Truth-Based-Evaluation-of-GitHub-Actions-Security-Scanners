-- Database immutability, authorization, and differential-evidence triggers (Revision 12.2)

-- 1. workflow: lock part & hashes on UPDATE; block non-upload DELETE
CREATE OR REPLACE FUNCTION public.trg_fn_workflow_lock_fields()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
  IF NEW.part IS DISTINCT FROM OLD.part THEN
    RAISE EXCEPTION 'workflow.part is immutable after creation';
  END IF;
  IF NEW.file_hash IS DISTINCT FROM OLD.file_hash
     OR NEW.normalised_hash IS DISTINCT FROM OLD.normalised_hash THEN
    RAISE EXCEPTION 'workflow hashes are immutable after creation';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_workflow_lock_fields
  BEFORE UPDATE ON public.workflow
  FOR EACH ROW EXECUTE FUNCTION public.trg_fn_workflow_lock_fields();

CREATE OR REPLACE FUNCTION public.trg_fn_workflow_protect_delete()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
  IF OLD.part <> 'upload' THEN
    RAISE EXCEPTION 'Protected workflow % (part=%) cannot be deleted', OLD.id, OLD.part;
  END IF;
  RETURN OLD;
END;
$$;

CREATE TRIGGER trg_workflow_protect_delete
  BEFORE DELETE ON public.workflow
  FOR EACH ROW EXECUTE FUNCTION public.trg_fn_workflow_protect_delete();

-- 2. case: lock fields once review_status = 'accepted'
CREATE OR REPLACE FUNCTION public.trg_fn_case_lock_accepted()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
  IF OLD.review_status = 'accepted' AND current_user <> 'gamut_owner' THEN
    RAISE EXCEPTION 'Accepted case % cannot be modified', OLD.id;
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_case_lock_accepted
  BEFORE UPDATE ON public."case"
  FOR EACH ROW EXECUTE FUNCTION public.trg_fn_case_lock_accepted();

-- 3. execution: lock historical fields once status <> 'incomplete'
CREATE OR REPLACE FUNCTION public.trg_fn_execution_immutability()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
  IF OLD.status <> 'incomplete' THEN
    IF current_user <> 'gamut_owner' THEN
      RAISE EXCEPTION 'Terminal execution % cannot be modified', OLD.id;
    END IF;
    -- Even gamut_owner (in gamut_retry_execution) may only flip is_canonical TRUE -> FALSE
    IF NEW.experiment_id IS DISTINCT FROM OLD.experiment_id
       OR NEW.scanner_id IS DISTINCT FROM OLD.scanner_id
       OR NEW.variant_id IS DISTINCT FROM OLD.variant_id
       OR NEW.attempt_number IS DISTINCT FROM OLD.attempt_number
       OR NEW.input_hash IS DISTINCT FROM OLD.input_hash
       OR NEW.config_hash IS DISTINCT FROM OLD.config_hash
       OR NEW.status IS DISTINCT FROM OLD.status
       OR NEW.exit_code IS DISTINCT FROM OLD.exit_code
       OR NEW.runtime_ms IS DISTINCT FROM OLD.runtime_ms
       OR NEW.files_analysed IS DISTINCT FROM OLD.files_analysed
       OR NEW.raw_output_hash IS DISTINCT FROM OLD.raw_output_hash
       OR NEW.batch_raw_output_hash IS DISTINCT FROM OLD.batch_raw_output_hash
       OR NEW.error IS DISTINCT FROM OLD.error
       OR NEW.started_at IS DISTINCT FROM OLD.started_at THEN
      RAISE EXCEPTION 'Historical evidence on terminal execution % is immutable', OLD.id;
    END IF;
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_execution_immutability
  BEFORE UPDATE ON public.execution
  FOR EACH ROW EXECUTE FUNCTION public.trg_fn_execution_immutability();

-- 4. experiment: only gamut_owner can insert benchmark or update promotion metadata
CREATE OR REPLACE FUNCTION public.trg_fn_experiment_insert_guard()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
  IF NEW.source = 'benchmark' AND current_user <> 'gamut_owner' THEN
    RAISE EXCEPTION 'Direct benchmark experiment INSERT is prohibited; use owner function';
  END IF;
  IF NEW.source IN ('interactive', 'upload')
     AND (NEW.promoted_from_experiment_id IS NOT NULL
          OR NEW.promoted_at IS NOT NULL
          OR NEW.promotion_log IS NOT NULL) THEN
    RAISE EXCEPTION 'Interactive/upload experiments cannot set promotion metadata on insert';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_experiment_insert_guard
  BEFORE INSERT ON public.experiment
  FOR EACH ROW EXECUTE FUNCTION public.trg_fn_experiment_insert_guard();

CREATE OR REPLACE FUNCTION public.trg_fn_experiment_update_guard()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
  IF current_user <> 'gamut_owner' THEN
    RAISE EXCEPTION 'Direct experiment UPDATE is prohibited';
  END IF;
  IF NEW.source IS DISTINCT FROM OLD.source
     OR NEW.manifest IS DISTINCT FROM OLD.manifest
     OR NEW.manifest_hash IS DISTINCT FROM OLD.manifest_hash
     OR NEW.promoted_from_experiment_id IS DISTINCT FROM OLD.promoted_from_experiment_id
     OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
    RAISE EXCEPTION 'Experiment manifest and source are immutable';
  END IF;
  IF OLD.promoted_at IS NOT NULL THEN
    RAISE EXCEPTION 'Experiment % promotion metadata is already set', OLD.id;
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_experiment_update_guard
  BEFORE UPDATE ON public.experiment
  FOR EACH ROW EXECUTE FUNCTION public.trg_fn_experiment_update_guard();

-- 5. audit & finding_label: raw submissions immutable; one-time adjudication by gamut_owner
CREATE OR REPLACE FUNCTION public.trg_fn_audit_immutability()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
  IF current_user <> 'gamut_owner' THEN
    RAISE EXCEPTION 'Direct audit UPDATE is prohibited; use gamut_adjudicate_audit';
  END IF;
  IF OLD.adjudicated_by IS NOT NULL THEN
    RAISE EXCEPTION 'Audit % has already been adjudicated', OLD.id;
  END IF;
  IF NEW.case_id IS DISTINCT FROM OLD.case_id
     OR NEW.reviewer IS DISTINCT FROM OLD.reviewer
     OR NEW.revision IS DISTINCT FROM OLD.revision
     OR NEW.realistic IS DISTINCT FROM OLD.realistic
     OR NEW.weakness_present IS DISTINCT FROM OLD.weakness_present
     OR NEW.twin_clean IS DISTINCT FROM OLD.twin_clean
     OR NEW.notes IS DISTINCT FROM OLD.notes
     OR NEW.sampling_seed IS DISTINCT FROM OLD.sampling_seed
     OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
    RAISE EXCEPTION 'Raw audit submission fields are immutable';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_audit_immutability
  BEFORE UPDATE ON public.audit
  FOR EACH ROW EXECUTE FUNCTION public.trg_fn_audit_immutability();

CREATE OR REPLACE FUNCTION public.trg_fn_finding_label_immutability()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
BEGIN
  IF current_user <> 'gamut_owner' THEN
    RAISE EXCEPTION 'Direct finding_label UPDATE is prohibited; use gamut_adjudicate_finding_label';
  END IF;
  IF OLD.adjudicated_by IS NOT NULL THEN
    RAISE EXCEPTION 'Finding label % has already been adjudicated', OLD.id;
  END IF;
  IF NEW.finding_id IS DISTINCT FROM OLD.finding_id
     OR NEW.reviewer IS DISTINCT FROM OLD.reviewer
     OR NEW.revision IS DISTINCT FROM OLD.revision
     OR NEW.label IS DISTINCT FROM OLD.label
     OR NEW.false_alarm_reason IS DISTINCT FROM OLD.false_alarm_reason
     OR NEW.sampling_seed IS DISTINCT FROM OLD.sampling_seed
     OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
    RAISE EXCEPTION 'Raw finding_label submission fields are immutable';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_finding_label_immutability
  BEFORE UPDATE ON public.finding_label
  FOR EACH ROW EXECUTE FUNCTION public.trg_fn_finding_label_immutability();

-- 6. match: helper + full differential-evidence validation trigger
CREATE OR REPLACE FUNCTION public._gamut_normalise_match_path(
  p_path TEXT
) RETURNS TEXT
LANGUAGE plpgsql
IMMUTABLE
AS $$
DECLARE
  v_p TEXT;
BEGIN
  IF p_path IS NULL THEN
    RETURN '';
  END IF;
  v_p := replace(btrim(p_path), '\', '/');
  IF left(v_p, 6) = '/work/' THEN
    v_p := substr(v_p, 7);
  END IF;
  WHILE left(v_p, 2) = './' LOOP
    v_p := substr(v_p, 3);
  END LOOP;
  RETURN ltrim(v_p, '/');
END;
$$;

CREATE OR REPLACE FUNCTION public._gamut_finding_matches_case(
  p_finding_id BIGINT,
  p_case_id    BIGINT,
  p_tolerance  TEXT
) RETURNS BOOLEAN
LANGUAGE plpgsql
STABLE
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_f    RECORD;
  v_c    RECORD;
  v_tol  INT;
  v_s    INT;
  v_e    INT;
BEGIN
  SELECT mapped_class, file, line_start, line_end
    INTO v_f FROM public.finding WHERE id = p_finding_id;
  SELECT class, expected_file, line_start, line_end, validation
    INTO v_c FROM public."case" WHERE id = p_case_id;

  IF v_f.mapped_class IS DISTINCT FROM v_c.class
     OR public._gamut_normalise_match_path(v_f.file)
        IS DISTINCT FROM public._gamut_normalise_match_path(v_c.expected_file)
     OR v_f.line_start IS NULL OR v_f.line_end IS NULL
     OR v_f.line_start < 1 OR v_f.line_end < v_f.line_start THEN
    RETURN FALSE;
  END IF;

  IF p_tolerance = 'whole_step' THEN
    IF NOT (v_c.validation ? 'step_range')
       OR (v_c.validation->'step_range'->>'start') IS NULL
       OR (v_c.validation->'step_range'->>'end') IS NULL THEN
      RETURN FALSE;
    END IF;
    v_s := (v_c.validation->'step_range'->>'start')::INT;
    v_e := (v_c.validation->'step_range'->>'end')::INT;
    v_tol := 0;
  ELSE
    v_s := v_c.line_start;
    v_e := v_c.line_end;
    v_tol := CASE p_tolerance
      WHEN 'overlap' THEN 0
      WHEN 'lines_2' THEN 2
      WHEN 'lines_5' THEN 5
      ELSE 0
    END;
  END IF;

  RETURN v_f.line_start <= (v_e + v_tol) AND v_f.line_end >= (v_s - v_tol);
END;
$$;

CREATE OR REPLACE FUNCTION public.trg_fn_match_validate_differential()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_exp_manifest JSONB;
  v_case         RECORD;
  v_ex_m         RECORD;
  v_ex_h         RECORD;
  v_ex_t         RECORD;
  v_cap_level    TEXT;
  v_f_m          RECORD;
  v_h_has_match  BOOLEAN;
  v_t_has_match  BOOLEAN;
BEGIN
  SELECT manifest INTO v_exp_manifest FROM public.experiment WHERE id = NEW.experiment_id;
  SELECT * INTO v_case FROM public."case" WHERE id = NEW.case_id;

  IF NOT (v_exp_manifest->'case_ids' @> to_jsonb(NEW.case_id))
     OR NOT (v_exp_manifest->'scanner_ids' @> to_jsonb(NEW.scanner_id)) THEN
    RAISE EXCEPTION 'Case % or scanner % not authorized in experiment %',
      NEW.case_id, NEW.scanner_id, NEW.experiment_id;
  END IF;

  IF NEW.mutant_execution_id IS NOT NULL THEN
    SELECT id, variant_id, status, is_canonical INTO v_ex_m
      FROM public.execution WHERE id = NEW.mutant_execution_id;
    IF NOT v_ex_m.is_canonical OR v_ex_m.variant_id <> v_case.mutant_variant_id THEN
      RAISE EXCEPTION 'mutant_execution_id % must be canonical for case mutant_variant_id', NEW.mutant_execution_id;
    END IF;
  END IF;

  IF NEW.hardened_execution_id IS NOT NULL THEN
    SELECT id, variant_id, status, is_canonical INTO v_ex_h
      FROM public.execution WHERE id = NEW.hardened_execution_id;
    IF NOT v_ex_h.is_canonical OR v_ex_h.variant_id <> v_case.hardened_variant_id THEN
      RAISE EXCEPTION 'hardened_execution_id % must be canonical for case hardened_variant_id', NEW.hardened_execution_id;
    END IF;
  END IF;

  IF NEW.twin_execution_id IS NOT NULL THEN
    SELECT id, variant_id, status, is_canonical INTO v_ex_t
      FROM public.execution WHERE id = NEW.twin_execution_id;
    IF NOT v_ex_t.is_canonical OR v_ex_t.variant_id <> v_case.twin_variant_id THEN
      RAISE EXCEPTION 'twin_execution_id % must be canonical for case twin_variant_id', NEW.twin_execution_id;
    END IF;
  END IF;

  IF NEW.outcome = 'unsupported' THEN
    SELECT level INTO v_cap_level FROM public.capability
      WHERE scanner_id = NEW.scanner_id AND class = v_case.class;
    IF COALESCE(v_cap_level, '') <> 'no'
       AND COALESCE(v_ex_m.status, '') <> 'unsupported'
       AND COALESCE(v_ex_h.status, '') <> 'unsupported'
       AND COALESCE(v_ex_t.status, '') <> 'unsupported' THEN
      RAISE EXCEPTION 'unsupported outcome requires capability=no or unsupported execution';
    END IF;
    RETURN NEW;
  END IF;

  IF NEW.outcome = 'failed_or_timed_out' THEN
    IF NEW.mutant_execution_id IS NOT NULL AND NEW.hardened_execution_id IS NOT NULL
       AND NEW.twin_execution_id IS NOT NULL
       AND v_ex_m.status NOT IN ('failed', 'timed_out', 'incomplete', 'skipped')
       AND v_ex_h.status NOT IN ('failed', 'timed_out', 'incomplete', 'skipped')
       AND v_ex_t.status NOT IN ('failed', 'timed_out', 'incomplete', 'skipped') THEN
      RAISE EXCEPTION 'failed_or_timed_out requires missing or failed/timed_out/incomplete/skipped execution';
    END IF;
    RETURN NEW;
  END IF;

  -- Remaining 5 evaluable outcomes require all 3 completed executions
  IF v_ex_m.status NOT IN ('completed_with_findings', 'completed_zero_findings')
     OR v_ex_h.status NOT IN ('completed_with_findings', 'completed_zero_findings')
     OR v_ex_t.status NOT IN ('completed_with_findings', 'completed_zero_findings') THEN
    RAISE EXCEPTION 'Outcome % requires all 3 canonical executions to be completed', NEW.outcome;
  END IF;

  IF NEW.tolerance_used = 'whole_step' AND (
       NOT (v_case.validation ? 'step_range')
       OR (v_case.validation->'step_range'->>'start') IS NULL
       OR (v_case.validation->'step_range'->>'end') IS NULL
     ) THEN
    RAISE EXCEPTION 'whole_step evaluable outcome requires validation.step_range';
  END IF;

  SELECT EXISTS (
    SELECT 1 FROM public.finding hf
     WHERE hf.execution_id = NEW.hardened_execution_id
       AND public._gamut_finding_matches_case(hf.id, NEW.case_id, NEW.tolerance_used)
  ) INTO v_h_has_match;

  SELECT EXISTS (
    SELECT 1 FROM public.finding tf
     WHERE tf.execution_id = NEW.twin_execution_id
       AND public._gamut_finding_matches_case(tf.id, NEW.case_id, NEW.tolerance_used)
  ) INTO v_t_has_match;

  IF NEW.outcome = 'correct_detection' THEN
    IF NOT public._gamut_finding_matches_case(NEW.matched_finding_id, NEW.case_id, NEW.tolerance_used) THEN
      RAISE EXCEPTION 'matched_finding_id % does not satisfy case matching predicate', NEW.matched_finding_id;
    END IF;
    IF v_h_has_match OR v_t_has_match THEN
      RAISE EXCEPTION 'correct_detection prohibited when hardened or twin has a matching finding';
    END IF;
  ELSIF NEW.outcome = 'spurious_on_twin' THEN
    IF v_h_has_match THEN
      RAISE EXCEPTION 'spurious_on_twin prohibited when hardened already has a matching finding';
    END IF;
    IF NOT public._gamut_finding_matches_case(NEW.twin_matching_finding_id, NEW.case_id, NEW.tolerance_used) THEN
      RAISE EXCEPTION 'twin_matching_finding_id % does not satisfy case matching predicate', NEW.twin_matching_finding_id;
    END IF;
    IF NEW.matched_finding_id IS NOT NULL
       AND NOT public._gamut_finding_matches_case(NEW.matched_finding_id, NEW.case_id, NEW.tolerance_used) THEN
      RAISE EXCEPTION 'matched_finding_id % on spurious_on_twin must satisfy matching predicate if present', NEW.matched_finding_id;
    END IF;
  ELSIF NEW.outcome = 'wrong_location' THEN
    IF v_h_has_match OR v_t_has_match THEN
      RAISE EXCEPTION 'wrong_location prohibited when hardened or twin has a matching finding';
    END IF;
    SELECT mapped_class, file INTO v_f_m FROM public.finding WHERE id = NEW.matched_finding_id;
    IF v_f_m.mapped_class IS DISTINCT FROM v_case.class
       OR public._gamut_normalise_match_path(v_f_m.file)
          IS DISTINCT FROM public._gamut_normalise_match_path(v_case.expected_file)
       OR public._gamut_finding_matches_case(NEW.matched_finding_id, NEW.case_id, NEW.tolerance_used) THEN
      RAISE EXCEPTION 'wrong_location finding % must match class & expected_file outside tolerance', NEW.matched_finding_id;
    END IF;
  ELSIF NEW.outcome = 'related_non_matching' THEN
    IF v_h_has_match OR v_t_has_match THEN
      RAISE EXCEPTION 'related_non_matching prohibited when hardened or twin has a matching finding';
    END IF;
    SELECT file INTO v_f_m FROM public.finding WHERE id = NEW.matched_finding_id;
    IF public._gamut_normalise_match_path(v_f_m.file) = public._gamut_normalise_match_path(v_case.expected_file)
       AND public._gamut_finding_matches_case(NEW.matched_finding_id, NEW.case_id, NEW.tolerance_used) THEN
      RAISE EXCEPTION 'related_non_matching finding % cannot match the primary target', NEW.matched_finding_id;
    END IF;
  ELSIF NEW.outcome = 'missed' THEN
    IF NEW.hardened_matching_finding_id IS NOT NULL
       AND NOT public._gamut_finding_matches_case(NEW.hardened_matching_finding_id, NEW.case_id, NEW.tolerance_used) THEN
      RAISE EXCEPTION 'hardened_matching_finding_id % does not satisfy matching predicate', NEW.hardened_matching_finding_id;
    END IF;
    IF NEW.twin_matching_finding_id IS NOT NULL
       AND NOT public._gamut_finding_matches_case(NEW.twin_matching_finding_id, NEW.case_id, NEW.tolerance_used) THEN
      RAISE EXCEPTION 'twin_matching_finding_id % does not satisfy matching predicate', NEW.twin_matching_finding_id;
    END IF;
    IF NEW.matched_finding_id IS NOT NULL AND NOT v_h_has_match THEN
      RAISE EXCEPTION 'missed cannot have a mutant match unless hardened also matched';
    END IF;
  END IF;

  RETURN NEW;
END;
$$;

CREATE TRIGGER trg_match_validate_differential
  BEFORE INSERT OR UPDATE ON public.match
  FOR EACH ROW EXECUTE FUNCTION public.trg_fn_match_validate_differential();

ALTER FUNCTION public.trg_fn_workflow_lock_fields() OWNER TO gamut_owner;
ALTER FUNCTION public.trg_fn_workflow_protect_delete() OWNER TO gamut_owner;
ALTER FUNCTION public.trg_fn_case_lock_accepted() OWNER TO gamut_owner;
ALTER FUNCTION public.trg_fn_execution_immutability() OWNER TO gamut_owner;
ALTER FUNCTION public.trg_fn_experiment_insert_guard() OWNER TO gamut_owner;
ALTER FUNCTION public.trg_fn_experiment_update_guard() OWNER TO gamut_owner;
ALTER FUNCTION public.trg_fn_audit_immutability() OWNER TO gamut_owner;
ALTER FUNCTION public.trg_fn_finding_label_immutability() OWNER TO gamut_owner;
ALTER FUNCTION public._gamut_finding_matches_case(BIGINT, BIGINT, TEXT) OWNER TO gamut_owner;
ALTER FUNCTION public.trg_fn_match_validate_differential() OWNER TO gamut_owner;
