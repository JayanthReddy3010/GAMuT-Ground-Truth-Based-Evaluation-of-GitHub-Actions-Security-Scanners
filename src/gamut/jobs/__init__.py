"""PostgreSQL-backed job queue using SELECT ... FOR UPDATE SKIP LOCKED."""

from gamut.jobs.queue import (
    claim_next_job,
    complete_job,
    enqueue_scan_jobs,
    fail_or_requeue_job,
    recover_stale_jobs,
)

__all__ = [
    "claim_next_job",
    "complete_job",
    "enqueue_scan_jobs",
    "fail_or_requeue_job",
    "recover_stale_jobs",
]
