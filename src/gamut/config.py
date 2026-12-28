"""Environment-driven configuration for GAMuT (never logs or commits secrets)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_env() -> None:
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        load_dotenv(env_path, override=False)


@dataclass(frozen=True)
class DatabaseSettings:
    """PostgreSQL connection settings assembled from environment variables."""

    host: str
    port: int
    database: str
    admin_user: str
    admin_password: str
    app_user: str

    def admin_url(self) -> URL:
        """Return SQLAlchemy URL for migrations/admin (superuser role)."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.admin_user,
            password=self.admin_password,
            host=self.host,
            port=self.port,
            database=self.database,
        )

    def app_url(self, password: str | None = None) -> URL:
        """Return SQLAlchemy URL for the restricted runtime role (gamut_app)."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.app_user,
            password=password or os.environ.get("GAMUT_APP_PASSWORD", self.admin_password),
            host=self.host,
            port=self.port,
            database=self.database,
        )


def get_database_settings() -> DatabaseSettings:
    """Load database settings from .env / environment without exposing secrets."""
    _load_env()
    password = os.environ.get("POSTGRES_PASSWORD", "")
    if not password:
        raise RuntimeError("POSTGRES_PASSWORD must be set in environment or .env")
    return DatabaseSettings(
        host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.environ.get("POSTGRES_PORT", "5433")),
        database=os.environ.get("POSTGRES_DB", "gamut"),
        admin_user=os.environ.get("POSTGRES_USER", "gamut"),
        admin_password=password,
        app_user=os.environ.get("GAMUT_APP_USER", "gamut_app"),
    )


def resolve_storage_path(raw: str | Path) -> Path:
    """Resolve a stored workflow/variant path portably against PROJECT_ROOT."""
    p = Path(raw)
    if p.is_file():
        return p
    if not p.is_absolute():
        return PROJECT_ROOT / p
    posix = p.as_posix()
    for marker in ("/data/", "/truth/", "/results/"):
        idx = posix.find(marker)
        if idx != -1:
            candidate = PROJECT_ROOT / posix[idx + 1 :]
            if candidate.exists():
                return candidate
    return p
