"""Supervised background worker lifecycle manager for FastAPI (§8, §11)."""

from __future__ import annotations

import logging
import os
import socket
import threading
from collections import deque
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.engine import Engine

from gamut.db.engine import make_session_factory
from gamut.jobs.queue import recover_stale_jobs
from gamut.worker.runner import WorkerConfig, process_one_job

logger = logging.getLogger(__name__)


def auto_worker_enabled() -> bool:
    """Return True unless GAMUT_AUTO_WORKER explicitly disables the managed worker."""
    raw = os.environ.get("GAMUT_AUTO_WORKER", "1").strip().lower()
    return raw not in {"0", "false", "no", "off"}


class WorkerManager:
    """Supervise a single bounded background worker thread for queued scanner jobs."""

    def __init__(
        self,
        engine: Engine,
        *,
        worker_id: str | None = None,
        poll_interval_seconds: float = 1.0,
        verify_digest: bool = True,
        enabled: bool | None = None,
    ) -> None:
        self._engine = engine
        self._worker_id = worker_id or f"api-worker-{socket.gethostname()}-{os.getpid()}"
        self._poll_interval = poll_interval_seconds
        self._verify_digest = verify_digest
        self._enabled = auto_worker_enabled() if enabled is None else enabled
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._priority_experiments: deque[int] = deque()
        self._thread: threading.Thread | None = None
        self._started_at: str | None = None
        self._active_experiment_id: int | None = None
        self._processed_jobs: int = 0
        self._consecutive_errors: int = 0
        self._last_error: str | None = None

    @property
    def worker_id(self) -> str:
        return self._worker_id

    @property
    def enabled(self) -> bool:
        return self._enabled

    def is_alive(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def start(self) -> bool:
        """Start the supervised worker thread idempotently. Returns True if started."""
        if not self._enabled:
            return False
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            self._stop_event.clear()
            self._wake_event.clear()
            self._started_at = datetime.now(UTC).isoformat()
            self._thread = threading.Thread(
                target=self._run_loop,
                name=f"gamut-{self._worker_id}",
                daemon=True,
            )
            self._thread.start()
            return True

    def stop(self, timeout: float = 5.0) -> None:
        """Signal the worker thread to stop and wait up to timeout seconds."""
        self._stop_event.set()
        self._wake_event.set()
        with self._lock:
            thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=timeout)
        with self._lock:
            if self._thread is not None and not self._thread.is_alive():
                self._thread = None

    def notify_experiment(self, experiment_id: int) -> None:
        """Prioritize an interactive/upload experiment and wake the worker immediately."""
        if not self._enabled:
            return
        with self._lock:
            if experiment_id not in self._priority_experiments:
                self._priority_experiments.append(experiment_id)
        self._wake_event.set()

    def status(self) -> dict[str, Any]:
        """Return a JSON-serializable snapshot of worker health and progress."""
        with self._lock:
            alive = self._thread is not None and self._thread.is_alive()
            return {
                "enabled": self._enabled,
                "running": alive and not self._stop_event.is_set(),
                "alive": alive,
                "worker_id": self._worker_id,
                "started_at": self._started_at,
                "active_experiment_id": self._active_experiment_id,
                "processed_jobs": self._processed_jobs,
                "consecutive_errors": self._consecutive_errors,
                "last_error": self._last_error,
                "queued_priority_experiments": list(self._priority_experiments),
            }

    def _next_priority_experiment(self) -> int | None:
        with self._lock:
            return self._priority_experiments[0] if self._priority_experiments else None

    def _pop_priority_experiment(self, experiment_id: int) -> None:
        with self._lock:
            if self._priority_experiments and self._priority_experiments[0] == experiment_id:
                self._priority_experiments.popleft()

    def _run_loop(self) -> None:
        base_cfg = WorkerConfig(
            worker_id=self._worker_id,
            poll_interval_seconds=self._poll_interval,
            verify_digest=self._verify_digest,
        )
        try:
            with make_session_factory(self._engine).begin() as session:
                recovered = recover_stale_jobs(
                    session,
                    stale_after_seconds=base_cfg.stale_job_seconds,
                    max_attempts=base_cfg.max_attempts,
                )
                if recovered:
                    logger.info(
                        "Worker %s recovered %d stale job(s) on startup",
                        self._worker_id,
                        recovered,
                    )
        except Exception as exc:
            logger.warning(
                "Worker %s startup stale-job recovery skipped: %s",
                self._worker_id,
                type(exc).__name__,
            )
            with self._lock:
                self._consecutive_errors += 1
                self._last_error = f"startup_recovery:{type(exc).__name__}: {exc}"
        while not self._stop_event.is_set():
            prio_exp = self._next_priority_experiment()
            cfg = (
                replace(base_cfg, experiment_id=prio_exp)
                if prio_exp is not None
                else base_cfg
            )
            try:
                with self._lock:
                    self._active_experiment_id = prio_exp
                did_work = process_one_job(self._engine, cfg)
                with self._lock:
                    self._consecutive_errors = 0
                    self._last_error = None
                    if did_work:
                        self._processed_jobs += 1
                    self._active_experiment_id = None
                if did_work:
                    continue
                if prio_exp is not None:
                    self._pop_priority_experiment(prio_exp)
                    continue
                self._wake_event.wait(timeout=self._poll_interval)
                self._wake_event.clear()
            except Exception as exc:
                logger.exception("Background worker loop error (%s)", self._worker_id)
                with self._lock:
                    self._consecutive_errors += 1
                    self._last_error = f"{type(exc).__name__}: {exc}"
                    self._active_experiment_id = None
                    backoff = min(2.0 * self._consecutive_errors, 15.0)
                self._wake_event.wait(timeout=backoff)
                self._wake_event.clear()
