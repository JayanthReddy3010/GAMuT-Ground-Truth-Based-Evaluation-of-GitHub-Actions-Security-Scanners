"""Security, upload deletion, promotion, audit immutability, and job concurrency tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError, ProgrammingError


def test_role_isolation_and_audit_immutability(
    admin_engine: Engine, app_engine: Engine
) -> None:
    h = "5" * 64
    with admin_engine.begin() as conn:
        wf = conn.execute(
            text(
                "INSERT INTO public.workflow (part, licence, file_hash, normalised_hash, valid) "
                "VALUES ('A', 'MIT', :h, :h, true) RETURNING id"
            ),
            {"h": h},
        ).scalar_one()
        v1 = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, content_hash, storage_path) "
                "VALUES (:wf, 'hardened', :h, 'h.yml') RETURNING id"
            ),
            {"wf": wf, "h": h},
        ).scalar_one()
        cid = conn.execute(
            text(
                "INSERT INTO public.\"case\" "
                "(workflow_id, class, operator_id, target_path, expected_file, line_start, line_end, "
                "region, original_value, mutated_value, explanation, mutant_variant_id, twin_variant_id, "
                "hardened_variant_id, validation, review_status) "
                "VALUES (:wf, 'injection', 'I1', 'p', 'ci.yml', 1, 2, 'r', 'a', 'b', 'e', :v, :v, :v, "
                "jsonb_build_object('valid', true), 'accepted') RETURNING id"
            ),
            {"wf": wf, "v": v1},
        ).scalar_one()
        aid = conn.execute(
            text(
                "INSERT INTO public.audit "
                "(case_id, reviewer, revision, realistic, weakness_present, twin_clean, sampling_seed) "
                "VALUES (:cid, 'R1', 1, 'yes', 'yes', 'yes', 42) RETURNING id"
            ),
            {"cid": cid},
        ).scalar_one()

    with app_engine.connect() as conn:
        # Cannot SET ROLE gamut_owner
        with pytest.raises(ProgrammingError):
            conn.execute(text("SET ROLE gamut_owner"))
        conn.rollback()

        # Cannot direct INSERT benchmark experiment
        with pytest.raises(DBAPIError):
            conn.execute(
                text(
                    "INSERT INTO public.experiment (source, manifest, manifest_hash) "
                    "VALUES ('benchmark', '{}'::jsonb, :h)"
                ),
                {"h": h},
            )
        conn.rollback()

        # Cannot DELETE protected Part A workflow or reclassify to upload
        with pytest.raises(ProgrammingError):
            conn.execute(text("DELETE FROM public.workflow WHERE id = :wf"), {"wf": wf})
        conn.rollback()
        with pytest.raises(DBAPIError):
            conn.execute(
                text("SELECT public.gamut_delete_upload_workflow(:wf)"), {"wf": wf}
            )
        conn.rollback()

        # Cannot direct UPDATE audit raw submission
        with pytest.raises(ProgrammingError):
            conn.execute(text("UPDATE public.audit SET realistic = 'no' WHERE id = :aid"), {"aid": aid})
        conn.rollback()

        # Controlled adjudication works once for R3 and rejects second call
        conn.execute(
            text("SELECT public.gamut_adjudicate_audit(:aid, 'R3', 'yes', 'yes', 'yes')"),
            {"aid": aid},
        )
        conn.commit()
        with pytest.raises(DBAPIError):
            conn.execute(
                text("SELECT public.gamut_adjudicate_audit(:aid, 'R3', 'no', 'no', 'no')"),
                {"aid": aid},
            )
        conn.rollback()


def test_upload_deletion_cascade_and_promotion_idempotency(
    admin_engine: Engine, app_engine: Engine
) -> None:
    h = "6" * 64
    with admin_engine.begin() as conn:
        # Upload workflow + upload experiment -> deletes cleanly
        up_wf = conn.execute(
            text(
                "INSERT INTO public.workflow (part, file_hash, normalised_hash, valid) "
                "VALUES ('upload', :h, :h, true) RETURNING id"
            ),
            {"h": h},
        ).scalar_one()
        up_v = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, content_hash, storage_path) "
                "VALUES (:wf, 'original', :h, 'u.yml') RETURNING id"
            ),
            {"wf": up_wf, "h": h},
        ).scalar_one()
        sid = conn.execute(
            text(
                "INSERT INTO public.scanner (name, version, image_digest, config_hash, adapter_version) "
                "VALUES ('zizmor', '1.0', 'sha256:1', :h, '1') RETURNING id"
            ),
            {"h": h},
        ).scalar_one()
        up_exp = conn.execute(
            text(
                "INSERT INTO public.experiment (source, manifest, manifest_hash) "
                "VALUES ('upload', CAST(:m AS jsonb), :h) RETURNING id"
            ),
            {"m": f'{{"workflow_ids":[{up_wf}],"scanner_ids":[{sid}]}}', "h": h},
        ).scalar_one()
        conn.execute(
            text("SELECT public.gamut_claim_execution(:exp, :sid, :v, :h, :h, 'w1', 60)"),
            {"exp": up_exp, "sid": sid, "v": up_v, "h": h},
        )

    with app_engine.begin() as conn:
        deleted = conn.execute(
            text("SELECT public.gamut_delete_upload_workflow(:wf)"), {"wf": up_wf}
        ).scalar_one()
        assert deleted is True

    # Part A interactive promotion + idempotency
    h2 = "7" * 64
    with admin_engine.begin() as conn:
        wf = conn.execute(
            text(
                "INSERT INTO public.workflow (part, licence, file_hash, normalised_hash, valid) "
                "VALUES ('A', 'MIT', :h, :h, true) RETURNING id"
            ),
            {"h": h2},
        ).scalar_one()
        vh = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, content_hash, storage_path) "
                "VALUES (:wf, 'hardened', :h, 'h.yml') RETURNING id"
            ),
            {"wf": wf, "h": h2},
        ).scalar_one()
        vm = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, parent_id, content_hash, storage_path) "
                "VALUES (:wf, 'mutant', :p, :h, 'm.yml') RETURNING id"
            ),
            {"wf": wf, "p": vh, "h": h2},
        ).scalar_one()
        vt = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, parent_id, content_hash, storage_path) "
                "VALUES (:wf, 'twin', :p, :h, 't.yml') RETURNING id"
            ),
            {"wf": wf, "p": vh, "h": h2},
        ).scalar_one()
        cid = conn.execute(
            text(
                "INSERT INTO public.\"case\" "
                "(workflow_id, class, operator_id, target_path, expected_file, line_start, line_end, "
                "region, original_value, mutated_value, explanation, mutant_variant_id, twin_variant_id, "
                "hardened_variant_id, validation, review_status) "
                "VALUES (:wf, 'injection', 'I1', 'p', 'ci.yml', 1, 2, 'r', 'a', 'b', 'e', :vm, :vt, :vh, "
                "jsonb_build_object('valid', true), 'accepted') RETURNING id"
            ),
            {"wf": wf, "vm": vm, "vt": vt, "vh": vh},
        ).scalar_one()
        i_exp = conn.execute(
            text(
                "INSERT INTO public.experiment (source, manifest, manifest_hash) "
                "VALUES ('interactive', CAST(:m AS jsonb), :h) RETURNING id"
            ),
            {
                "m": f'{{"workflow_ids":[{wf}],"case_ids":[{cid}],"scanner_ids":[{sid}]}}',
                "h": h2,
            },
        ).scalar_one()
        for v in (vm, vh, vt):
            ex_id = conn.execute(
                text("SELECT public.gamut_claim_execution(:exp, :sid, :v, :h, :h, 'w1', 60)"),
                {"exp": i_exp, "sid": sid, "v": v, "h": h2},
            ).scalar_one()
            conn.execute(
                text("SELECT public.gamut_complete_execution(:ex, 'w1', 'completed_zero_findings', 0, 10, 1, :h)"),
                {"ex": ex_id, "h": h2},
            )

    with app_engine.begin() as conn:
        b1 = conn.execute(
            text("SELECT public.gamut_promote_experiment(:exp, ARRAY[:cid]::bigint[], 'R1')"),
            {"exp": i_exp, "cid": cid},
        ).scalar_one()
        b2 = conn.execute(
            text("SELECT public.gamut_promote_experiment(:exp, ARRAY[:cid]::bigint[], 'R1')"),
            {"exp": i_exp, "cid": cid},
        ).scalar_one()
        assert b1 == b2


def test_job_queue_skip_locked_concurrency(app_engine: Engine) -> None:
    with app_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO public.job (type, payload) "
                "VALUES ('scan_case', jsonb_build_object('a', 1)), "
                "('scan_case', jsonb_build_object('a', 2))"
            )
        )

    def _claim_job(worker: str) -> int:
        with app_engine.begin() as conn:
            jid = conn.execute(
                text(
                    "UPDATE public.job SET state = 'running', locked_by = :w "
                    "WHERE id = ("
                    "  SELECT id FROM public.job WHERE state = 'queued' "
                    "  ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED"
                    ") RETURNING id"
                ),
                {"w": worker},
            ).scalar_one()
            return jid

    with ThreadPoolExecutor(max_workers=2) as pool:
        claimed = list(pool.map(_claim_job, ["w1", "w2"]))

    assert len(set(claimed)) == 2
