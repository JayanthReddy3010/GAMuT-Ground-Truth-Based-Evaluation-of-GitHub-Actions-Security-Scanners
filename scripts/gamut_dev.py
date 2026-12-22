#!/usr/bin/env python3
"""Unified GAMuT fresh-clone setup, scanner provisioning, and service launcher."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from setup_lib.checks import ensure_env_file, run_doctor  # noqa: E402
from setup_lib.scanners import (  # noqa: E402
    ensure_semgrep_rules,
    evaluate_scanner_status,
    provision_scanners,
)
from setup_lib.services import (  # noqa: E402
    RUN_DIR_NAME,
    _http_ok,
    _read_pid,
    ensure_frontend_deps,
    ensure_python_env,
    ensure_test_database,
    get_backend_runtime_info,
    initialize_database,
    reset_environment,
    start_services,
    stop_services,
    wait_for_postgres,
)


def cmd_doctor(repo_root: Path) -> int:
    checks = run_doctor(repo_root)
    failed = False
    for c in checks:
        tag = "OK" if c.ok else "FAIL"
        print(f"[{tag}] {c.name}: {c.detail}")
        if not c.ok:
            if c.name != "env_file":
                failed = True
            if c.recovery:
                print(f"       Recovery: {c.recovery}")
    return 1 if failed else 0


def cmd_verify_scanners(repo_root: Path) -> int:
    statuses = evaluate_scanner_status(repo_root)
    failed = False
    for st in statuses:
        ok = st.status in {"exact_lock_digest", "local_build_verified"}
        if not ok:
            failed = True
        print(
            f"[{'OK' if ok else 'FAIL'}] {st.name} ({st.version}) tag={st.image_tag} "
            f"status={st.status} local_id={st.local_image_id or 'none'}"
        )
    if (repo_root / ".venv" / "bin" / "python").is_file():
        try:
            ensure_semgrep_rules(repo_root)
        except RuntimeError as exc:
            print(f"[FAIL] semgrep_rules: {exc}")
            failed = True
    return 1 if failed else 0


def cmd_setup(repo_root: Path, *, rebuild_scanners: bool = False, skip_scanners: bool = False) -> int:
    if cmd_doctor(repo_root) != 0:
        print("\nSetup aborted: resolve prerequisite check failures above.", file=sys.stderr)
        return 1
    _, created = ensure_env_file(repo_root)
    print(f"[env] {'.env created from .env.example (chmod 600)' if created else 'Existing .env preserved'}")
    ensure_python_env(repo_root)
    ensure_frontend_deps(repo_root)
    wait_for_postgres(repo_root)
    ensure_test_database(repo_root)
    initialize_database(repo_root)
    if not skip_scanners:
        provision_scanners(repo_root, rebuild=rebuild_scanners)
        ensure_semgrep_rules(repo_root)
    info = get_backend_runtime_info(repo_root)
    if info["http_ok"] and info["stale"]:
        print(
            f"[warn] Stale backend/worker detected on :8000 ({info['stale_reason']}). "
            "Run `./gamut.sh start` (or `./gamut.sh stop && ./gamut.sh start`) to reload updated code."
        )
    print("[setup] GAMuT setup complete.")
    return 0


def cmd_start(repo_root: Path, *, skip_scanners: bool = False) -> int:
    rc = cmd_setup(repo_root, skip_scanners=skip_scanners)
    if rc != 0:
        return rc
    start_services(repo_root)
    print("\nGAMuT is running:")
    print("  Dashboard UI : http://127.0.0.1:5173")
    print("  Backend API  : http://127.0.0.1:8000/docs")
    print("  Health Check : http://127.0.0.1:8000/api/v1/health")
    print("  Stop Command : ./gamut.sh stop")
    return 0


def cmd_status(repo_root: Path) -> int:
    info = get_backend_runtime_info(repo_root)
    be_ok = bool(info["http_ok"])
    fe_ok = _http_ok("http://127.0.0.1:5173")
    fe_pid = _read_pid(repo_root / RUN_DIR_NAME / "frontend.pid")
    ws = info.get("worker_status") if isinstance(info.get("worker_status"), dict) else {}
    stale_tag = f" STALE ({info['stale_reason']})" if info.get("stale") else ""
    print(f"Backend (:8000) : {'UP' if be_ok else 'DOWN'} (pid={info.get('pid') or 'none'}{stale_tag}, log={info['log_path']})")
    if be_ok:
        print(
            f"Worker (in-API) : {'ALIVE' if ws.get('alive') else 'DEAD'} "
            f"(id={ws.get('worker_id') or 'none'}, processed={ws.get('processed_jobs', 0)}, last_error={ws.get('last_error') or 'none'})"
        )
    else:
        print("Worker (in-API) : DOWN")
    print(f"Frontend (:5173): {'UP' if fe_ok else 'DOWN'} (pid={fe_pid or 'none'}, log={repo_root / RUN_DIR_NAME / 'frontend.log'})")
    return cmd_verify_scanners(repo_root)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="GAMuT setup, scanner provisioning, and service launcher")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Check prerequisites and environment")

    sp = sub.add_parser("setup", help="Idempotent first-time or repeat setup")
    sp.add_argument("--rebuild-scanners", action="store_true", help="Force rebuild of all 8 scanner images")
    sp.add_argument("--skip-scanners", action="store_true", help="Skip Docker scanner image builds")

    stp = sub.add_parser("start", help="Run setup if needed and start backend + frontend")
    stp.add_argument("--skip-scanners", action="store_true", help="Skip Docker scanner image builds")

    stop_p = sub.add_parser("stop", help="Stop managed backend and frontend processes")
    stop_p.add_argument("--with-db", action="store_true", help="Also stop PostgreSQL container (keeps volume)")

    sub.add_parser("status", help="Show service and scanner status")
    sub.add_parser("verify-scanners", help="Verify all 8 scanner images and Semgrep rules")

    rp = sub.add_parser("reset", help="Destructive reset of local PostgreSQL volume")
    rp.add_argument("--yes-destroy-data", action="store_true", help="Confirm local PostgreSQL volume deletion")
    rp.add_argument("--force", action="store_true", help="Skip interactive prompt (requires --yes-destroy-data)")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "doctor":
            return cmd_doctor(REPO_ROOT)
        if args.command == "setup":
            return cmd_setup(
                REPO_ROOT,
                rebuild_scanners=args.rebuild_scanners,
                skip_scanners=args.skip_scanners,
            )
        if args.command == "start":
            return cmd_start(REPO_ROOT, skip_scanners=args.skip_scanners)
        if args.command == "stop":
            stop_services(REPO_ROOT, with_db=args.with_db)
            return 0
        if args.command == "status":
            return cmd_status(REPO_ROOT)
        if args.command == "verify-scanners":
            return cmd_verify_scanners(REPO_ROOT)
        if args.command == "reset":
            reset_environment(REPO_ROOT, yes_destroy_data=args.yes_destroy_data, force=args.force)
            return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
