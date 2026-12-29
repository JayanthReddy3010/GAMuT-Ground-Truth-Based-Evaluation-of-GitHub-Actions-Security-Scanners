"""Idempotent production database initialization, role setup, and safe seed restoration."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import psycopg

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from setup_lib.services import seed_database_if_empty  # noqa: E402

from gamut.config import get_database_settings  # noqa: E402


def main() -> None:
    repo_root = SCRIPTS_DIR.parent
    s = get_database_settings()
    subprocess.run(["alembic", "upgrade", "head"], cwd=repo_root, check=True)

    app_pw = os.environ.get("GAMUT_APP_PASSWORD") or s.admin_password
    escaped_pw = app_pw.replace("'", "''")
    escaped_user = s.app_user.replace('"', '""')
    role_lit = s.app_user.replace("'", "''")

    with psycopg.connect(
        host=s.host,
        port=s.port,
        dbname=s.database,
        user=s.admin_user,
        password=s.admin_password,
        autocommit=True,
    ) as conn:
        exists = conn.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", (role_lit,)
        ).fetchone()
        if exists:
            conn.execute(f'ALTER ROLE "{escaped_user}" WITH LOGIN PASSWORD \'{escaped_pw}\';')
        else:
            conn.execute(f'CREATE ROLE "{escaped_user}" WITH LOGIN PASSWORD \'{escaped_pw}\';')
        conn.execute(f'GRANT USAGE ON SCHEMA public TO "{escaped_user}";')
        conn.execute(
            f'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO "{escaped_user}";'
        )
        conn.execute(
            f'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO "{escaped_user}";'
        )

    seed_database_if_empty(repo_root)
    subprocess.run(["gamut", "sync-scanners"], cwd=repo_root, check=True)


if __name__ == "__main__":
    main()
