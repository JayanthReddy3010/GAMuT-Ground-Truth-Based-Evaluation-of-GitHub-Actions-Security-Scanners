"""Isolated background worker executing queued scanner jobs (§8, §9, §15)."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from gamut.db.engine import make_session_factory
from gamut.db.models.execution import Execution, Finding
from gamut.db.models.scanner import Scanner
from gamut.db.models.workflow import Variant, Workflow
from gamut.jobs.queue import (
    claim_next_job,
    complete_job,
    fail_or_requeue_job,
    recover_stale_jobs,
)
from gamut.runs.evidence import store_raw_evidence
from gamut.scanners.adapters import run_scanner_adapter
from gamut.scanners.models import AdapterResult, ExecutionConfig
from gamut.scanners.normalise import normalise_scanner_output
from gamut.scanners.registry import DEFAULT_TIMEOUTS
from gamut.scanners.workspace import prepare_workspace


@dataclass(frozen=True)
class WorkerConfig:
    """Configuration for the Phase 3 worker process."""

    worker_id: str
    poll_interval_seconds: float = 1.0
    lease_seconds: int = 180
    stale_job_seconds: int = 300
    max_attempts: int = 3
    runs_root: Path | None = None
    verify_digest: bool = True
    experiment_id: int | None = None


def _claim_or_reuse_execution(
    session: Session,
    *,
    experiment_id: int,
    scanner_id: int,
    variant_id: int,
    input_hash: str,
    config_hash: str,
    worker_id: str,
    lease_seconds: int,
) -> tuple[int | None, bool]:
    """Return (execution_id, already_terminal)."""
    existing = session.scalars(
        select(Execution).where(
            Execution.experiment_id == experiment_id,
            Execution.scanner_id == scanner_id,
            Execution.variant_id == variant_id,
            Execution.is_canonical.is_(True),
        )
    ).first()

    if existing is not None:
        if existing.status in (
            "completed_with_findings",
            "completed_zero_findings",
            "unsupported",
            "skipped",
        ):
            return existing.id, True
        if existing.status in ("failed", "timed_out"):
            ex_id = session.execute(
                text(
                    "SELECT public.gamut_retry_execution(:exp, :sid, :var, :wid, :lease)"
                ),
                {
                    "exp": experiment_id,
                    "sid": scanner_id,
                    "var": variant_id,
                    "wid": worker_id,
                    "lease": lease_seconds,
                },
            ).scalar_one()
            return int(ex_id), False
        # incomplete: lease_expires_at is None if finished as 'incomplete', else active lease
        if existing.lease_expires_at is None:
            return existing.id, True
        ex_id = session.execute(
            text(
                "SELECT public.gamut_retry_execution(:exp, :sid, :var, :wid, :lease)"
            ),
            {
                "exp": experiment_id,
                "sid": scanner_id,
                "var": variant_id,
                "wid": worker_id,
                "lease": lease_seconds,
            },
        ).scalar_one()
        return int(ex_id), False

    ex_id = session.execute(
        text(
            "SELECT public.gamut_claim_execution(:exp, :sid, :var, :ih, :ch, :wid, :lease)"
        ),
        {
            "exp": experiment_id,
            "sid": scanner_id,
            "var": variant_id,
            "ih": input_hash,
            "ch": config_hash,
            "wid": worker_id,
            "lease": lease_seconds,
        },
    ).scalar_one()
    return int(ex_id), False


def _persist_findings(
    session: Session,
    *,
    execution_id: int,
    scanner_id: int,
    result: AdapterResult,
    raw_output_hash: str,
) -> None:
    if result.status != "completed_with_findings" or not result.machine_output:
        return
    normalised = normalise_scanner_output(
        scanner_name=result.scanner_name,
        machine_output=result.machine_output,
        raw_ref=raw_output_hash,
    )
    for nf in normalised:
        session.add(
            Finding(
                execution_id=execution_id,
                scanner_id=scanner_id,
                rule_id=nf.rule_id,
                mapped_class=nf.mapped_class,
                file=nf.file,
                line_start=nf.line_start,
                line_end=nf.line_end,
                severity=nf.severity,
                message=nf.message,
                raw=nf.raw_json,
            )
        )


def process_one_job(engine: Engine, cfg: WorkerConfig) -> bool:
    """Claim and process a single queued job. Returns True if a job was processed."""
    factory = make_session_factory(engine)

    with factory.begin() as session:
        recover_stale_jobs(
            session,
            stale_after_seconds=cfg.stale_job_seconds,
            max_attempts=cfg.max_attempts,
            experiment_id=cfg.experiment_id,
        )
        job = claim_next_job(
            session,
            worker_id=cfg.worker_id,
            experiment_id=cfg.experiment_id,
        )
        if job is None:
            return False
        job_id = job.id
        payload: dict[str, Any] = dict(job.payload)

    try:
        experiment_id = int(payload["experiment_id"])
        scanner_id = int(payload["scanner_id"])
        variant_id = int(payload["variant_id"])
    except (KeyError, TypeError, ValueError) as exc:
        with factory.begin() as session:
            fail_or_requeue_job(
                session,
                job_id=job_id,
                worker_id=cfg.worker_id,
                error=f"invalid_job_payload:{exc}",
                retryable=False,
                max_attempts=cfg.max_attempts,
            )
        return True

    with factory.begin() as session:
        scanner = session.get(Scanner, scanner_id)
        variant = session.get(Variant, variant_id)
        if scanner is None or variant is None:
            fail_or_requeue_job(
                session,
                job_id=job_id,
                worker_id=cfg.worker_id,
                error="missing_scanner_or_variant",
                retryable=False,
                max_attempts=cfg.max_attempts,
            )
            return True
        from gamut.config import resolve_storage_path

        wf = session.get(Workflow, variant.workflow_id)
        storage_path = resolve_storage_path(variant.storage_path)
        if not storage_path.is_file():
            fail_or_requeue_job(
                session,
                job_id=job_id,
                worker_id=cfg.worker_id,
                error=f"variant_file_missing:{storage_path}",
                retryable=False,
                max_attempts=cfg.max_attempts,
            )
            return True
        workflow_yaml = storage_path.read_text(encoding="utf-8")
        primary_rel = (wf.path if wf and wf.path else ".github/workflows/ci.yml")
        scanner_name = scanner.name
        config_hash = scanner.config_hash
        input_hash = variant.content_hash
        bundle_files: dict[str, bytes] | None = None
        if variant.bundle_hash:
            bundle_dir = storage_path.parent / "bundle"
            if bundle_dir.is_dir():
                bundle_files = {}
                bundle_root_real = bundle_dir.resolve()
                for entry in sorted(bundle_dir.rglob("*")):
                    if entry.is_symlink() or not entry.is_file():
                        continue
                    if bundle_root_real not in entry.resolve().parents:
                        continue
                    rel_bundle = entry.relative_to(bundle_dir).as_posix()
                    bundle_files[rel_bundle] = entry.read_bytes()

        execution_id, already_terminal = _claim_or_reuse_execution(
            session,
            experiment_id=experiment_id,
            scanner_id=scanner_id,
            variant_id=variant_id,
            input_hash=input_hash,
            config_hash=config_hash,
            worker_id=cfg.worker_id,
            lease_seconds=cfg.lease_seconds,
        )
        if already_terminal:
            complete_job(session, job_id=job_id, worker_id=cfg.worker_id)
            return True

    input_shape = "repo" if scanner_name in ("poutine", "scharf", "scorecard") else "file"
    ws = prepare_workspace(
        workflow_yaml=workflow_yaml,
        input_shape=input_shape,
        primary_rel_path=primary_rel,
        bundle_files=bundle_files,
    )
    try:
        exec_cfg = ExecutionConfig(timeout_seconds=DEFAULT_TIMEOUTS.get(scanner_name, 60))
        result = run_scanner_adapter(
            scanner_name=scanner_name,
            workspace=ws,
            config=exec_cfg,
            verify_digest=cfg.verify_digest,
        )
    finally:
        ws.cleanup()

    evidence = store_raw_evidence(result, runs_root=cfg.runs_root)
    db_status = result.status
    db_error = result.error

    with factory.begin() as session:
        session.execute(
            text(
                "SELECT public.gamut_complete_execution("
                ":ex, :wid, :st, :ec, :rt, :fa, :rh, NULL, :err)"
            ),
            {
                "ex": execution_id,
                "wid": cfg.worker_id,
                "st": db_status,
                "ec": result.exit_code,
                "rt": result.runtime_ms,
                "fa": result.files_analysed,
                "rh": evidence.raw_output_hash,
                "err": db_error,
            },
        )
        _persist_findings(
            session,
            execution_id=execution_id,  # type: ignore[arg-type]
            scanner_id=scanner_id,
            result=result,
            raw_output_hash=evidence.raw_output_hash,
        )
        retryable_infra = db_status == "timed_out" or (
            db_status == "failed"
            and (db_error or "").startswith("docker_exec_error:")
        )
        if retryable_infra:
            fail_or_requeue_job(
                session,
                job_id=job_id,
                worker_id=cfg.worker_id,
                error=db_error or db_status,
                retryable=True,
                max_attempts=cfg.max_attempts,
            )
        else:
            complete_job(session, job_id=job_id, worker_id=cfg.worker_id)

    return True


def run_worker_loop(
    engine: Engine,
    cfg: WorkerConfig,
    *,
    max_jobs: int | None = None,
    stop_when_empty: bool = False,
    stop_event: threading.Event | None = None,
) -> int:
    """Poll PostgreSQL job queue and execute jobs until stopped or max_jobs reached."""
    processed = 0
    while max_jobs is None or processed < max_jobs:
        if stop_event is not None and stop_event.is_set():
            break
        did_work = process_one_job(engine, cfg)
        if did_work:
            processed += 1
            continue
        if stop_when_empty:
            break
        if stop_event is not None and stop_event.wait(cfg.poll_interval_seconds):
            break
        if stop_event is None:
            time.sleep(cfg.poll_interval_seconds)
    return processed
