-- Owner-controlled SECURITY DEFINER functions for GAMuT (Revision 12.2)

-- 1. Claim execution attempt (Revision 12.2 Correction A + hash validation)
CREATE OR REPLACE FUNCTION public.gamut_claim_execution(
  p_experiment_id BIGINT,
  p_scanner_id    BIGINT,
  p_variant_id    BIGINT,
  p_input_hash    CHAR(64),
  p_config_hash   CHAR(64),
  p_worker_id     TEXT,
  p_lease_seconds INT,
  p_batch_id      UUID DEFAULT NULL
) RETURNS BIGINT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_canon        RECORD;
  v_next_attempt INT;
  v_new_id       BIGINT;
  v_wf_id        BIGINT;
  v_manifest     JSONB;
BEGIN
  IF p_input_hash IS NULL OR length(btrim(p_input_hash)) <> 64 THEN
    RAISE EXCEPTION 'p_input_hash must be a 64-char SHA-256 hex digest';
  END IF;
  IF p_config_hash IS NULL OR length(btrim(p_config_hash)) <> 64 THEN
    RAISE EXCEPTION 'p_config_hash must be a 64-char SHA-256 hex digest';
  END IF;
  IF p_lease_seconds IS NULL OR p_lease_seconds <= 0 THEN
    RAISE EXCEPTION 'p_lease_seconds must be positive';
  END IF;
  IF p_worker_id IS NULL OR length(btrim(p_worker_id)) = 0 THEN
    RAISE EXCEPTION 'p_worker_id must be non-empty';
  END IF;

  SELECT manifest INTO v_manifest FROM public.experiment WHERE id = p_experiment_id;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Unknown experiment %', p_experiment_id;
  END IF;
  SELECT workflow_id INTO v_wf_id FROM public.variant WHERE id = p_variant_id;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Unknown variant %', p_variant_id;
  END IF;
  IF NOT (v_manifest->'scanner_ids' @> to_jsonb(p_scanner_id))
     OR NOT (v_manifest->'workflow_ids' @> to_jsonb(v_wf_id)) THEN
    RAISE EXCEPTION 'Unauthorized scanner % or workflow % for experiment %',
      p_scanner_id, v_wf_id, p_experiment_id;
  END IF;

  PERFORM pg_advisory_xact_lock(
    hashtextextended(p_experiment_id::text || ':' || p_scanner_id::text || ':' || p_variant_id::text, 0)
  );

  SELECT id, status, worker_id, lease_expires_at, input_hash, config_hash
    INTO v_canon
    FROM public.execution
   WHERE experiment_id = p_experiment_id
     AND scanner_id    = p_scanner_id
     AND variant_id    = p_variant_id
     AND is_canonical  = TRUE
   FOR UPDATE;

  IF FOUND THEN
    IF v_canon.status = 'incomplete' AND v_canon.lease_expires_at > now() THEN
      IF v_canon.worker_id = p_worker_id THEN
        IF v_canon.input_hash <> p_input_hash OR v_canon.config_hash <> p_config_hash THEN
          RAISE EXCEPTION 'Idempotent reuse mismatch: input_hash or config_hash differs on execution %', v_canon.id;
        END IF;
        RETURN v_canon.id;
      END IF;
      RAISE EXCEPTION 'Active execution % held by another worker until %',
        v_canon.id, v_canon.lease_expires_at;
    END IF;
    RAISE EXCEPTION 'Canonical execution % already exists in status %; use gamut_retry_execution if retryable',
      v_canon.id, v_canon.status;
  END IF;

  SELECT COALESCE(MAX(attempt_number), 0) + 1
    INTO v_next_attempt
    FROM public.execution
   WHERE experiment_id = p_experiment_id
     AND scanner_id    = p_scanner_id
     AND variant_id    = p_variant_id;

  INSERT INTO public.execution (
    experiment_id, scanner_id, variant_id, attempt_number, is_canonical,
    worker_id, lease_expires_at, batch_id, input_hash, config_hash, status
  ) VALUES (
    p_experiment_id, p_scanner_id, p_variant_id, v_next_attempt, TRUE,
    p_worker_id, now() + make_interval(secs => p_lease_seconds),
    p_batch_id, p_input_hash, p_config_hash, 'incomplete'
  )
  RETURNING id INTO v_new_id;

  RETURN v_new_id;
END;
$$;

-- 2. Heartbeat active execution lease
CREATE OR REPLACE FUNCTION public.gamut_heartbeat_execution(
  p_execution_id  BIGINT,
  p_worker_id     TEXT,
  p_lease_seconds INT
) RETURNS TIMESTAMPTZ
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_row     RECORD;
  v_new_exp TIMESTAMPTZ;
BEGIN
  IF p_lease_seconds IS NULL OR p_lease_seconds <= 0 THEN
    RAISE EXCEPTION 'p_lease_seconds must be positive';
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
    RAISE EXCEPTION 'Lease for execution % has already expired', p_execution_id;
  END IF;

  v_new_exp := now() + make_interval(secs => p_lease_seconds);
  UPDATE public.execution SET lease_expires_at = v_new_exp WHERE id = p_execution_id;
  RETURN v_new_exp;
END;
$$;

-- 3. Complete active execution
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
  IF p_status NOT IN ('completed_with_findings', 'completed_zero_findings',
                      'unsupported', 'skipped', 'failed', 'timed_out') THEN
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

-- 4. Retry failed/timed-out or recover expired incomplete execution
CREATE OR REPLACE FUNCTION public.gamut_retry_execution(
  p_experiment_id BIGINT,
  p_scanner_id    BIGINT,
  p_variant_id    BIGINT,
  p_worker_id     TEXT,
  p_lease_seconds INT
) RETURNS BIGINT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_canon        RECORD;
  v_next_attempt INT;
  v_new_id       BIGINT;
BEGIN
  IF p_lease_seconds IS NULL OR p_lease_seconds <= 0 THEN
    RAISE EXCEPTION 'p_lease_seconds must be positive';
  END IF;
  IF p_worker_id IS NULL OR length(btrim(p_worker_id)) = 0 THEN
    RAISE EXCEPTION 'p_worker_id must be non-empty';
  END IF;

  PERFORM pg_advisory_xact_lock(
    hashtextextended(p_experiment_id::text || ':' || p_scanner_id::text || ':' || p_variant_id::text, 0)
  );

  SELECT id, status, worker_id, lease_expires_at, input_hash, config_hash, batch_id
    INTO v_canon
    FROM public.execution
   WHERE experiment_id = p_experiment_id
     AND scanner_id    = p_scanner_id
     AND variant_id    = p_variant_id
     AND is_canonical  = TRUE
   FOR UPDATE;

  IF NOT FOUND THEN
    RAISE EXCEPTION 'No canonical execution exists to retry; use gamut_claim_execution';
  END IF;

  IF v_canon.status IN ('completed_with_findings', 'completed_zero_findings', 'unsupported', 'skipped') THEN
    RAISE EXCEPTION 'Cannot retry terminal non-failure execution % (status=%)', v_canon.id, v_canon.status;
  END IF;

  IF v_canon.status = 'incomplete' AND v_canon.lease_expires_at > now() THEN
    IF v_canon.worker_id = p_worker_id THEN
      RETURN v_canon.id;
    END IF;
    RAISE EXCEPTION 'Cannot interrupt active execution % held until %', v_canon.id, v_canon.lease_expires_at;
  END IF;

  UPDATE public.execution SET is_canonical = FALSE WHERE id = v_canon.id;

  SELECT COALESCE(MAX(attempt_number), 0) + 1
    INTO v_next_attempt
    FROM public.execution
   WHERE experiment_id = p_experiment_id
     AND scanner_id    = p_scanner_id
     AND variant_id    = p_variant_id;

  INSERT INTO public.execution (
    experiment_id, scanner_id, variant_id, attempt_number, is_canonical,
    worker_id, lease_expires_at, batch_id, input_hash, config_hash, status
  ) VALUES (
    p_experiment_id, p_scanner_id, p_variant_id, v_next_attempt, TRUE,
    p_worker_id, now() + make_interval(secs => p_lease_seconds),
    v_canon.batch_id, v_canon.input_hash, v_canon.config_hash, 'incomplete'
  )
  RETURNING id INTO v_new_id;

  RETURN v_new_id;
END;
$$;

-- 5. Create benchmark experiment
CREATE OR REPLACE FUNCTION public.gamut_create_benchmark_experiment(
  p_manifest      JSONB,
  p_manifest_hash CHAR(64)
) RETURNS BIGINT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_id BIGINT;
BEGIN
  INSERT INTO public.experiment (source, manifest, manifest_hash)
  VALUES ('benchmark', p_manifest, p_manifest_hash)
  ON CONFLICT (manifest_hash) DO NOTHING
  RETURNING id INTO v_id;

  IF v_id IS NULL THEN
    SELECT id INTO v_id FROM public.experiment WHERE manifest_hash = p_manifest_hash;
  END IF;
  RETURN v_id;
END;
$$;

-- 6. Atomic subset promotion from interactive -> benchmark
CREATE OR REPLACE FUNCTION public.gamut_promote_experiment(
  p_orig_id  BIGINT,
  p_case_ids BIGINT[],
  p_approver TEXT
) RETURNS BIGINT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_orig          RECORD;
  v_existing_id   BIGINT;
  v_sorted_req    BIGINT[];
  v_existing_cids BIGINT[];
  v_bench_id      BIGINT;
  v_invalid_cnt   INT;
  v_exec_map      JSONB := '{}'::jsonb;
  v_find_map      JSONB := '{}'::jsonb;
  v_match_map     JSONB := '{}'::jsonb;
  v_rec           RECORD;
  v_new_exec_id   BIGINT;
  v_frec          RECORD;
  v_new_find_id   BIGINT;
  v_mrec          RECORD;
  v_new_match_id  BIGINT;
  v_wf_ids        BIGINT[];
  v_scanner_ids   BIGINT[];
  v_manifest      JSONB;
  v_manifest_hash CHAR(64);
BEGIN
  IF p_case_ids IS NULL OR array_length(p_case_ids, 1) IS NULL THEN
    RAISE EXCEPTION 'p_case_ids must be non-empty';
  END IF;
  SELECT ARRAY(SELECT DISTINCT unnest(p_case_ids) ORDER BY 1) INTO v_sorted_req;

  SELECT * INTO v_orig FROM public.experiment WHERE id = p_orig_id FOR UPDATE;
  IF NOT FOUND OR v_orig.source <> 'interactive' THEN
    RAISE EXCEPTION 'Experiment % is not a promotable interactive experiment', p_orig_id;
  END IF;

  IF v_orig.promoted_at IS NOT NULL THEN
    SELECT id, ARRAY(SELECT jsonb_array_elements_text(manifest->'case_ids')::bigint ORDER BY 1)
      INTO v_existing_id, v_existing_cids
      FROM public.experiment WHERE promoted_from_experiment_id = p_orig_id;
    IF v_existing_cids = v_sorted_req THEN
      RETURN v_existing_id;
    END IF;
    RAISE EXCEPTION 'Experiment % already promoted with a different case subset', p_orig_id;
  END IF;

  -- Validate every requested case strictly
  SELECT COUNT(*) INTO v_invalid_cnt
    FROM unnest(v_sorted_req) AS req_id
    LEFT JOIN public."case" c ON c.id = req_id
    LEFT JOIN public.workflow w ON w.id = c.workflow_id
   WHERE c.id IS NULL
      OR w.part NOT IN ('A', 'synthetic')
      OR c.review_status <> 'accepted'
      OR COALESCE(c.validation->>'valid', 'false') <> 'true'
      OR (w.part = 'A' AND COALESCE(w.licence, '') NOT IN ('MIT', 'Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause'))
      OR NOT (v_orig.manifest->'case_ids' @> to_jsonb(req_id));
  IF v_invalid_cnt > 0 THEN
    RAISE EXCEPTION 'Promotion rejected: % requested case(s) failed eligibility/licence/validation', v_invalid_cnt;
  END IF;

  SELECT ARRAY(SELECT DISTINCT c.workflow_id FROM public."case" c WHERE c.id = ANY(v_sorted_req) ORDER BY 1),
         ARRAY(SELECT jsonb_array_elements_text(v_orig.manifest->'scanner_ids')::bigint ORDER BY 1)
    INTO v_wf_ids, v_scanner_ids;

  -- Check no incomplete/failed/timed_out canonical executions for evaluable scanners
  IF EXISTS (
    SELECT 1
      FROM public."case" c
      CROSS JOIN unnest(v_scanner_ids) AS sid
      LEFT JOIN public.capability cap ON cap.scanner_id = sid AND cap.class = c.class
      JOIN public.execution ex ON ex.experiment_id = p_orig_id AND ex.scanner_id = sid
        AND ex.variant_id IN (c.mutant_variant_id, c.hardened_variant_id, c.twin_variant_id)
        AND ex.is_canonical = TRUE
     WHERE c.id = ANY(v_sorted_req)
       AND COALESCE(cap.level, 'no') IN ('yes', 'partial')
       AND ex.status IN ('failed', 'timed_out', 'incomplete')
  ) THEN
    RAISE EXCEPTION 'Promotion rejected: incomplete/failed/timed_out canonical execution exists';
  END IF;

  v_manifest := jsonb_build_object(
    'promoted_from_experiment_id', p_orig_id,
    'workflow_ids', to_jsonb(v_wf_ids),
    'case_ids', to_jsonb(v_sorted_req),
    'scanner_ids', to_jsonb(v_scanner_ids),
    'promoted_by', p_approver
  );
  v_manifest_hash := encode(sha256(convert_to(v_manifest::text, 'UTF8')), 'hex');

  INSERT INTO public.experiment (source, manifest, manifest_hash, promoted_from_experiment_id)
  VALUES ('benchmark', v_manifest, v_manifest_hash, p_orig_id)
  RETURNING id INTO v_bench_id;

  -- Deduplicate and copy shared canonical executions
  FOR v_rec IN
    SELECT DISTINCT ex.*
      FROM public."case" c
      JOIN public.execution ex ON ex.experiment_id = p_orig_id
        AND ex.variant_id IN (c.mutant_variant_id, c.hardened_variant_id, c.twin_variant_id)
        AND ex.is_canonical = TRUE
     WHERE c.id = ANY(v_sorted_req)
     ORDER BY ex.id
  LOOP
    INSERT INTO public.execution (
      experiment_id, scanner_id, variant_id, attempt_number, is_canonical,
      batch_id, batch_raw_output_hash, input_hash, config_hash, status,
      exit_code, runtime_ms, files_analysed, raw_output_hash, error, started_at
    ) VALUES (
      v_bench_id, v_rec.scanner_id, v_rec.variant_id, 1, TRUE,
      v_rec.batch_id, v_rec.batch_raw_output_hash, v_rec.input_hash, v_rec.config_hash,
      v_rec.status, v_rec.exit_code, v_rec.runtime_ms, v_rec.files_analysed,
      v_rec.raw_output_hash, v_rec.error, v_rec.started_at
    ) RETURNING id INTO v_new_exec_id;

    v_exec_map := jsonb_set(v_exec_map, ARRAY[v_rec.id::text], to_jsonb(v_new_exec_id));

    FOR v_frec IN SELECT * FROM public.finding WHERE execution_id = v_rec.id ORDER BY id LOOP
      INSERT INTO public.finding (
        execution_id, scanner_id, rule_id, mapped_class, file,
        line_start, line_end, severity, confidence, message, raw
      ) VALUES (
        v_new_exec_id, v_frec.scanner_id, v_frec.rule_id, v_frec.mapped_class, v_frec.file,
        v_frec.line_start, v_frec.line_end, v_frec.severity, v_frec.confidence,
        v_frec.message, v_frec.raw
      ) RETURNING id INTO v_new_find_id;
      v_find_map := jsonb_set(v_find_map, ARRAY[v_frec.id::text], to_jsonb(v_new_find_id));
    END LOOP;
  END LOOP;

  -- Remap matches
  FOR v_mrec IN
    SELECT * FROM public.match
     WHERE experiment_id = p_orig_id AND case_id = ANY(v_sorted_req) ORDER BY id
  LOOP
    INSERT INTO public.match (
      experiment_id, case_id, scanner_id, outcome, tolerance_used,
      mutant_execution_id, hardened_execution_id, twin_execution_id,
      matched_finding_id, hardened_matching_finding_id, twin_matching_finding_id
    ) VALUES (
      v_bench_id, v_mrec.case_id, v_mrec.scanner_id, v_mrec.outcome, v_mrec.tolerance_used,
      (v_exec_map->>(v_mrec.mutant_execution_id::text))::bigint,
      (v_exec_map->>(v_mrec.hardened_execution_id::text))::bigint,
      (v_exec_map->>(v_mrec.twin_execution_id::text))::bigint,
      (v_find_map->>(v_mrec.matched_finding_id::text))::bigint,
      (v_find_map->>(v_mrec.hardened_matching_finding_id::text))::bigint,
      (v_find_map->>(v_mrec.twin_matching_finding_id::text))::bigint
    ) RETURNING id INTO v_new_match_id;
    v_match_map := jsonb_set(v_match_map, ARRAY[v_mrec.id::text], to_jsonb(v_new_match_id));
  END LOOP;

  UPDATE public.experiment
     SET promoted_at = now(),
         promotion_log = jsonb_build_object(
           'benchmark_experiment_id', v_bench_id,
           'case_ids', to_jsonb(v_sorted_req),
           'approver', p_approver,
           'exec_map', v_exec_map,
           'finding_map', v_find_map,
           'match_map', v_match_map
         )
   WHERE id = p_orig_id;

  RETURN v_bench_id;
END;
$$;

-- 7. Secure upload deletion (Revision 12 Section 10)
CREATE OR REPLACE FUNCTION public.gamut_delete_upload_workflow(p_workflow_id BIGINT)
RETURNS BOOLEAN
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_part       TEXT;
  v_exp_ids    BIGINT[];
  v_multi_cnt  INT;
  v_running    INT;
BEGIN
  SELECT part INTO v_part FROM public.workflow WHERE id = p_workflow_id FOR UPDATE;
  IF NOT FOUND THEN
    RETURN FALSE;
  END IF;
  IF v_part <> 'upload' THEN
    RAISE EXCEPTION 'Protected workflow % (part=%) cannot be deleted', p_workflow_id, v_part;
  END IF;

  SELECT ARRAY(
    SELECT id FROM public.experiment
     WHERE manifest->'workflow_ids' @> to_jsonb(p_workflow_id)
  ) INTO v_exp_ids;

  IF array_length(v_exp_ids, 1) IS NOT NULL THEN
    IF EXISTS (SELECT 1 FROM public.experiment WHERE id = ANY(v_exp_ids) AND source <> 'upload') THEN
      RAISE EXCEPTION 'Cannot delete workflow % referenced by non-upload experiment', p_workflow_id;
    END IF;
    SELECT COUNT(*) INTO v_multi_cnt
      FROM public.experiment
     WHERE id = ANY(v_exp_ids)
       AND jsonb_array_length(manifest->'workflow_ids') > 1;
    IF v_multi_cnt > 0 THEN
      RAISE EXCEPTION 'Cannot delete workflow %: referenced by multi-workflow upload experiment', p_workflow_id;
    END IF;
    SELECT COUNT(*) INTO v_running
      FROM public.job WHERE experiment_id = ANY(v_exp_ids) AND state = 'running';
    IF v_running > 0 THEN
      RAISE EXCEPTION 'Cannot delete workflow % while % job(s) are running', p_workflow_id, v_running;
    END IF;
    DELETE FROM public.job WHERE experiment_id = ANY(v_exp_ids);
    DELETE FROM public.experiment WHERE id = ANY(v_exp_ids);
  END IF;

  DELETE FROM public.workflow WHERE id = p_workflow_id AND part = 'upload';
  RETURN TRUE;
END;
$$;

-- 8. Controlled R3 adjudication functions
CREATE OR REPLACE FUNCTION public.gamut_adjudicate_audit(
  p_audit_id               BIGINT,
  p_adjudicator            TEXT,
  p_final_realistic        TEXT,
  p_final_weakness_present TEXT,
  p_final_twin_clean       TEXT
) RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_row RECORD;
BEGIN
  IF p_adjudicator <> 'R3' THEN
    RAISE EXCEPTION 'Unauthorized adjudicator %', p_adjudicator;
  END IF;
  SELECT * INTO v_row FROM public.audit WHERE id = p_audit_id FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Unknown audit %', p_audit_id;
  END IF;
  IF v_row.adjudicated_by IS NOT NULL THEN
    RAISE EXCEPTION 'Audit % already adjudicated', p_audit_id;
  END IF;
  UPDATE public.audit
     SET final_realistic = p_final_realistic,
         final_weakness_present = p_final_weakness_present,
         final_twin_clean = p_final_twin_clean,
         adjudicated_by = p_adjudicator,
         adjudicated_at = now()
   WHERE id = p_audit_id;
END;
$$;

CREATE OR REPLACE FUNCTION public.gamut_adjudicate_finding_label(
  p_finding_label_id BIGINT,
  p_adjudicator      TEXT,
  p_final_label      TEXT
) RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
DECLARE
  v_row RECORD;
BEGIN
  IF p_adjudicator <> 'R3' THEN
    RAISE EXCEPTION 'Unauthorized adjudicator %', p_adjudicator;
  END IF;
  SELECT * INTO v_row FROM public.finding_label WHERE id = p_finding_label_id FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'Unknown finding_label %', p_finding_label_id;
  END IF;
  IF v_row.adjudicated_by IS NOT NULL THEN
    RAISE EXCEPTION 'Finding label % already adjudicated', p_finding_label_id;
  END IF;
  UPDATE public.finding_label
     SET final_label = p_final_label,
         adjudicated_by = p_adjudicator,
         adjudicated_at = now()
   WHERE id = p_finding_label_id;
END;
$$;

-- Ownership and strict EXECUTE grants
ALTER FUNCTION public.gamut_claim_execution(BIGINT, BIGINT, BIGINT, CHAR(64), CHAR(64), TEXT, INT, UUID) OWNER TO gamut_owner;
ALTER FUNCTION public.gamut_heartbeat_execution(BIGINT, TEXT, INT) OWNER TO gamut_owner;
ALTER FUNCTION public.gamut_complete_execution(BIGINT, TEXT, TEXT, INT, INT, INT, CHAR(64), CHAR(64), TEXT) OWNER TO gamut_owner;
ALTER FUNCTION public.gamut_retry_execution(BIGINT, BIGINT, BIGINT, TEXT, INT) OWNER TO gamut_owner;
ALTER FUNCTION public.gamut_create_benchmark_experiment(JSONB, CHAR(64)) OWNER TO gamut_owner;
ALTER FUNCTION public.gamut_promote_experiment(BIGINT, BIGINT[], TEXT) OWNER TO gamut_owner;
ALTER FUNCTION public.gamut_delete_upload_workflow(BIGINT) OWNER TO gamut_owner;
ALTER FUNCTION public.gamut_adjudicate_audit(BIGINT, TEXT, TEXT, TEXT, TEXT) OWNER TO gamut_owner;
ALTER FUNCTION public.gamut_adjudicate_finding_label(BIGINT, TEXT, TEXT) OWNER TO gamut_owner;

REVOKE ALL ON FUNCTION public.gamut_claim_execution(BIGINT, BIGINT, BIGINT, CHAR(64), CHAR(64), TEXT, INT, UUID) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.gamut_heartbeat_execution(BIGINT, TEXT, INT) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.gamut_complete_execution(BIGINT, TEXT, TEXT, INT, INT, INT, CHAR(64), CHAR(64), TEXT) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.gamut_retry_execution(BIGINT, BIGINT, BIGINT, TEXT, INT) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.gamut_create_benchmark_experiment(JSONB, CHAR(64)) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.gamut_promote_experiment(BIGINT, BIGINT[], TEXT) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.gamut_delete_upload_workflow(BIGINT) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.gamut_adjudicate_audit(BIGINT, TEXT, TEXT, TEXT, TEXT) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.gamut_adjudicate_finding_label(BIGINT, TEXT, TEXT) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION public.gamut_claim_execution(BIGINT, BIGINT, BIGINT, CHAR(64), CHAR(64), TEXT, INT, UUID) TO gamut_app;
GRANT EXECUTE ON FUNCTION public.gamut_heartbeat_execution(BIGINT, TEXT, INT) TO gamut_app;
GRANT EXECUTE ON FUNCTION public.gamut_complete_execution(BIGINT, TEXT, TEXT, INT, INT, INT, CHAR(64), CHAR(64), TEXT) TO gamut_app;
GRANT EXECUTE ON FUNCTION public.gamut_retry_execution(BIGINT, BIGINT, BIGINT, TEXT, INT) TO gamut_app;
GRANT EXECUTE ON FUNCTION public.gamut_create_benchmark_experiment(JSONB, CHAR(64)) TO gamut_app;
GRANT EXECUTE ON FUNCTION public.gamut_promote_experiment(BIGINT, BIGINT[], TEXT) TO gamut_app;
GRANT EXECUTE ON FUNCTION public.gamut_delete_upload_workflow(BIGINT) TO gamut_app;
GRANT EXECUTE ON FUNCTION public.gamut_adjudicate_audit(BIGINT, TEXT, TEXT, TEXT, TEXT) TO gamut_app;
GRANT EXECUTE ON FUNCTION public.gamut_adjudicate_finding_label(BIGINT, TEXT, TEXT) TO gamut_app;
