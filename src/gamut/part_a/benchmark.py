"""Phase 5 Part A benchmark verification, 8-scanner execution, matching, and metrics."""

from __future__ import annotations

import hashlib
import json
import signal
import threading
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from gamut.db.models.execution import Execution
from gamut.db.models.ops import Experiment, Job
from gamut.db.models.scanner import Scanner
from gamut.db.models.workflow import Case, Workflow
from gamut.jobs.queue import enqueue_scan_jobs, recover_stale_jobs
from gamut.match.models import ALLOWED_TOLERANCES
from gamut.match.persistence import run_matching_for_experiment
from gamut.metrics.service import compute_benchmark_metrics
from gamut.scanners.registry import load_scanners_lock, sync_scanners_to_db
from gamut.worker.runner import WorkerConfig, run_worker_loop

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CAPABILITY_PATH = _REPO_ROOT / "truth" / "capability.yaml"
DEFAULT_RESULTS_DIR = _REPO_ROOT / "results"
DEFAULT_LOGS_DIR = _REPO_ROOT / "data" / "runs" / "logs"
BENCHMARK_ADVISORY_LOCK_ID = 903505

TERMINAL_EXECUTION_STATUSES: frozenset[str] = frozenset(
    {"completed_with_findings", "completed_zero_findings", "unsupported", "skipped"}
)


@dataclass(frozen=True)
class CapabilityLockCheck:
    """Result of Step H pre-benchmark truth/lock verification."""

    ok: bool
    scanners: tuple[str, ...]
    versions: dict[str, str]
    digests: dict[str, str]
    errors: tuple[str, ...]


def verify_frozen_capability_and_lock(
    *,
    capability_path: Path | None = None,
    lock_path: Path | None = None,
) -> CapabilityLockCheck:
    """Verify truth/capability.yaml is frozen/approved and matches scanners.lock."""
    cap_path = (capability_path or DEFAULT_CAPABILITY_PATH).resolve()
    yaml = YAML(typ="safe")
    cap_doc = yaml.load(cap_path.read_text(encoding="utf-8")) or {}
    errors: list[str] = []

    if cap_doc.get("frozen") is not True:
        errors.append("truth/capability.yaml is not frozen=true")
    if cap_doc.get("review_status") != "approved":
        errors.append(f"truth/capability.yaml review_status={cap_doc.get('review_status')!r}")

    lock_entries = load_scanners_lock(lock_path)
    cap_scanners = cap_doc.get("scanners") or {}

    if len(lock_entries) != 8:
        errors.append(f"Expected 8 active scanners in scanners.lock, found {len(lock_entries)}")

    versions: dict[str, str] = {}
    digests: dict[str, str] = {}
    for name, entry in sorted(lock_entries.items()):
        versions[name] = entry.version
        digests[name] = entry.image_digest
        cap_entry = cap_scanners.get(name)
        if not cap_entry:
            errors.append(f"Scanner {name!r} missing from truth/capability.yaml")
            continue
        if str(cap_entry.get("version")) != str(entry.version):
            cap_ver = cap_entry.get("version")
            errors.append(
                f"Version mismatch for {name!r}: lock={entry.version} vs cap={cap_ver}"
            )

    return CapabilityLockCheck(
        ok=len(errors) == 0,
        scanners=tuple(sorted(lock_entries.keys())),
        versions=versions,
        digests=digests,
        errors=tuple(errors),
    )


def create_or_get_benchmark_experiment(
    session: Session,
    *,
    admin_engine: Engine,
    name: str,
    case_ids: list[int],
    workflow_ids: list[int],
    scanner_ids: list[int],
    manifest_extra: dict[str, Any] | None = None,
) -> Experiment:
    """Create (via gamut_owner) or reuse the Part A benchmark Experiment row."""
    manifest = {
        "name": name,
        "workflow_ids": sorted(set(workflow_ids)),
        "case_ids": sorted(set(case_ids)),
        "scanner_ids": sorted(set(scanner_ids)),
        **(manifest_extra or {}),
    }
    canonical_manifest = json.dumps(manifest, sort_keys=True, separators=(",", ":"))
    manifest_hash = hashlib.sha256(canonical_manifest.encode("utf-8")).hexdigest()

    existing = session.scalars(
        select(Experiment).where(
            Experiment.source == "benchmark",
            Experiment.manifest_hash == manifest_hash,
        )
    ).first()
    if existing is not None:
        return existing

    by_name = session.scalars(
        select(Experiment).where(
            Experiment.source == "benchmark",
            Experiment.manifest["name"].astext == name,
        )
    ).first()
    if by_name is not None:
        return by_name

    with admin_engine.begin() as conn:
        conn.execute(text("SET LOCAL ROLE gamut_owner"))
        exp_id = conn.execute(
            text(
                "INSERT INTO experiment (source, manifest, manifest_hash) "
                "VALUES ('benchmark', CAST(:manifest AS jsonb), :mhash) RETURNING id"
            ),
            {"manifest": canonical_manifest, "mhash": manifest_hash},
        ).scalar_one()
    session.expire_all()
    exp = session.get(Experiment, int(exp_id))
    assert exp is not None
    return exp


def enqueue_missing_part_a_jobs(
    session: Session,
    *,
    experiment_id: int,
    case_ids: list[int],
    scanner_ids: list[int],
) -> int:
    """Idempotently enqueue scan_variant jobs for mutant, hardened, twin variants."""
    cases = list(session.scalars(select(Case).where(Case.id.in_(case_ids))).all())
    needed_pairs: list[tuple[int, int]] = []
    for c in cases:
        variant_ids = [c.mutant_variant_id, c.hardened_variant_id, c.twin_variant_id]
        for vid in variant_ids:
            if vid is None:
                continue
            for sid in scanner_ids:
                needed_pairs.append((sid, int(vid)))

    existing_execs = session.scalars(
        select(Execution).where(
            Execution.experiment_id == experiment_id,
            Execution.is_canonical.is_(True),
            Execution.status.in_(tuple(TERMINAL_EXECUTION_STATUSES)),
        )
    ).all()
    done_pairs = {(ex.scanner_id, ex.variant_id) for ex in existing_execs}

    active_jobs = session.scalars(
        select(Job).where(
            Job.experiment_id == experiment_id,
            Job.state.in_(("queued", "running")),
        )
    ).all()
    queued_pairs = {
        (int(j.payload["scanner_id"]), int(j.payload["variant_id"]))
        for j in active_jobs
        if "scanner_id" in j.payload and "variant_id" in j.payload
    }

    tasks: list[dict[str, Any]] = []
    seen_new: set[tuple[int, int]] = set()
    for sid, vid in needed_pairs:
        key = (sid, vid)
        if key in done_pairs or key in queued_pairs or key in seen_new:
            continue
        seen_new.add(key)
        tasks.append(
            {"experiment_id": experiment_id, "scanner_id": sid, "variant_id": vid}
        )

    if tasks:
        enqueue_scan_jobs(session, experiment_id=experiment_id, tasks=tasks)
    return len(tasks)


def run_part_a_workers(
    engine: Engine,
    *,
    workers: int = 4,
    runs_root: Path | None = None,
    verify_digest: bool = True,
    stop_event: threading.Event | None = None,
) -> int:
    """Drain queued Part A scan jobs using bounded worker threads."""
    if workers <= 1:
        cfg = WorkerConfig(
            worker_id="part-a-worker-1",
            runs_root=runs_root,
            verify_digest=verify_digest,
        )
        return run_worker_loop(
            engine, cfg, stop_when_empty=True, stop_event=stop_event
        )

    def _run_one(idx: int) -> int:
        cfg = WorkerConfig(
            worker_id=f"part-a-worker-{idx}",
            runs_root=runs_root,
            verify_digest=verify_digest,
        )
        return run_worker_loop(
            engine, cfg, stop_when_empty=True, stop_event=stop_event
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        counts = list(pool.map(_run_one, range(1, workers + 1)))
    return sum(counts)


def format_progress_snapshot(
    engine: Engine,
    *,
    experiment_id: int,
    workers: int,
) -> tuple[str, dict[str, int]]:
    """Query live job/execution counts and format a compact progress line."""
    with engine.connect() as conn:
        job_rows = conn.execute(
            text("SELECT state, count(*) FROM job WHERE experiment_id = :eid GROUP BY state"),
            {"eid": experiment_id},
        ).fetchall()
        scanner_rows = conn.execute(
            text(
                "SELECT s.name, ex.status, count(*) "
                "FROM execution ex JOIN scanner s ON s.id = ex.scanner_id "
                "WHERE ex.experiment_id = :eid AND ex.is_canonical = true "
                "GROUP BY s.name, ex.status"
            ),
            {"eid": experiment_id},
        ).fetchall()

    jobs = {str(r[0]): int(r[1]) for r in job_rows}
    completed = jobs.get("completed", 0)
    queued = jobs.get("queued", 0)
    running = jobs.get("running", 0)
    failed_jobs = jobs.get("failed", 0)
    total = completed + queued + running + failed_jobs

    sc_done: dict[str, int] = {}
    timed_out = 0
    failed_execs = 0
    for s_name, st, cnt in scanner_rows:
        n = int(cnt)
        if st == "timed_out":
            timed_out += n
        elif st == "failed":
            failed_execs += n
        if st in TERMINAL_EXECUTION_STATUSES:
            sc_done[str(s_name)] = sc_done.get(str(s_name), 0) + n

    pct = (100.0 * completed / total) if total else 100.0
    sc_summary = " ".join(f"{k}={v}" for k, v in sorted(sc_done.items()))
    ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    line = (
        f"[{ts}] progress={completed}/{total} ({pct:.1f}%) "
        f"queued={queued} running={running} workers={workers} "
        f"failed={failed_execs} timed_out={timed_out} | {sc_summary}"
    )
    return line, {
        "total": total,
        "completed": completed,
        "queued": queued,
        "running": running,
        "failed_jobs": failed_jobs,
        "failed_execs": failed_execs,
        "timed_out": timed_out,
    }


def load_manifest_case_ids(manifest_path: Path) -> list[int]:
    """Load authoritative Part A case IDs from a dataset manifest JSON."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return sorted({int(c["case_id"]) for c in data.get("cases", [])})


def summarize_experiment_executions(
    session: Session,
    *,
    experiment_id: int,
    variant_ids: set[int] | None = None,
) -> dict[str, Any]:
    """Return per-scanner execution status counts for an experiment."""
    scanners = {s.id: s for s in session.scalars(select(Scanner)).all()}
    stmt = select(Execution).where(
        Execution.experiment_id == experiment_id,
        Execution.is_canonical.is_(True),
    )
    if variant_ids is not None:
        stmt = stmt.where(Execution.variant_id.in_(variant_ids or {-1}))
    execs = session.scalars(stmt).all()

    by_scanner: dict[str, dict[str, Any]] = {}
    for sid, sc in sorted(scanners.items(), key=lambda kv: kv[1].name):
        by_scanner[sc.name] = {
            "scanner_id": sid,
            "version": sc.version,
            "image_digest": sc.image_digest,
            "attempted": 0,
            "completed_with_findings": 0,
            "completed_zero_findings": 0,
            "unsupported": 0,
            "skipped": 0,
            "failed": 0,
            "timed_out": 0,
            "incomplete": 0,
        }

    for ex in execs:
        sc = scanners.get(ex.scanner_id)
        if sc is None:
            continue
        bucket = by_scanner[sc.name]
        bucket["attempted"] += 1
        bucket[ex.status] = bucket.get(ex.status, 0) + 1

    return {
        "experiment_id": experiment_id,
        "generated_at": datetime.now(UTC).isoformat(),
        "total_canonical_executions": len(execs),
        "scanners": by_scanner,
    }


def run_part_a_benchmark_and_eval(
    session_factory: Any,
    *,
    app_engine: Engine,
    admin_engine: Engine,
    experiment_name: str = "part-a-benchmark-v1",
    workers: int = 4,
    manifest_path: Path | None = None,
    scanner_names: Sequence[str] | None = None,
    output_suffix: str = "",
    results_dir: Path | None = None,
    log_file: Path | None = None,
    progress_interval_seconds: float = 10.0,
    verify_digest: bool = True,
    runs_root: Path | None = None,
    exec_summary_path: Path | None = None,
    metrics_out_path: Path | None = None,
) -> dict[str, Any]:
    """Run Step H verification, Step I 8-scanner execution, and Step J evaluation."""
    lock_check = verify_frozen_capability_and_lock()
    if not lock_check.ok:
        raise RuntimeError(f"Pre-benchmark capability/lock check failed: {lock_check.errors}")

    res_dir = (results_dir or DEFAULT_RESULTS_DIR).resolve()
    res_dir.mkdir(parents=True, exist_ok=True)

    if log_file is None:
        DEFAULT_LOGS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
        resolved_log = DEFAULT_LOGS_DIR / f"part_a_benchmark_{stamp}.log"
    else:
        resolved_log = log_file.resolve()
        resolved_log.parent.mkdir(parents=True, exist_ok=True)

    def _emit(msg: str) -> None:
        print(msg, flush=True)
        with resolved_log.open("a", encoding="utf-8") as fh:
            fh.write(msg + "\n")

    lock_conn = admin_engine.connect()
    got_lock = bool(
        lock_conn.execute(
            text("SELECT pg_try_advisory_lock(:lid)"),
            {"lid": BENCHMARK_ADVISORY_LOCK_ID},
        ).scalar_one()
    )
    if not got_lock:
        lock_conn.close()
        raise RuntimeError(
            "Another Part A benchmark instance is already running (advisory lock held)."
        )

    stop_event = threading.Event()
    prev_sigint = signal.getsignal(signal.SIGINT)
    prev_sigterm = signal.getsignal(signal.SIGTERM)

    def _handle_sig(signum: int, _frame: Any) -> None:
        if not stop_event.is_set():
            ts = datetime.now(UTC).isoformat()
            _emit(f"[{ts}] Received signal {signum}; draining active workers...")
            stop_event.set()

    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGINT, _handle_sig)
        signal.signal(signal.SIGTERM, _handle_sig)

    try:
        with session_factory.begin() as session:
            scanners = sync_scanners_to_db(session)
            if scanner_names is not None:
                wanted = set(scanner_names)
                unknown = wanted - set(scanners.keys())
                if unknown:
                    raise ValueError(f"Unknown scanner(s): {sorted(unknown)}")
                scanner_ids = [s.id for name, s in scanners.items() if name in wanted]
            else:
                scanner_ids = [s.id for s in scanners.values()]

            manifest_case_ids: list[int] | None = None
            if manifest_path is not None:
                manifest_case_ids = load_manifest_case_ids(manifest_path)

            case_stmt = (
                select(Case)
                .join(Workflow, Case.workflow_id == Workflow.id)
                .where(
                    Workflow.part.in_(("A", "synthetic")),
                    Case.review_status == "accepted",
                )
                .order_by(Case.id.asc())
            )
            if manifest_case_ids is not None:
                case_stmt = case_stmt.where(Case.id.in_(manifest_case_ids or [-1]))
            accepted_cases = list(session.scalars(case_stmt).all())
            case_ids = [c.id for c in accepted_cases]
            workflow_ids = sorted({c.workflow_id for c in accepted_cases})
            manifest_variant_ids: set[int] = set()
            for c in accepted_cases:
                for vid in (c.hardened_variant_id, c.mutant_variant_id, c.twin_variant_id):
                    if vid is not None:
                        manifest_variant_ids.add(int(vid))

            exp = create_or_get_benchmark_experiment(
                session,
                admin_engine=admin_engine,
                name=experiment_name,
                case_ids=case_ids,
                workflow_ids=workflow_ids,
                scanner_ids=scanner_ids,
                manifest_extra={"capability_lock": asdict(lock_check)},
            )
            experiment_id = exp.id
            # Exclusive advisory lock held: recover any abandoned running jobs immediately.
            recovered = recover_stale_jobs(session, stale_after_seconds=0, max_attempts=3)
            newly_queued = enqueue_missing_part_a_jobs(
                session,
                experiment_id=experiment_id,
                case_ids=case_ids,
                scanner_ids=scanner_ids,
            )

        _emit(
            f"[{datetime.now(UTC).isoformat()}] Benchmark started: experiment_id={experiment_id} "
            f"workers={workers} recovered_jobs={recovered} newly_queued={newly_queued} "
            f"log={resolved_log}"
        )

        monitor_done = threading.Event()

        def _monitor() -> None:
            while not monitor_done.wait(progress_interval_seconds):
                try:
                    line, _ = format_progress_snapshot(
                        app_engine, experiment_id=experiment_id, workers=workers
                    )
                    _emit(line)
                except Exception as exc:
                    _emit(f"[{datetime.now(UTC).isoformat()}] progress_query_error={exc}")

        monitor_thread = threading.Thread(target=_monitor, daemon=True)
        monitor_thread.start()
        try:
            processed_jobs = run_part_a_workers(
                app_engine,
                workers=workers,
                runs_root=runs_root,
                verify_digest=verify_digest,
                stop_event=stop_event,
            )
        finally:
            monitor_done.set()
            monitor_thread.join(timeout=5.0)

        final_line, counts = format_progress_snapshot(
            app_engine, experiment_id=experiment_id, workers=workers
        )
        _emit(final_line)

        if stop_event.is_set() or counts["queued"] > 0 or counts["running"] > 0:
            _emit(
                f"[{datetime.now(UTC).isoformat()}] Interrupted/incomplete run: "
                f"processed={processed_jobs} remaining_queued={counts['queued']} "
                f"running={counts['running']}"
            )
            return {
                "status": "interrupted",
                "experiment_id": experiment_id,
                "recovered_jobs": recovered,
                "newly_queued": newly_queued,
                "processed_jobs": processed_jobs,
                "counts": counts,
                "log_file": str(resolved_log),
            }

        with session_factory.begin() as session:
            decisions = run_matching_for_experiment(
                session,
                experiment_id=experiment_id,
                tolerances=ALLOWED_TOLERANCES,
                allowed_case_ids=case_ids,
            )
            match_summaries: dict[str, dict[str, int]] = {t: {} for t in ALLOWED_TOLERANCES}
            for d in decisions:
                bucket = match_summaries.setdefault(d.tolerance_used, {})
                bucket[d.outcome] = bucket.get(d.outcome, 0) + 1

            exec_summary = summarize_experiment_executions(
                session,
                experiment_id=experiment_id,
                variant_ids=manifest_variant_ids,
            )
            metrics_by_tolerance = {
                tol: compute_benchmark_metrics(
                    session,
                    tolerance=tol,
                    case_ids=case_ids,
                    experiment_id=experiment_id,
                )
                for tol in ALLOWED_TOLERANCES
            }

        exec_path = (
            exec_summary_path or (res_dir / f"part_a_execution_summary{output_suffix}.json")
        ).resolve()
        metrics_path = (
            metrics_out_path or (res_dir / f"part_a_metrics{output_suffix}.json")
        ).resolve()
        exec_path.write_text(json.dumps(exec_summary, indent=2), encoding="utf-8")
        metrics_path.write_text(
            json.dumps(
                {
                    "experiment_id": experiment_id,
                    "experiment_name": experiment_name,
                    "newly_queued_jobs": newly_queued,
                    "processed_jobs": processed_jobs,
                    "match_summaries": match_summaries,
                    "metrics_by_tolerance": metrics_by_tolerance,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        _emit(
            f"[{datetime.now(UTC).isoformat()}] Benchmark & evaluation complete: "
            f"metrics={metrics_path} exec_summary={exec_path}"
        )
        return {
            "status": "completed",
            "experiment_id": experiment_id,
            "recovered_jobs": recovered,
            "newly_queued": newly_queued,
            "processed_jobs": processed_jobs,
            "exec_summary_path": str(exec_path),
            "metrics_path": str(metrics_path),
            "log_file": str(resolved_log),
            "exec_summary": exec_summary,
        }
    finally:
        if threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGINT, prev_sigint)
            signal.signal(signal.SIGTERM, prev_sigterm)
        try:
            lock_conn.execute(
                text("SELECT pg_advisory_unlock(:lid)"),
                {"lid": BENCHMARK_ADVISORY_LOCK_ID},
            )
        finally:
            lock_conn.close()
