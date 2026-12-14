"""Reproducible CLI runner for Phase 5 Part A dataset generation and benchmark execution."""

from __future__ import annotations

import argparse
import json
import secrets
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

from gamut.audit.service import DEFAULT_AUDIT_SAMPLE_SIZE, DEFAULT_AUDIT_SEED, build_stratified_audit_sample
from gamut.config import get_database_settings
from gamut.db.engine import create_admin_engine, make_session_factory
from gamut.part_a.benchmark import run_part_a_benchmark_and_eval
from gamut.part_a.pipeline import DEFAULT_MANIFEST_PATH, run_part_a_generation
from gamut.part_a.selection import DEFAULT_SELECTION_SEED, select_part_a_bases

DEFAULT_REAL_BASES_JSON = Path(
    "/mnt/c/Users/gjaya/.gemini/antigravity/brain/9035fa29-f676-4d4c-adb0-aa8c7a0dd8cf/scratch/verified_real_bases.json"
)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(line_buffering=True)

    parser = argparse.ArgumentParser(description="GAMuT Phase 5 Part A runner")
    parser.add_argument(
        "--step",
        choices=("generate", "benchmark", "audit-sample", "all"),
        default="generate",
        help="Pipeline stage to execute.",
    )
    parser.add_argument(
        "--real-bases-json",
        type=Path,
        default=DEFAULT_REAL_BASES_JSON,
        help="Path to license-verified real workflow JSON.",
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SELECTION_SEED)
    parser.add_argument("--max-bases", type=int, default=56)
    parser.add_argument("--max-cases-per-base", type=int, default=5)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--manifest-path", type=Path, default=DEFAULT_MANIFEST_PATH)
    parser.add_argument("--experiment-name", type=str, default="part-a-benchmark-v1")
    parser.add_argument(
        "--scanners",
        type=str,
        default=None,
        help="Optional comma-separated scanner names to run.",
    )
    parser.add_argument("--output-suffix", type=str, default="")
    parser.add_argument("--log-file", type=Path, default=None)
    args = parser.parse_args()

    admin_engine = create_admin_engine()
    ephemeral_pw = secrets.token_urlsafe(24)
    with admin_engine.begin() as conn:
        conn.exec_driver_sql(f"ALTER ROLE gamut_app WITH PASSWORD '{ephemeral_pw}'")
    app_engine = create_engine(
        get_database_settings().app_url(password=ephemeral_pw),
        pool_pre_ping=True,
    )
    factory = make_session_factory(app_engine)
    try:
        _execute(args, app_engine, admin_engine, factory)
    finally:
        app_engine.dispose()
        with admin_engine.begin() as conn:
            conn.execute(text("ALTER ROLE gamut_app WITH PASSWORD NULL"))
        admin_engine.dispose()


def _execute(args: argparse.Namespace, app_engine, admin_engine, factory) -> None:

    if args.step in ("generate", "all"):
        raw_data = json.loads(args.real_bases_json.read_text(encoding="utf-8"))
        selection = select_part_a_bases(
            raw_data["verified"],
            include_synthetic=True,
            seed=args.seed,
            max_bases=args.max_bases,
        )
        with factory.begin() as session:
            summary = run_part_a_generation(
                session,
                selection,
                max_cases_per_base=args.max_cases_per_base,
            )
        print(
            json.dumps(
                {
                    "manifest_path": str(summary.manifest_path),
                    "total_bases": summary.total_bases,
                    "real_bases": summary.real_bases,
                    "synthetic_bases": summary.synthetic_bases,
                    "excluded_bases": summary.excluded_bases,
                    "duplicate_count": summary.duplicate_count,
                    "total_cases": summary.total_cases,
                    "accepted_cases": summary.accepted_cases,
                    "needs_review_cases": summary.needs_review_cases,
                    "rejected_cases": summary.rejected_cases,
                    "cases_by_class": summary.cases_by_class,
                    "distinct_bases_by_class": summary.distinct_bases_by_class,
                    "cases_by_operator": summary.cases_by_operator,
                },
                indent=2,
            )
        )

    if args.step in ("audit-sample", "all"):
        with factory.begin() as session:
            sample = build_stratified_audit_sample(
                session,
                sample_size=DEFAULT_AUDIT_SAMPLE_SIZE,
                seed=DEFAULT_AUDIT_SEED,
            )
        print(json.dumps({k: v for k, v in sample.items() if k != "presentation_order"}, indent=2))

    if args.step in ("benchmark", "all"):
        scanner_list = (
            [s.strip() for s in args.scanners.split(",") if s.strip()]
            if args.scanners
            else None
        )
        res = run_part_a_benchmark_and_eval(
            factory,
            app_engine=app_engine,
            admin_engine=admin_engine,
            experiment_name=args.experiment_name,
            workers=args.workers,
            manifest_path=args.manifest_path,
            scanner_names=scanner_list,
            output_suffix=args.output_suffix,
            log_file=args.log_file,
        )
        print(json.dumps(res, indent=2), flush=True)


if __name__ == "__main__":
    main()
