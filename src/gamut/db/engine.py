"""SQLAlchemy 2 engine and session factories."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from gamut.config import get_database_settings


def create_admin_engine(*, echo: bool = False) -> Engine:
    """Create an engine using the migration/admin PostgreSQL role."""
    settings = get_database_settings()
    return create_engine(settings.admin_url(), echo=echo, pool_pre_ping=True)


def create_app_engine(*, echo: bool = False) -> Engine:
    """Create an engine using the restricted gamut_app runtime role."""
    settings = get_database_settings()
    return create_engine(settings.app_url(), echo=echo, pool_pre_ping=True)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a bound SQLAlchemy 2 sessionmaker."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
