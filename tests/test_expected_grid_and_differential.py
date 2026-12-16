"""Expected-grid classification and 8-state differential evidence tests (PostgreSQL 16)."""

from __future__ import annotations

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

EXPECTED_GRID_SQL = """
WITH expected_grid AS (
  SELECT c.id AS case_id, c.class, s.id AS scanner_id, cap.level AS cap_level,
         c.mutant_variant_id, c.hardened_variant_id, c.twin_variant_id
  FROM public.experiment e
  JOIN public."case" c ON c.id = ANY(ARRAY(SELECT jsonb_array_elements_text(e.manifest->'case_ids')::bigint))
  JOIN public.workflow w ON w.id = c.workflow_id
  JOIN public.scanner s ON s.id = ANY(ARRAY(SELECT jsonb_array_elements_text(e.manifest->'scanner_ids')::bigint))
  LEFT JOIN public.capability cap ON cap.scanner_id = s.id AND cap.class = c.class
  WHERE e.id = :exp AND e.source = 'benchmark' AND w.part IN ('A', 'synthetic') AND c.review_status = 'accepted'
),
attempt_flags AS (
  SELECT ex.scanner_id, ex.variant_id, COUNT(*) > 0 AS has_any_attempt
  FROM public.execution ex WHERE ex.experiment_id = :exp GROUP BY ex.scanner_id, ex.variant_id
)
SELECT g.case_id,
  CASE
    WHEN g.cap_level IS NULL THEN 'missing_capability_metadata'
    WHEN g.cap_level = 'no' THEN 'not_evaluable_capability'
    WHEN 'failed' IN (ex_m.status, ex_h.status, ex_t.status) THEN 'failed'
    WHEN 'timed_out' IN (ex_m.status, ex_h.status, ex_t.status) THEN 'timed_out'
    WHEN 'incomplete' IN (ex_m.status, ex_h.status, ex_t.status) THEN 'incomplete'
    WHEN m.outcome = 'unsupported' OR 'unsupported' IN (ex_m.status, ex_h.status, ex_t.status) THEN 'scanner_unsupported'
    WHEN 'skipped' IN (ex_m.status, ex_h.status, ex_t.status) THEN 'intentionally_skipped'
    WHEN ex_m.id IS NULL AND ex_h.id IS NULL AND ex_t.id IS NULL
      AND NOT COALESCE(af_m.has_any_attempt, FALSE)
      AND NOT COALESCE(af_h.has_any_attempt, FALSE)
      AND NOT COALESCE(af_t.has_any_attempt, FALSE) THEN 'no_execution_attempts'
    WHEN (ex_m.id IS NULL AND COALESCE(af_m.has_any_attempt, FALSE))
      OR (ex_h.id IS NULL AND COALESCE(af_h.has_any_attempt, FALSE))
      OR (ex_t.id IS NULL AND COALESCE(af_t.has_any_attempt, FALSE)) THEN 'attempts_exist_no_canonical'
    WHEN ex_m.id IS NULL OR ex_h.id IS NULL OR ex_t.id IS NULL THEN 'partial_canonical_missing'
    WHEN m.id IS NULL THEN 'completed_missing_match'
    ELSE m.outcome
  END AS primary_classification
FROM expected_grid g
LEFT JOIN public.execution ex_m ON ex_m.experiment_id = :exp AND ex_m.scanner_id = g.scanner_id AND ex_m.variant_id = g.mutant_variant_id AND ex_m.is_canonical = TRUE
LEFT JOIN public.execution ex_h ON ex_h.experiment_id = :exp AND ex_h.scanner_id = g.scanner_id AND ex_h.variant_id = g.hardened_variant_id AND ex_h.is_canonical = TRUE
LEFT JOIN public.execution ex_t ON ex_t.experiment_id = :exp AND ex_t.scanner_id = g.scanner_id AND ex_t.variant_id = g.twin_variant_id AND ex_t.is_canonical = TRUE
LEFT JOIN attempt_flags af_m ON af_m.scanner_id = g.scanner_id AND af_m.variant_id = g.mutant_variant_id
LEFT JOIN attempt_flags af_h ON af_h.scanner_id = g.scanner_id AND af_h.variant_id = g.hardened_variant_id
LEFT JOIN attempt_flags af_t ON af_t.scanner_id = g.scanner_id AND af_t.variant_id = g.twin_variant_id
LEFT JOIN public.match m ON m.experiment_id = :exp AND m.case_id = g.case_id AND m.scanner_id = g.scanner_id AND m.tolerance_used = 'overlap'
"""


def _setup_case(admin_engine: Engine, *, cap_level: str | None = "yes"):
    h = "2" * 64
    with admin_engine.begin() as conn:
        wf = conn.execute(
            text(
                "INSERT INTO public.workflow (part, licence, file_hash, normalised_hash, valid) "
                "VALUES ('A', 'MIT', :h, :h, true) RETURNING id"
            ),
            {"h": h},
        ).scalar_one()
        orig = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, content_hash, storage_path) "
                "VALUES (:wf, 'original', :h, 'ci.yml') RETURNING id"
            ),
            {"wf": wf, "h": h},
        ).scalar_one()
        vh = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, parent_id, content_hash, storage_path) "
                "VALUES (:wf, 'hardened', :p, :h, 'h.yml') RETURNING id"
            ),
            {"wf": wf, "p": orig, "h": h},
        ).scalar_one()
        vm = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, parent_id, content_hash, storage_path) "
                "VALUES (:wf, 'mutant', :p, :h, 'm.yml') RETURNING id"
            ),
            {"wf": wf, "p": vh, "h": h},
        ).scalar_one()
        vt = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, parent_id, content_hash, storage_path) "
                "VALUES (:wf, 'twin', :p, :h, 't.yml') RETURNING id"
            ),
            {"wf": wf, "p": vh, "h": h},
        ).scalar_one()
        cid = conn.execute(
            text(
                "INSERT INTO public.\"case\" "
                "(workflow_id, class, operator_id, target_path, expected_file, line_start, line_end, "
                "region, original_value, mutated_value, explanation, mutant_variant_id, twin_variant_id, "
                "hardened_variant_id, validation, review_status) "
                "VALUES (:wf, 'injection', 'I1', 'jobs.build.steps[0]', '.github/workflows/ci.yml', 10, 12, "
                "'run', 'safe', 'unsafe', 'test', :vm, :vt, :vh, jsonb_build_object('valid', true), 'accepted') "
                "RETURNING id"
            ),
            {"wf": wf, "vm": vm, "vt": vt, "vh": vh},
        ).scalar_one()
        sid = conn.execute(
            text(
                "INSERT INTO public.scanner (name, version, image_digest, config_hash, adapter_version) "
                "VALUES ('zizmor', '1.0', 'sha256:1', :h, '1') RETURNING id"
            ),
            {"h": h},
        ).scalar_one()
        if cap_level is not None:
            conn.execute(
                text(
                    "INSERT INTO public.capability (scanner_id, class, level, rule_ids, evidence_ref) "
                    "VALUES (:sid, 'injection', :lvl, '[\"r1\"]'::jsonb, 'probe-1')"
                ),
                {"sid": sid, "lvl": cap_level},
            )
        exp = conn.execute(
            text(
                "SELECT public.gamut_create_benchmark_experiment(CAST(:m AS jsonb), :h)"
            ),
            {
                "m": f'{{"workflow_ids":[{wf}],"case_ids":[{cid}],"scanner_ids":[{sid}]}}',
                "h": h,
            },
        ).scalar_one()
    return exp, cid, sid, vm, vh, vt


def _complete_var(conn, exp: int, sid: int, var: int, status: str = "completed_zero_findings") -> int:
    h = "3" * 64
    ex_id = conn.execute(
        text("SELECT public.gamut_claim_execution(:exp, :sid, :var, :h, :h, 'w1', 60)"),
        {"exp": exp, "sid": sid, "var": var, "h": h},
    ).scalar_one()
    conn.execute(
        text(
            "SELECT public.gamut_complete_execution(:ex, 'w1', :st, 0, 50, 1, :h)"
        ),
        {"ex": ex_id, "st": status, "h": h},
    )
    return ex_id


def test_expected_grid_per_variant_historical_classification(admin_engine: Engine) -> None:
    exp, cid, sid, vm, vh, vt = _setup_case(admin_engine, cap_level="yes")
    h = "4" * 64

    # Mutant has failed(1) + completed(2), Twin has completed(1), Hardened has 0 attempts -> partial_canonical_missing
    with admin_engine.begin() as conn:
        ex_m1 = conn.execute(
            text("SELECT public.gamut_claim_execution(:exp, :sid, :var, :h, :h, 'w1', 60)"),
            {"exp": exp, "sid": sid, "var": vm, "h": h},
        ).scalar_one()
        conn.execute(
            text("SELECT public.gamut_complete_execution(:ex, 'w1', 'failed', 1, 5, 1, NULL)"),
            {"ex": ex_m1},
        )
        ex_m2 = conn.execute(
            text("SELECT public.gamut_retry_execution(:exp, :sid, :var, 'w1', 60)"),
            {"exp": exp, "sid": sid, "var": vm},
        ).scalar_one()
        conn.execute(
            text("SELECT public.gamut_complete_execution(:ex, 'w1', 'completed_zero_findings', 0, 10, 1, :h)"),
            {"ex": ex_m2, "h": h},
        )
        _complete_var(conn, exp, sid, vt, "completed_zero_findings")

        cls = conn.execute(text(EXPECTED_GRID_SQL), {"exp": exp}).all()
        assert cls == [(cid, "partial_canonical_missing")]


def test_differential_trigger_enforces_actual_findings(admin_engine: Engine) -> None:
    exp, cid, sid, vm, vh, vt = _setup_case(admin_engine, cap_level="yes")
    with admin_engine.begin() as conn:
        ex_m = _complete_var(conn, exp, sid, vm, "completed_with_findings")
        ex_h = _complete_var(conn, exp, sid, vh, "completed_zero_findings")
        ex_t = _complete_var(conn, exp, sid, vt, "completed_with_findings")

        fm = conn.execute(
            text(
                "INSERT INTO public.finding "
                "(execution_id, scanner_id, rule_id, mapped_class, file, line_start, line_end, message, raw) "
                "VALUES (:ex, :sid, 'r1', 'injection', '.github/workflows/ci.yml', 10, 11, 'inj', '{}'::jsonb) "
                "RETURNING id"
            ),
            {"ex": ex_m, "sid": sid},
        ).scalar_one()
        ft = conn.execute(
            text(
                "INSERT INTO public.finding "
                "(execution_id, scanner_id, rule_id, mapped_class, file, line_start, line_end, message, raw) "
                "VALUES (:ex, :sid, 'r1', 'injection', '.github/workflows/ci.yml', 10, 11, 'inj', '{}'::jsonb) "
                "RETURNING id"
            ),
            {"ex": ex_t, "sid": sid},
        ).scalar_one()

    # Fabricated correct_detection when twin also matched must fail
    with pytest.raises(DBAPIError):
        with admin_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO public.match "
                    "(experiment_id, case_id, scanner_id, outcome, tolerance_used, "
                    "mutant_execution_id, hardened_execution_id, twin_execution_id, matched_finding_id) "
                    "VALUES (:exp, :cid, :sid, 'correct_detection', 'overlap', :em, :eh, :et, :fm)"
                ),
                {"exp": exp, "cid": cid, "sid": sid, "em": ex_m, "eh": ex_h, "et": ex_t, "fm": fm},
            )

    # spurious_on_twin preserving both fm and ft succeeds
    with admin_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO public.match "
                "(experiment_id, case_id, scanner_id, outcome, tolerance_used, "
                "mutant_execution_id, hardened_execution_id, twin_execution_id, "
                "matched_finding_id, twin_matching_finding_id) "
                "VALUES (:exp, :cid, :sid, 'spurious_on_twin', 'overlap', :em, :eh, :et, :fm, :ft)"
            ),
            {"exp": exp, "cid": cid, "sid": sid, "em": ex_m, "eh": ex_h, "et": ex_t, "fm": fm, "ft": ft},
        )
