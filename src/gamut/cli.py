"""GAMuT CLI entry point (Phase 0 + Phase 3 execution commands)."""

from __future__ import annotations

import argparse
import hashlib
import json
import socket
import sys
from pathlib import Path

from sqlalchemy import select, text

from gamut import __version__
from gamut.db.engine import create_admin_engine, create_app_engine, make_session_factory
from gamut.db.models.execution import Execution
from gamut.db.models.ops import Experiment, Job
from gamut.db.models.workflow import Variant
from gamut.jobs.queue import enqueue_scan_jobs
from gamut.runs.evidence import DEFAULT_RUNS_ROOT
from gamut.scanners.registry import sync_scanners_to_db
from gamut.worker.runner import WorkerConfig, process_one_job, run_worker_loop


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


def _cmd_sync_scanners() -> int:
    engine = create_app_engine()
    try:
        with make_session_factory(engine).begin() as session:
            scanners = sync_scanners_to_db(session)
            print(f"Synced {len(scanners)} scanners: {', '.join(sorted(scanners.keys()))}")
        return 0
    finally:
        engine.dispose()


def _cmd_enqueue(source: str, workflow_id: int, scanner_name: str) -> int:
    engine = create_app_engine()
    try:
        with make_session_factory(engine).begin() as session:
            scanners = sync_scanners_to_db(session)
            if scanner_name not in scanners:
                print(f"Unknown scanner: {scanner_name}", file=sys.stderr)
                return 1
            scanner = scanners[scanner_name]
            variant = session.scalars(
                select(Variant)
                .where(Variant.workflow_id == workflow_id, Variant.kind == "original")
                .limit(1)
            ).first()
            if variant is None:
                print(f"No original variant for workflow_id={workflow_id}", file=sys.stderr)
                return 1
            manifest = {
                "source": source,
                "workflow_ids": [workflow_id],
                "scanner_ids": [scanner.id],
                "case_spec": {},
            }
            mhash = hashlib.sha256(
                json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest()
            exp = session.scalars(
                select(Experiment).where(Experiment.manifest_hash == mhash)
            ).first()
            if exp is None:
                exp = Experiment(source=source, manifest=manifest, manifest_hash=mhash)
                session.add(exp)
                session.flush()
                task = {
                    "experiment_id": exp.id,
                    "scanner_id": scanner.id,
                    "variant_id": variant.id,
                }
                jobs = enqueue_scan_jobs(
                    session,
                    experiment_id=exp.id,
                    tasks=[task],
                )
                print(f"experiment_id={exp.id} job_ids={[j.id for j in jobs]}")
            else:
                print(f"Replayed experiment_id={exp.id}")
        return 0
    finally:
        engine.dispose()


def _cmd_worker(worker_id: str, once: bool) -> int:
    engine = create_app_engine()
    cfg = WorkerConfig(worker_id=worker_id)
    try:
        if once:
            worked = process_one_job(engine, cfg)
            print("processed=1" if worked else "processed=0")
        else:
            count = run_worker_loop(engine, cfg)
            print(f"processed={count}")
        return 0
    finally:
        engine.dispose()


def _cmd_jobs(state: str | None) -> int:
    engine = create_app_engine()
    try:
        with make_session_factory(engine)() as session:
            stmt = select(Job).order_by(Job.id.asc()).limit(50)
            if state:
                stmt = stmt.where(Job.state == state)
            for j in session.scalars(stmt).all():
                print(f"id={j.id} exp={j.experiment_id} state={j.state} attempts={j.attempts}")
        return 0
    finally:
        engine.dispose()


def _cmd_executions(experiment_id: int | None) -> int:
    engine = create_app_engine()
    try:
        with make_session_factory(engine)() as session:
            stmt = select(Execution).order_by(Execution.id.asc()).limit(50)
            if experiment_id is not None:
                stmt = stmt.where(Execution.experiment_id == experiment_id)
            for ex in session.scalars(stmt).all():
                print(
                    f"id={ex.id} exp={ex.experiment_id} scanner={ex.scanner_id} "
                    f"status={ex.status} hash={ex.raw_output_hash}"
                )
        return 0
    finally:
        engine.dispose()


def _cmd_evidence(sha256: str) -> int:
    meta_path = Path(DEFAULT_RUNS_ROOT) / sha256 / "metadata.json"
    if not meta_path.is_file():
        print(f"Evidence not found: {meta_path}", file=sys.stderr)
        return 1
    print(meta_path.read_text(encoding="utf-8"))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the GAMuT CLI argument parser."""
    parser = argparse.ArgumentParser(prog="gamut", description="GAMuT CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("version", help="Print GAMuT version")
    sub.add_parser("db-ping", help="Verify PostgreSQL 16 connection")
    sub.add_parser("sync-scanners", help="Register pinned scanners from scanners.lock")

    enq = sub.add_parser("enqueue", help="Enqueue a scan job for a workflow and scanner")
    enq.add_argument(
        "--source", default="interactive", choices=["benchmark", "interactive", "upload"]
    )
    enq.add_argument("--workflow-id", type=int, required=True)
    enq.add_argument("--scanner", required=True)

    wrk = sub.add_parser("worker", help="Run the Phase 3 background scanner worker")
    wrk.add_argument("--worker-id", default=f"worker-{socket.gethostname()}")
    wrk.add_argument("--once", action="store_true", help="Process at most one queued job and exit")

    jbs = sub.add_parser("jobs", help="List queued/running/completed jobs")
    jbs.add_argument("--state", default=None)

    exs = sub.add_parser("executions", help="List scanner executions")
    exs.add_argument("--experiment-id", type=int, default=None)

    ev = sub.add_parser("evidence", help="Print metadata.json for a raw_output_hash")
    ev.add_argument("sha256")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the GAMuT CLI."""
    args = build_parser().parse_args(argv)
    if args.command == "version":
        print(f"gamut {__version__}")
        return 0
    if args.command == "db-ping":
        return _cmd_db_ping()
    if args.command == "sync-scanners":
        return _cmd_sync_scanners()
    if args.command == "enqueue":
        return _cmd_enqueue(args.source, args.workflow_id, args.scanner)
    if args.command == "worker":
        return _cmd_worker(args.worker_id, args.once)
    if args.command == "jobs":
        return _cmd_jobs(args.state)
    if args.command == "executions":
        return _cmd_executions(args.experiment_id)
    if args.command == "evidence":
        return _cmd_evidence(args.sha256)
    return 1


if __name__ == "__main__":
    sys.exit(main())
