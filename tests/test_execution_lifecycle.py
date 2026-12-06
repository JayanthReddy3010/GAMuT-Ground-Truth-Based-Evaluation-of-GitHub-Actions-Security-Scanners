"""Execution lifecycle, lease recovery, and canonical security tests (PostgreSQL 16)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError, ProgrammingError


def _seed_exec_context(admin_engine: Engine) -> tuple[int, int, int]:
    h = "d" * 64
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
    return exp, sid, var


def test_gamut_app_cannot_insert_or_update_execution(
    admin_engine: Engine, app_engine: Engine
) -> None:
    exp, sid, var = _seed_exec_context(admin_engine)
    h = "e" * 64

    with app_engine.connect() as conn:
        with pytest.raises(ProgrammingError):
            conn.execute(
                text(
                    "INSERT INTO public.execution "
                    "(experiment_id, scanner_id, variant_id, input_hash, config_hash, status, is_canonical) "
                    "VALUES (:exp, :sid, :var, :h, :h, 'incomplete', true)"
                ),
                {"exp": exp, "sid": sid, "var": var, "h": h},
            )
        conn.rollback()

        with pytest.raises(ProgrammingError):
            conn.execute(text("UPDATE public.execution SET is_canonical = false"))
        conn.rollback()

        with pytest.raises(ProgrammingError):
            conn.execute(text("UPDATE public.execution SET attempt_number = 99"))
        conn.rollback()

        with pytest.raises(ProgrammingError):
            conn.execute(text("UPDATE public.execution SET status = 'completed_zero_findings'"))
        conn.rollback()


def test_claim_heartbeat_complete_retry_and_stale_recovery(
    admin_engine: Engine, app_engine: Engine
) -> None:
    exp, sid, var = _seed_exec_context(admin_engine)
    h = "f" * 64

    with app_engine.begin() as conn:
        ex1 = conn.execute(
            text(
                "SELECT public.gamut_claim_execution(:exp, :sid, :var, :h, :h, 'w1', 60)"
            ),
            {"exp": exp, "sid": sid, "var": var, "h": h},
        ).scalar_one()
        # Same worker idempotent claim
        ex1_again = conn.execute(
            text(
                "SELECT public.gamut_claim_execution(:exp, :sid, :var, :h, :h, 'w1', 60)"
            ),
            {"exp": exp, "sid": sid, "var": var, "h": h},
        ).scalar_one()
        assert ex1 == ex1_again

        # Heartbeat succeeds for w1
        conn.execute(
            text("SELECT public.gamut_heartbeat_execution(:ex, 'w1', 120)"),
            {"ex": ex1},
        )

    # Different worker cannot heartbeat, claim, complete, or interrupt active lease
    with pytest.raises(DBAPIError):
        with app_engine.begin() as conn:
            conn.execute(
                text("SELECT public.gamut_heartbeat_execution(:ex, 'w2', 60)"),
                {"ex": ex1},
            )
    with pytest.raises(DBAPIError):
        with app_engine.begin() as conn:
            conn.execute(
                text("SELECT public.gamut_retry_execution(:exp, :sid, :var, 'w2', 60)"),
                {"exp": exp, "sid": sid, "var": var},
            )

    # Simulate lease expiration -> w2 cannot complete expired ex1, but CAN recover via retry
    with admin_engine.begin() as conn:
        conn.execute(
            text("UPDATE public.execution SET lease_expires_at = now() - interval '5 seconds' WHERE id = :ex"),
            {"ex": ex1},
        )

    with pytest.raises(DBAPIError):
        with app_engine.begin() as conn:
            conn.execute(
                text(
                    "SELECT public.gamut_complete_execution(:ex, 'w1', 'completed_zero_findings', 0, 10, 1, :h)"
                ),
                {"ex": ex1, "h": h},
            )

    with app_engine.begin() as conn:
        ex2 = conn.execute(
            text("SELECT public.gamut_retry_execution(:exp, :sid, :var, 'w2', 60)"),
            {"exp": exp, "sid": sid, "var": var},
        ).scalar_one()
        conn.execute(
            text("SELECT public.gamut_complete_execution(:ex, 'w2', 'failed', 1, 15, 1, NULL, NULL, 'crash')"),
            {"ex": ex2},
        )
        # Retry after failed attempt 2 -> attempt 3
        ex3 = conn.execute(
            text("SELECT public.gamut_retry_execution(:exp, :sid, :var, 'w3', 60)"),
            {"exp": exp, "sid": sid, "var": var},
        ).scalar_one()
        conn.execute(
            text(
                "SELECT public.gamut_complete_execution(:ex, 'w3', 'completed_zero_findings', 0, 20, 1, :h)"
            ),
            {"ex": ex3, "h": h},
        )

    # Terminal execution cannot be retried
    with pytest.raises(DBAPIError):
        with app_engine.begin() as conn:
            conn.execute(
                text("SELECT public.gamut_retry_execution(:exp, :sid, :var, 'w4', 60)"),
                {"exp": exp, "sid": sid, "var": var},
            )

    with app_engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT attempt_number, status, is_canonical FROM public.execution "
                "WHERE experiment_id = :exp ORDER BY attempt_number"
            ),
            {"exp": exp},
        ).all()
        assert rows == [
            (1, "incomplete", False),
            (2, "failed", False),
            (3, "completed_zero_findings", True),
        ]


def test_concurrent_claims_allocate_single_canonical(
    admin_engine: Engine, app_engine: Engine
) -> None:
    exp, sid, var = _seed_exec_context(admin_engine)
    h = "1" * 64

    def _claim(worker: str) -> str:
        try:
            with app_engine.begin() as conn:
                eid = conn.execute(
                    text(
                        "SELECT public.gamut_claim_execution(:exp, :sid, :var, :h, :h, :w, 60)"
                    ),
                    {"exp": exp, "sid": sid, "var": var, "h": h, "w": worker},
                ).scalar_one()
                return f"ok:{eid}"
        except DBAPIError:
            return "rejected"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_claim, ["worker-a", "worker-b"]))

    assert sorted(results)[0].startswith("ok:")
    assert results.count("rejected") == 1
