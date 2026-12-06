"""Pytest fixtures for PostgreSQL 16 Phase 0 integration tests."""

from __future__ import annotations

import secrets
from collections.abc import Generator

import pytest
from sqlalchemy import Engine, create_engine, text

from gamut.config import get_database_settings
from gamut.db.engine import create_admin_engine


@pytest.fixture(scope="session")
def admin_engine() -> Generator[Engine]:
    """Superuser engine for test setup/teardown."""
    engine = create_admin_engine()
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="session")
def app_engine(admin_engine: Engine) -> Generator[Engine]:
    """Restricted gamut_app engine using an ephemeral in-memory test password."""
    ephemeral_pw = secrets.token_urlsafe(24)
    with admin_engine.begin() as conn:
        conn.exec_driver_sql(
            f"ALTER ROLE gamut_app WITH PASSWORD '{ephemeral_pw}'"
        )
    settings = get_database_settings()
    engine = create_engine(settings.app_url(password=ephemeral_pw), pool_pre_ping=True)
    try:
        yield engine
    finally:
        engine.dispose()
        with admin_engine.begin() as conn:
            conn.execute(text("ALTER ROLE gamut_app WITH PASSWORD NULL"))


@pytest.fixture(autouse=True)
def clean_tables(admin_engine: Engine) -> Generator[None]:
    """Keep the gamut database clean between integration tests."""
    yield
    with admin_engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE "
                "public.finding_label, public.audit, public.match, public.finding, "
                "public.execution, public.case, public.variant, public.workflow, "
                "public.rule_mapping, public.capability, public.scanner, "
                "public.job, public.experiment, public.ai_call "
                "RESTART IDENTITY CASCADE"
            )
        )
