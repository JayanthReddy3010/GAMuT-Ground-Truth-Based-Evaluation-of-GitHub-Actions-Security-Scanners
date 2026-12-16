"""FastAPI database session dependency."""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Request
from sqlalchemy.orm import Session

from gamut.db.engine import create_app_engine, make_session_factory


def get_db(request: Request) -> Generator[Session]:
    """Yield a read-only/runtime SQLAlchemy session bound to the app engine."""
    engine = getattr(request.app.state, "db_engine", None)
    if engine is None:
        engine = create_app_engine()
        request.app.state.db_engine = engine
    factory = make_session_factory(engine)
    with factory() as session:
        yield session
