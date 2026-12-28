"""Pytest fixtures for PostgreSQL 16 integration tests (strictly isolated to gamut_test)."""

from __future__ import annotations

import os
import secrets
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig
from sqlalchemy import Engine, create_engine, text

TEST_DB_NAME = "gamut_test"
TEST_APP_USER = "gamut_app_test"
# Override POSTGRES_DB and GAMUT_APP_USER before any settings, Alembic env, or SQLAlchemy engine is initialized.
os.environ["POSTGRES_DB"] = TEST_DB_NAME
os.environ["GAMUT_APP_USER"] = TEST_APP_USER

from gamut.config import get_database_settings  # noqa: E402
from gamut.db.engine import create_admin_engine  # noqa: E402

_REPO_ROOT = Path(__file__).resolve().parents[1]
_EXPECTED_TRUNCATE_TABLES: tuple[str, ...] = (
    "public.finding_label",
    "public.audit",
    "public.match",
    "public.finding",
    "public.execution",
    "public.case",
    "public.variant",
    "public.workflow",
    "public.rule_mapping",
    "public.capability",
    "public.scanner",
    "public.job",
    "public.experiment",
    "public.ai_call",
    "public.ai_retrieval_chunk",
    "public.ai_upload_chunk",
    "public.ai_upload_item",
    "public.ai_upload_session",
)


def _ensure_test_database_and_schema() -> None:
    os.environ["POSTGRES_DB"] = TEST_DB_NAME
    settings = get_database_settings()
    if settings.database != TEST_DB_NAME:
        raise RuntimeError(f"Expected test DB {TEST_DB_NAME!r}, got {settings.database!r}")

    maint_engine = create_engine(
        settings.admin_url().set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
    )
    try:
        with maint_engine.connect() as conn:
            exists = conn.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :db_name"),
                {"db_name": TEST_DB_NAME},
            ).scalar()
            if not exists:
                conn.exec_driver_sql(
                    f'CREATE DATABASE "{TEST_DB_NAME}" OWNER "{settings.admin_user}"'
                )
    finally:
        maint_engine.dispose()

    alembic_cfg = AlembicConfig(str(_REPO_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(_REPO_ROOT / "alembic"))
    alembic_command.upgrade(alembic_cfg, "head")

    # Ensure isolated test role exists with least-privilege grants restricted to gamut_test only.
    test_engine = create_admin_engine()
    try:
        if test_engine.url.database != TEST_DB_NAME:
            raise RuntimeError(f"Refusing role setup on non-test database: {test_engine.url.database!r}")
        with test_engine.begin() as conn:
            current_db = conn.execute(text("SELECT current_database()")).scalar_one()
            if current_db != TEST_DB_NAME:
                raise RuntimeError(f"Fail-closed guard: current_database()={current_db!r} != {TEST_DB_NAME!r}")
            role_exists = conn.execute(
                text("SELECT 1 FROM pg_roles WHERE rolname = :role_name"),
                {"role_name": TEST_APP_USER},
            ).scalar()
            if not role_exists:
                conn.exec_driver_sql(f'CREATE ROLE "{TEST_APP_USER}" LOGIN NOINHERIT')
            conn.exec_driver_sql(f'REVOKE ALL ON DATABASE gamut FROM "{TEST_APP_USER}"')
            conn.exec_driver_sql(f'REVOKE CONNECT ON DATABASE gamut FROM "{TEST_APP_USER}"')
            conn.exec_driver_sql(f'REVOKE CONNECT ON DATABASE postgres FROM "{TEST_APP_USER}"')
            conn.exec_driver_sql(f'GRANT CONNECT ON DATABASE "{TEST_DB_NAME}" TO "{TEST_APP_USER}"')
            conn.exec_driver_sql(f'GRANT USAGE ON SCHEMA public TO "{TEST_APP_USER}"')
            conn.exec_driver_sql(f'REVOKE ALL ON ALL TABLES IN SCHEMA public FROM "{TEST_APP_USER}"')
            conn.exec_driver_sql(f'REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM "{TEST_APP_USER}"')
            conn.exec_driver_sql(
                f"""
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
                  public.ai_call_id_seq,
                  public.ai_retrieval_chunk_id_seq,
                  public.ai_upload_session_id_seq,
                  public.ai_upload_item_id_seq,
                  public.ai_upload_chunk_id_seq
                TO "{TEST_APP_USER}"
                """
            )
            conn.exec_driver_sql(
                f"""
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
                TO "{TEST_APP_USER}"
                """
            )
            conn.exec_driver_sql(f'GRANT SELECT ON public.execution TO "{TEST_APP_USER}"')
            conn.exec_driver_sql(
                f'GRANT UPDATE (valid, eligibility, categories, archetype) ON public.workflow TO "{TEST_APP_USER}"'
            )
            conn.exec_driver_sql(
                f'GRANT UPDATE (review_status, validation) ON public."case" TO "{TEST_APP_USER}"'
            )
            conn.exec_driver_sql(
                f'GRANT UPDATE ON public.capability, public.rule_mapping, public.job TO "{TEST_APP_USER}"'
            )
            conn.exec_driver_sql(
                f'GRANT DELETE ON public.job TO "{TEST_APP_USER}"'
            )
            conn.exec_driver_sql(
                f'GRANT SELECT, INSERT, UPDATE, DELETE ON public.finding_sample_item TO "{TEST_APP_USER}"'
            )
            conn.exec_driver_sql(
                f'GRANT SELECT ON public.promotion_audit_log TO "{TEST_APP_USER}"'
            )
            conn.exec_driver_sql(
                f'GRANT SELECT, INSERT, UPDATE, DELETE ON public.ai_retrieval_chunk TO "{TEST_APP_USER}"'
            )
            conn.exec_driver_sql(
                f'GRANT SELECT, INSERT, UPDATE, DELETE ON public.ai_upload_session, public.ai_upload_item, public.ai_upload_chunk TO "{TEST_APP_USER}"'
            )
            conn.exec_driver_sql(
                f"""
                GRANT EXECUTE ON FUNCTION
                  public.gamut_claim_execution(BIGINT, BIGINT, BIGINT, CHAR(64), CHAR(64), TEXT, INT, UUID),
                  public.gamut_heartbeat_execution(BIGINT, TEXT, INT),
                  public.gamut_complete_execution(BIGINT, TEXT, TEXT, INT, INT, INT, CHAR(64), CHAR(64), TEXT),
                  public.gamut_retry_execution(BIGINT, BIGINT, BIGINT, TEXT, INT),
                  public.gamut_create_benchmark_experiment(JSONB, CHAR(64)),
                  public.gamut_promote_experiment(BIGINT, BIGINT[], TEXT),
                  public.gamut_promote_interactive_case(BIGINT, BIGINT, TEXT, TEXT),
                  public.gamut_delete_upload_workflow(BIGINT),
                  public.gamut_adjudicate_audit(BIGINT, TEXT, TEXT, TEXT, TEXT),
                  public.gamut_adjudicate_finding_label(BIGINT, TEXT, TEXT)
                TO "{TEST_APP_USER}"
                """
            )
    finally:
        test_engine.dispose()


@pytest.fixture(scope="session")
def admin_engine() -> Generator[Engine]:
    """Superuser engine for test setup/teardown, strictly bound to gamut_test."""
    _ensure_test_database_and_schema()
    engine = create_admin_engine()
    if engine.url.database != TEST_DB_NAME:
        engine.dispose()
        raise RuntimeError(f"Refusing non-test admin_engine database: {engine.url.database!r}")
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def app_engine(admin_engine: Engine) -> Generator[Engine]:
    """Restricted gamut_app_test engine using an ephemeral in-memory test password on gamut_test."""
    if admin_engine.url.database != TEST_DB_NAME:
        raise RuntimeError(f"Refusing non-test database: {admin_engine.url.database!r}")
    ephemeral_pw = secrets.token_urlsafe(24)
    os.environ["GAMUT_APP_USER"] = TEST_APP_USER
    os.environ["GAMUT_APP_PASSWORD"] = ephemeral_pw
    with admin_engine.begin() as conn:
        conn.exec_driver_sql(
            f'ALTER ROLE "{TEST_APP_USER}" WITH PASSWORD \'{ephemeral_pw}\''
        )
    settings = get_database_settings()
    if settings.database != TEST_DB_NAME:
        raise RuntimeError(f"Refusing non-test app_engine database: {settings.database!r}")
    if settings.app_user != TEST_APP_USER:
        raise RuntimeError(f"Refusing non-test app_user: {settings.app_user!r}")
    engine = create_engine(settings.app_url(password=ephemeral_pw), pool_pre_ping=True)
    if engine.url.database != TEST_DB_NAME:
        engine.dispose()
        raise RuntimeError(f"Refusing non-test app_engine URL: {engine.url.database!r}")
    try:
        yield engine
    finally:
        engine.dispose()
        with admin_engine.begin() as conn:
            conn.exec_driver_sql(f'ALTER ROLE "{TEST_APP_USER}" WITH PASSWORD NULL')


def _truncate_test_tables(admin_engine: Engine) -> None:
    """Truncate only gamut_test tables (fail-closed guard against non-test databases)."""
    if admin_engine.url.database != TEST_DB_NAME:
        raise RuntimeError(f"Refusing to truncate non-test database: {admin_engine.url.database!r}")
    with admin_engine.begin() as conn:
        current_db = conn.execute(text("SELECT current_database()")).scalar_one()
        if current_db != TEST_DB_NAME:
            raise RuntimeError(f"Fail-closed guard: current_database()={current_db!r} != {TEST_DB_NAME!r}")
        actual_tables = {
            f"public.{row[0]}"
            for row in conn.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' AND tablename != 'alembic_version'"
                )
            ).all()
        }
        missing = set(_EXPECTED_TRUNCATE_TABLES) - actual_tables
        if missing:
            raise RuntimeError(f"Expected tables missing in {TEST_DB_NAME}: {sorted(missing)}")
        conn.execute(
            text(
                f"TRUNCATE TABLE {', '.join(_EXPECTED_TRUNCATE_TABLES)} "
                "RESTART IDENTITY CASCADE"
            )
        )


@pytest.fixture(autouse=True)
def clean_tables(admin_engine: Engine) -> Generator[None]:
    """Keep only gamut_test clean before and after each integration test (fail-closed guard)."""
    _truncate_test_tables(admin_engine)
    yield
    _truncate_test_tables(admin_engine)
