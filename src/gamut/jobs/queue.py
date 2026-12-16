"""PostgreSQL job queue operations (§8) using FOR UPDATE SKIP LOCKED."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.db.models.ops import Job


def enqueue_scan_jobs(
    session: Session,
    *,
    experiment_id: int,
    tasks: list[dict[str, Any]],
) -> list[Job]:
    """Create queued scan_variant jobs for an experiment."""
    jobs: list[Job] = []
    for payload in tasks:
        job = Job(
            experiment_id=experiment_id,
            type="scan_variant",
            payload=payload,
            state="queued",
            attempts=0,
        )
        session.add(job)
        jobs.append(job)
    session.flush()
    return jobs


def claim_next_job(
    session: Session,
    *,
    worker_id: str,
    experiment_id: int | None = None,
) -> Job | None:
    """Atomically claim the oldest queued job via SELECT ... FOR UPDATE SKIP LOCKED."""
    stmt = (
        select(Job)
        .where(Job.state == "queued")
        .order_by(Job.created_at.asc(), Job.id.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if experiment_id is not None:
        stmt = stmt.where(Job.experiment_id == experiment_id)
    job = session.scalars(stmt).first()
    if job is None:
        return None
    job.state = "running"
    job.locked_by = worker_id
    job.attempts += 1
    job.updated_at = datetime.now(UTC)
    session.flush()
    return job


def claim_next_part_b_job(
    session: Session,
    *,
    worker_id: str,
    experiment_id: int | None = None,
) -> Job | None:
    """Atomically claim the oldest queued Part B batch job only (never scan_variant)."""
    stmt = (
        select(Job)
        .where(
            Job.state == "queued",
            Job.type == "part_b_scan",
        )
        .order_by(Job.created_at.asc(), Job.id.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if experiment_id is not None:
        stmt = stmt.where(Job.experiment_id == experiment_id)
    job = session.scalars(stmt).first()
    if job is None:
        return None
    job.state = "running"
    job.locked_by = worker_id
    job.attempts += 1
    job.updated_at = datetime.now(UTC)
    session.flush()
    return job


def complete_job(session: Session, *, job_id: int, worker_id: str) -> None:
    """Mark a running job as completed if still owned by worker_id."""
    job = session.get(Job, job_id)
    if job is None:
        raise ValueError(f"Unknown job {job_id}")
    if job.locked_by != worker_id:
        raise ValueError(f"Worker {worker_id} does not own job {job_id}")
    now = datetime.now(UTC)
    job.state = "completed"
    job.locked_by = None
    job.error = None
    job.updated_at = now
    job.finished_at = now
    session.flush()


def fail_or_requeue_job(
    session: Session,
    *,
    job_id: int,
    worker_id: str,
    error: str,
    retryable: bool,
    max_attempts: int = 3,
) -> str:
    """Requeue on retryable infrastructure error (up to max_attempts) or mark failed."""
    job = session.get(Job, job_id)
    if job is None:
        raise ValueError(f"Unknown job {job_id}")
    if job.locked_by != worker_id:
        raise ValueError(f"Worker {worker_id} does not own job {job_id}")
    now = datetime.now(UTC)
    job.error = error
    job.locked_by = None
    job.updated_at = now
    if retryable and job.attempts < max_attempts:
        job.state = "queued"
    else:
        job.state = "failed"
        job.finished_at = now
    session.flush()
    return job.state


def recover_stale_jobs(
    session: Session,
    *,
    stale_after_seconds: int = 300,
    max_attempts: int = 3,
    experiment_id: int | None = None,
) -> int:
    """Recover running jobs whose worker lease appears abandoned."""
    cutoff = datetime.now(UTC) - timedelta(seconds=stale_after_seconds)
    stmt = (
        select(Job)
        .where(Job.state == "running", Job.updated_at < cutoff)
        .with_for_update(skip_locked=True)
    )
    if experiment_id is not None:
        stmt = stmt.where(Job.experiment_id == experiment_id)
    stale_jobs = session.scalars(stmt).all()
    now = datetime.now(UTC)
    for job in stale_jobs:
        job.locked_by = None
        job.updated_at = now
        if job.attempts < max_attempts:
            job.state = "queued"
            job.error = "recovered_stale_worker_job"
        else:
            job.state = "failed"
            job.error = "stale_worker_max_attempts_exceeded"
            job.finished_at = now
    session.flush()
    return len(stale_jobs)
