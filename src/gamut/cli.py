"""GAMuT CLI entry point (Phase 0 foundation)."""

from __future__ import annotations

import argparse
import sys

from sqlalchemy import text

from gamut import __version__
from gamut.db.engine import create_admin_engine


def _cmd_db_ping() -> int:
    """Verify PostgreSQL connectivity without printing credentials."""
    engine = create_admin_engine()
    try:
        with engine.connect() as conn:
            version = conn.execute(text("SELECT version()")).scalar_one()
            print(f"Connected: {version}")
        return 0
    finally:
        engine.dispose()


def build_parser() -> argparse.ArgumentParser:
    """Build the Phase 0 CLI argument parser."""
    parser = argparse.ArgumentParser(prog="gamut", description="GAMuT CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("version", help="Print GAMuT version")
    sub.add_parser("db-ping", help="Verify PostgreSQL 16 connection")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the GAMuT CLI."""
    args = build_parser().parse_args(argv)
    if args.command == "version":
        print(f"gamut {__version__}")
        return 0
    if args.command == "db-ping":
        return _cmd_db_ping()
    return 1


if __name__ == "__main__":
    sys.exit(main())
