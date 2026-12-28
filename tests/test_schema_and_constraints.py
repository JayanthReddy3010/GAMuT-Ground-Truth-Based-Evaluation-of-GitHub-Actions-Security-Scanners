"""Schema, table, FK, unique, and CHECK constraint tests against PostgreSQL 16."""

from __future__ import annotations

import pytest
from sqlalchemy import Engine, inspect, text
from sqlalchemy.exc import IntegrityError

EXPECTED_TABLES = {
    "workflow",
    "variant",
    "case",
    "scanner",
    "capability",
    "rule_mapping",
    "execution",
    "finding",
    "match",
    "audit",
    "finding_label",
    "experiment",
    "job",
    "ai_call",
}


ADDITIVE_TABLES = {
    "finding_sample_item",  # Phase 7 (Part B finding-label queue)
    "promotion_audit_log",  # Phase 8 (atomic interactive promotion audit)
    "ai_advisory_assessment",  # Step 5 (Part B AI advisory review; e5f6a7b8c9d0)
    "ai_retrieval_chunk",  # Stage D (FTS + pgvector retrieval chunks; a7b8c9d0e1f2)
    "ai_upload_session",  # Stage E (session-scoped uploads; b8c9d0e1f2a3)
    "ai_upload_item",  # Stage E (b8c9d0e1f2a3)
    "ai_upload_chunk",  # Stage E (b8c9d0e1f2a3)
}


def test_all_14_tables_exist(admin_engine: Engine) -> None:
    insp = inspect(admin_engine)
    tables = set(insp.get_table_names(schema="public")) - {"alembic_version"}
    assert tables == EXPECTED_TABLES | ADDITIVE_TABLES


def test_check_constraints_reject_invalid_values(admin_engine: Engine) -> None:
    with admin_engine.connect() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    "INSERT INTO public.workflow (part, file_hash, normalised_hash, valid) "
                    "VALUES ('invalid_part', :h, :h, true)"
                ),
                {"h": "a" * 64},
            )
        conn.rollback()

        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    "INSERT INTO public.scanner (name, version, image_digest, config_hash, adapter_version) "
                    "VALUES ('zizmor', '1.0', 'sha256:1', :h, '1')"
                ),
                {"h": "b" * 64},
            )
            sid = conn.execute(text("SELECT id FROM public.scanner")).scalar_one()
            conn.execute(
                text(
                    "INSERT INTO public.capability (scanner_id, class, level, rule_ids, evidence_ref) "
                    "VALUES (:sid, 'injection', 'invalid_level', '[]'::jsonb, 'doc')"
                ),
                {"sid": sid},
            )
        conn.rollback()


def test_same_workflow_variant_lineage_and_match_simple_nulls(admin_engine: Engine) -> None:
    h = "a" * 64
    with admin_engine.begin() as conn:
        wf1 = conn.execute(
            text(
                "INSERT INTO public.workflow (part, file_hash, normalised_hash, valid) "
                "VALUES ('A', :h, :h, true) RETURNING id"
            ),
            {"h": h},
        ).scalar_one()
        wf2 = conn.execute(
            text(
                "INSERT INTO public.workflow (part, file_hash, normalised_hash, valid) "
                "VALUES ('A', :h, :h, true) RETURNING id"
            ),
            {"h": h},
        ).scalar_one()

        # MATCH SIMPLE allows NULL parent_id for original
        orig1 = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, parent_id, content_hash, storage_path) "
                "VALUES (:wf, 'original', NULL, :h, 'a.yml') RETURNING id"
            ),
            {"wf": wf1, "h": h},
        ).scalar_one()

        # Same-workflow parent succeeds
        conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, parent_id, content_hash, storage_path) "
                "VALUES (:wf, 'hardened', :pid, :h, 'b.yml')"
            ),
            {"wf": wf1, "pid": orig1, "h": h},
        )

    # Cross-workflow parent_id must fail at COMMIT (deferrable FK)
    with pytest.raises(IntegrityError):
        with admin_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO public.variant (workflow_id, kind, parent_id, content_hash, storage_path) "
                    "VALUES (:wf, 'hardened', :pid, :h, 'c.yml')"
                ),
                {"wf": wf2, "pid": orig1, "h": h},
            )


def test_completed_execution_requires_raw_output_hash(admin_engine: Engine) -> None:
    h = "c" * 64
    with admin_engine.begin() as conn:
        wf = conn.execute(
            text(
                "INSERT INTO public.workflow (part, file_hash, normalised_hash, valid) "
                "VALUES ('A', :h, :h, true) RETURNING id"
            ),
            {"h": h},
        ).scalar_one()
        var = conn.execute(
            text(
                "INSERT INTO public.variant (workflow_id, kind, content_hash, storage_path) "
                "VALUES (:wf, 'original', :h, 'a.yml') RETURNING id"
            ),
            {"wf": wf, "h": h},
        ).scalar_one()
        sid = conn.execute(
            text(
                "INSERT INTO public.scanner (name, version, image_digest, config_hash, adapter_version) "
                "VALUES ('zizmor', '1.0', 'sha256:1', :h, '1') RETURNING id"
            ),
            {"h": h},
        ).scalar_one()
        exp = conn.execute(
            text(
                "INSERT INTO public.experiment (source, manifest, manifest_hash) "
                "VALUES ('interactive', CAST(:m AS jsonb), :h) RETURNING id"
            ),
            {"m": f'{{"workflow_ids":[{wf}],"scanner_ids":[{sid}]}}', "h": h},
        ).scalar_one()

    with pytest.raises(IntegrityError):
        with admin_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO public.execution "
                    "(experiment_id, scanner_id, variant_id, input_hash, config_hash, status, raw_output_hash) "
                    "VALUES (:exp, :sid, :var, :h, :h, 'completed_zero_findings', NULL)"
                ),
                {"exp": exp, "sid": sid, "var": var, "h": h},
            )
