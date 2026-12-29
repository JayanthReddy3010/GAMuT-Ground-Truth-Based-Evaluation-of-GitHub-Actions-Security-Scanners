"""Database, backend, frontend, and lifecycle orchestration for GAMuT."""

from __future__ import annotations

import os
import signal
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

from setup_lib.checks import (
    check_port_open,
    read_env_map,
    resolve_npm_executable,
    venv_bin_dir,
    venv_python_path,
)

RUN_DIR_NAME = ".gamut_run"


def _run_checked(cmd: list[str], cwd: Path, err_hint: str) -> None:
    proc = subprocess.run(cmd, cwd=str(cwd))
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({' '.join(cmd)}): {err_hint}")


def wait_for_postgres(repo_root: Path, timeout_s: int = 60) -> None:
    """Ensure gamut-postgres is running (starting via Compose if needed) and wait for pg_isready."""
    insp = subprocess.run(
        ["docker", "inspect", "--format", "{{.State.Running}}", "gamut-postgres"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    already_running = insp.returncode == 0 and insp.stdout.strip().lower() == "true"
    if not already_running:
        _run_checked(
            ["docker", "compose", "up", "-d"],
            repo_root,
            "Ensure Docker Desktop is running with WSL2 integration enabled.",
        )
    env = read_env_map(repo_root / ".env")
    user = env.get("POSTGRES_USER", "gamut")
    db = env.get("POSTGRES_DB", "gamut")
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        proc = subprocess.run(
            ["docker", "exec", "gamut-postgres", "pg_isready", "-U", user, "-d", db],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            return
        time.sleep(1.0)
    raise RuntimeError(
        f"PostgreSQL container 'gamut-postgres' did not become ready within {timeout_s}s. "
        "Inspect logs: docker logs gamut-postgres"
    )


def ensure_test_database(repo_root: Path) -> None:
    """Create isolated `gamut_test` database if absent (never drops or modifies existing DBs)."""
    env = read_env_map(repo_root / ".env")
    user = env.get("POSTGRES_USER", "gamut")
    db = env.get("POSTGRES_DB", "gamut")
    exists = subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            "gamut-postgres",
            "psql",
            "-U",
            user,
            "-d",
            db,
            "-Atc",
            "SELECT 1 FROM pg_database WHERE datname='gamut_test';",
        ],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if exists.returncode != 0:
        raise RuntimeError(f"Failed to query pg_database: {exists.stderr.strip()}")
    if exists.stdout.strip() != "1":
        _run_checked(
            [
                "docker",
                "exec",
                "-i",
                "gamut-postgres",
                "psql",
                "-U",
                user,
                "-d",
                db,
                "-c",
                "CREATE DATABASE gamut_test;",
            ],
            repo_root,
            "Verify PostgreSQL superuser credentials in .env.",
        )


def ensure_python_env(repo_root: Path) -> None:
    """Synchronize .venv from uv.lock using Python 3.13."""
    _run_checked(
        ["uv", "sync", "--python", "3.13"],
        repo_root,
        "Install Python 3.13 via `uv python install 3.13` and retry.",
    )


def ensure_frontend_deps(repo_root: Path, *, force: bool = False) -> None:
    """Install frontend dependencies via `npm ci` when missing or stale."""
    fe_dir = repo_root / "frontend"
    lock_file = fe_dir / "package-lock.json"
    installed_marker = fe_dir / "node_modules" / ".package-lock.json"
    if not force and installed_marker.is_file() and lock_file.is_file():
        if installed_marker.stat().st_mtime >= lock_file.stat().st_mtime:
            print("[frontend] node_modules already synchronized with package-lock.json.")
            return
    _run_checked(
        [resolve_npm_executable(), "ci"],
        fe_dir,
        "Run `cd frontend && npm ci` and verify Node.js >= 20.",
    )


def _ensure_app_role(repo_root: Path) -> None:
    """Create or update GAMUT_APP_USER role password on a fresh PostgreSQL instance."""
    env = read_env_map(repo_root / ".env")
    app_user = os.environ.get("GAMUT_APP_USER") or env.get("GAMUT_APP_USER", "gamut_app")
    app_pw = os.environ.get("GAMUT_APP_PASSWORD") or env.get("GAMUT_APP_PASSWORD") or env.get("POSTGRES_PASSWORD", "")
    admin_user = os.environ.get("POSTGRES_USER") or env.get("POSTGRES_USER", "gamut")
    if not app_user or not app_pw or app_user == admin_user:
        return
    import textwrap

    py = venv_python_path(repo_root)
    if not py.is_file():
        return
    code = textwrap.dedent("""
        import os
        from psycopg import sql
        from gamut.db.engine import create_admin_engine

        u, p = os.environ["_SEED_APP_U"], os.environ["_SEED_APP_P"]
        eng = create_admin_engine()
        raw = eng.raw_connection()
        try:
            with raw.cursor() as cur:
                cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (u,))
                if cur.fetchone():
                    cur.execute(
                        sql.SQL("ALTER ROLE {} WITH LOGIN NOINHERIT PASSWORD {}").format(
                            sql.Identifier(u), sql.Literal(p)
                        )
                    )
                else:
                    cur.execute(
                        sql.SQL("CREATE ROLE {} LOGIN NOINHERIT PASSWORD {}").format(
                            sql.Identifier(u), sql.Literal(p)
                        )
                    )
            raw.commit()
        finally:
            raw.close()
            eng.dispose()
    """)
    sub_env = os.environ.copy()
    sub_env["_SEED_APP_U"] = app_user
    sub_env["_SEED_APP_P"] = app_pw
    proc = subprocess.run([str(py), "-c", code], cwd=str(repo_root), env=sub_env, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to configure role {app_user}: {proc.stderr}")


def _worker_has_auth_error(worker_status: object) -> bool:
    """Return True when worker status reports a database authentication failure."""
    if not isinstance(worker_status, dict):
        return False
    err = str(worker_status.get("last_error") or "").lower()
    return "password authentication failed" in err


def verify_app_role_auth(repo_root: Path) -> None:
    """Verify application-role (gamut_app) PostgreSQL authentication without exposing secrets."""
    py = venv_python_path(repo_root)
    if not py.is_file():
        return
    env = read_env_map(repo_root / ".env")
    app_user = os.environ.get("GAMUT_APP_USER") or env.get("GAMUT_APP_USER", "gamut_app")
    code = (
        "from sqlalchemy import text\n"
        "from gamut.db.engine import create_app_engine\n"
        "eng = create_app_engine()\n"
        "try:\n"
        "    with eng.connect() as conn:\n"
        "        conn.execute(text('SELECT 1')).scalar_one()\n"
        "finally:\n"
        "    eng.dispose()\n"
    )
    proc = subprocess.run([str(py), "-c", code], cwd=str(repo_root), capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Application database authentication failed for role '{app_user}'. "
            "Verify GAMUT_APP_PASSWORD in .env matches PostgreSQL or run `./gamut.sh setup` "
            "to synchronize the role password safely without resetting data."
        )


def seed_database_if_empty(repo_root: Path) -> bool:
    """Restore data/seed/gamut_seed.sql.gz if benchmark tables are empty. Returns True if seeded."""
    seed_gz = repo_root / "data" / "seed" / "gamut_seed.sql.gz"
    if not seed_gz.is_file():
        return False
    py = venv_python_path(repo_root)
    if not py.is_file():
        raise RuntimeError(f"Missing virtual environment Python at {py}; run uv sync first.")

    import json
    import textwrap

    inspect_code = textwrap.dedent("""
        import json
        from sqlalchemy import text
        from gamut.db.engine import create_admin_engine

        tables = (
            "workflow",
            "variant",
            "case",
            "experiment",
            "execution",
            "finding",
            "match",
            "audit",
            "finding_label",
            "finding_sample_item",
            "ai_advisory_assessment",
            "ai_call",
            "job",
            "scanner",
        )
        e = create_admin_engine()
        try:
            with e.connect() as c:
                counts = {
                    t: c.execute(text(f'SELECT count(*) FROM public."{t}"')).scalar_one()
                    for t in tables
                }
        finally:
            e.dispose()
        print(json.dumps(counts))
    """)
    cnt_proc = subprocess.run(
        [str(py), "-c", inspect_code],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    if cnt_proc.returncode != 0:
        raise RuntimeError(f"Failed to inspect database state before seeding: {cnt_proc.stderr}")
    counts = json.loads(cnt_proc.stdout.strip())
    if counts["workflow"] > 0:
        return False
    non_scanner_tables = (
        "variant",
        "case",
        "experiment",
        "execution",
        "finding",
        "match",
        "audit",
        "finding_label",
        "finding_sample_item",
        "ai_advisory_assessment",
        "ai_call",
        "job",
    )
    non_scanner_populated = [t for t in non_scanner_tables if counts[t] > 0]
    if non_scanner_populated:
        raise RuntimeError(
            "Database has workflow=0 but unexpected non-empty tables before seed restoration: "
            + ", ".join(f"{t}={counts[t]}" for t in non_scanner_populated)
        )
    clear_pre_registered_scanners = counts["scanner"] > 0

    print(f"[seed] Restoring benchmark dataset from {seed_gz.name} ...")
    loader_code = textwrap.dedent("""
        import gzip
        import os
        import sys
        from pathlib import Path
        from gamut.db.engine import create_admin_engine

        seed_path = Path(sys.argv[1])
        clear_scanners = os.environ.get("_SEED_CLEAR_SCANNERS") == "1"
        engine = create_admin_engine()
        raw_conn = engine.raw_connection()
        try:
            with raw_conn.cursor() as cur:
                cur.execute("SET session_replication_role = replica")
                if clear_scanners:
                    # Pre-registered scanner rows (e.g. from sync-scanners before seeding) have IDs 1..8,
                    # whereas the canonical benchmark seed restores scanner IDs 9..16 referenced by FKs.
                    cur.execute("DELETE FROM public.rule_mapping")
                    cur.execute("DELETE FROM public.capability")
                    cur.execute("DELETE FROM public.scanner")
                with gzip.open(seed_path, "rt", encoding="utf-8") as fh:
                    buf = []
                    for line in fh:
                        stripped = line.strip()
                        if not buf and (not stripped or stripped.startswith("--") or stripped.startswith("\\\\")):
                            continue
                        buf.append(line)
                        if stripped.endswith(";"):
                            stmt = "".join(buf).strip()
                            buf.clear()
                            if stmt.upper().startswith("COPY ") and stmt.upper().endswith("FROM STDIN;"):
                                with cur.copy(stmt) as copy:
                                    for data_line in fh:
                                        if data_line == "\\\\.\\n" or data_line == "\\\\.":
                                            break
                                        copy.write(data_line)
                            else:
                                cur.execute(stmt)
            raw_conn.commit()
        except Exception:
            raw_conn.rollback()
            raise
        finally:
            raw_conn.close()
            engine.dispose()
    """)
    sub_env = os.environ.copy()
    sub_env["_SEED_CLEAR_SCANNERS"] = "1" if clear_pre_registered_scanners else "0"
    proc = subprocess.run(
        [str(py), "-c", loader_code, str(seed_gz)],
        cwd=str(repo_root),
        env=sub_env,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to seed database from {seed_gz}: {proc.stderr}")
    print("[seed] Benchmark dataset restored successfully.")
    return True


def initialize_database(repo_root: Path) -> None:
    """Verify DB connectivity, run Alembic migrations to head, seed if empty, and sync scanners.lock."""
    venv_bin = venv_bin_dir(repo_root)
    ext = ".exe" if os.name == "nt" else ""
    gamut_bin = str(venv_bin / f"gamut{ext}")
    alembic_bin = str(venv_bin / f"alembic{ext}")
    _run_checked([gamut_bin, "db-ping"], repo_root, "Check .env PostgreSQL settings.")
    _ensure_app_role(repo_root)
    verify_app_role_auth(repo_root)
    _run_checked([alembic_bin, "upgrade", "head"], repo_root, "Inspect alembic/versions/.")
    seed_database_if_empty(repo_root)
    _run_checked([gamut_bin, "sync-scanners"], repo_root, "Check scanners.lock and truth/.")


def _http_ok(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310
            return 200 <= resp.status < 400
    except (OSError, urllib.error.URLError):
        return False


def _http_json(url: str, timeout: float = 2.0) -> dict[str, object] | None:
    import json

    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310
            if not (200 <= resp.status < 400):
                return None
            return json.loads(resp.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, ValueError):
        return None


def _current_git_commit(repo_root: Path) -> str | None:
    if not (repo_root / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        return None


def _atomic_write_text(path: Path, content: str) -> None:
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def _find_repo_uvicorn_pids(repo_root: Path, proc_root: Path = Path("/proc")) -> list[int]:
    """Return PIDs of running `uvicorn gamut.api.app:app` processes owned by repo_root."""
    if os.name == "nt" and proc_root == Path("/proc"):
        repo_norm = str(repo_root.resolve()).lower()
        ps_script = (
            "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and "
            "$_.CommandLine -match 'uvicorn' -and $_.CommandLine -match 'gamut\\.api\\.app:app' } | "
            "Select-Object ProcessId, CommandLine | ConvertTo-Json -Compress"
        )
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if proc.returncode != 0 or not proc.stdout.strip():
                return []
            import json as _json

            data = _json.loads(proc.stdout)
            rows = data if isinstance(data, list) else [data]
            pids: list[int] = []
            for row in rows:
                pid = int(row.get("ProcessId", 0))
                cmd = str(row.get("CommandLine", "")).lower()
                if pid and pid != os.getpid() and repo_norm in cmd:
                    pids.append(pid)
            return pids
        except (OSError, subprocess.SubprocessError, ValueError):
            return []
    if not proc_root.is_dir():
        return []
    repo_real = str(repo_root.resolve())
    repo_prefix = repo_real.rstrip("/") + "/"
    pids: list[int] = []
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid == os.getpid():
            continue
        try:
            cmd_raw = (entry / "cmdline").read_bytes()
            if not cmd_raw:
                continue
            args = [a for a in cmd_raw.decode("utf-8", "replace").split("\x00") if a]
            if not any("uvicorn" in Path(a).name for a in args) or "gamut.api.app:app" not in args:
                continue
            cwd_match = False
            try:
                cwd_match = str((entry / "cwd").resolve()) == repo_real
            except OSError:
                pass
            arg_match = any(a == repo_real or a.startswith(repo_prefix) for a in args)
            if cwd_match or arg_match:
                pids.append(pid)
        except OSError:
            continue
    return pids


def _verify_windows_pid_ownership(pid: int, repo_root: Path) -> bool:
    """Verify via Win32_Process that pid (or its npm child) is a GAMuT process for repo_root."""
    if pid <= 0:
        return False
    repo_norm = str(repo_root.resolve()).lower()
    ps_script = (
        f"$q = [System.Collections.Generic.Queue[int]]::new(); $q.Enqueue({int(pid)}); "
        "$seen = [System.Collections.Generic.HashSet[int]]::new(); "
        "for ($d = 0; $d -lt 5 -and $q.Count -gt 0; $d++) { "
        "$n = $q.Count; for ($i = 0; $i -lt $n; $i++) { "
        "$cur = $q.Dequeue(); if (-not $seen.Add($cur)) { continue }; "
        "$p = Get-CimInstance Win32_Process -Filter \"ProcessId=$cur\" -EA SilentlyContinue; "
        "if ($p -and $p.CommandLine) { $p.CommandLine }; "
        "Get-CimInstance Win32_Process -Filter \"ParentProcessId=$cur\" -EA SilentlyContinue | "
        "ForEach-Object { $q.Enqueue([int]$_.ProcessId) } } }"
    )
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode != 0:
            return False
        for line in proc.stdout.splitlines():
            cmd = line.strip().lower()
            if not cmd or repo_norm not in cmd:
                continue
            is_backend = "uvicorn" in cmd and "gamut.api.app:app" in cmd
            is_frontend = "vite" in cmd or ("node" in cmd and "frontend" in cmd)
            if is_backend or is_frontend:
                return True
        return False
    except (OSError, subprocess.SubprocessError):
        return False


def _terminate_pid_gracefully(
    pid: int, timeout_s: float = 5.0, *, repo_root: Path | None = None
) -> bool:
    """Terminate a repository-owned process (and its tree) gracefully. Returns True if acted."""
    if not _pid_alive(pid):
        return False
    if os.name == "nt":
        if repo_root is not None and not _verify_windows_pid_ownership(pid, repo_root):
            print(
                f"[services] Refusing to terminate PID {pid}: "
                "not verified as a GAMuT-owned process for this repository."
            )
            return False
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return True
    try:
        pgid = os.getpgid(pid)
        if pgid == pid:
            os.killpg(pid, signal.SIGTERM)
        else:
            os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if not _pid_alive(pid):
            return True
        time.sleep(0.1)
    try:
        pgid = os.getpgid(pid)
        if pgid == pid:
            os.killpg(pid, signal.SIGKILL)
        else:
            os.kill(pid, signal.SIGKILL)
    except OSError:
        pass
    return True


def _current_source_fingerprint(repo_root: Path) -> str | None:
    import hashlib

    root = repo_root.resolve()
    h = hashlib.sha256()
    src_dir = root / "src" / "gamut"
    if src_dir.is_dir():
        for p in sorted(src_dir.rglob("*.py")):
            rel = p.relative_to(root).as_posix()
            h.update(rel.encode("utf-8"))
            h.update(b"\x00")
            h.update(p.read_bytes())
            h.update(b"\x00")
    lock_file = root / "scanners.lock"
    if lock_file.is_file():
        h.update(b"scanners.lock\x00")
        h.update(lock_file.read_bytes())
    return h.hexdigest()[:16]


def get_backend_runtime_info(repo_root: Path) -> dict[str, object]:
    """Inspect running backend/worker state and detect stale or unmanaged processes."""
    import json

    run_dir = repo_root / RUN_DIR_NAME
    be_pid_file = run_dir / "backend.pid"
    meta_file = run_dir / "backend.meta.json"
    managed_pid = _read_pid(be_pid_file)
    repo_pids = _find_repo_uvicorn_pids(repo_root)
    health_json = _http_json("http://127.0.0.1:8000/api/v1/health")
    http_ok = _http_ok("http://127.0.0.1:8000/api/v1/health")
    port_open = http_ok or check_port_open("127.0.0.1", 8000)
    worker_status = _http_json("http://127.0.0.1:8000/api/v1/worker/status") if http_ok else None
    current_commit = _current_git_commit(repo_root)
    current_fingerprint = _current_source_fingerprint(repo_root)
    running_commit: str | None = None
    running_fingerprint: str | None = (
        str(health_json.get("source_fingerprint"))
        if isinstance(health_json, dict) and health_json.get("source_fingerprint")
        else None
    )
    if meta_file.is_file() and managed_pid is not None:
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            if (
                meta.get("pid") == managed_pid
                and meta.get("repo_root") in (None, str(repo_root.resolve()))
            ):
                running_commit = meta.get("git_commit")
                if running_fingerprint is None and meta.get("source_fingerprint"):
                    running_fingerprint = str(meta.get("source_fingerprint"))
        except (OSError, ValueError):
            running_commit = None

    pid = managed_pid or (repo_pids[0] if repo_pids else None)
    managed = managed_pid is not None
    foreign_occupant = False
    if http_ok and isinstance(health_json, dict):
        if health_json.get("service") not in (None, "gamut-api"):
            foreign_occupant = True
        elif health_json.get("repo_root") not in (None, str(repo_root.resolve())):
            foreign_occupant = True
    elif http_ok and health_json is None and not managed and not repo_pids:
        foreign_occupant = True
    stale_reason: str | None = None
    if http_ok and not foreign_occupant:
        if not managed:
            stale_reason = "unmanaged backend process without .gamut_run/backend.pid"
        elif current_commit and running_commit != current_commit:
            stale_reason = f"running commit {running_commit or 'unknown'} != HEAD {current_commit[:8]}"
        elif (
            current_fingerprint
            and running_fingerprint
            and running_fingerprint != current_fingerprint
        ):
            stale_reason = (
                f"running source_fingerprint {running_fingerprint or 'unknown'} "
                f"!= current {current_fingerprint}"
            )
        elif isinstance(worker_status, dict) and worker_status.get("enabled") and not worker_status.get("alive"):
            stale_reason = "embedded background worker is not alive"
        elif _worker_has_auth_error(worker_status):
            stale_reason = "embedded background worker has database authentication error"

    return {
        "http_ok": http_ok,
        "port_open": port_open,
        "foreign_occupant": foreign_occupant,
        "pid": pid,
        "managed": managed,
        "running_commit": running_commit,
        "current_commit": current_commit,
        "running_fingerprint": running_fingerprint,
        "current_fingerprint": current_fingerprint,
        "stale": stale_reason is not None,
        "stale_reason": stale_reason,
        "worker_status": worker_status,
        "log_path": str(run_dir / "backend.log"),
    }


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes

            k32 = ctypes.windll.kernel32
            handle = k32.OpenProcess(0x1000, False, int(pid))
            if not handle:
                return False
            try:
                code = ctypes.c_ulong()
                if k32.GetExitCodeProcess(handle, ctypes.byref(code)):
                    return code.value == 259
                return False
            finally:
                k32.CloseHandle(handle)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _read_pid(pid_file: Path) -> int | None:
    if not pid_file.is_file():
        return None
    try:
        pid = int(pid_file.read_text(encoding="utf-8").strip())
        return pid if _pid_alive(pid) else None
    except ValueError:
        return None


def _service_lock(run_dir: Path):
    from contextlib import contextmanager

    @contextmanager
    def _ctx():
        lock_file = (run_dir / "services.lock").open("a+", encoding="utf-8")
        try:
            try:
                import fcntl

                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            except ImportError:
                pass
            yield
        finally:
            try:
                import fcntl

                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            except (ImportError, OSError):
                pass
            lock_file.close()

    return _ctx()


def start_services(repo_root: Path, *, timeout_s: int = 30) -> None:
    """Start FastAPI backend (:8000, with auto-worker) and Vite frontend (:5173)."""
    run_dir = repo_root / RUN_DIR_NAME
    run_dir.mkdir(parents=True, exist_ok=True)
    with _service_lock(run_dir):
        _start_services_locked(repo_root, run_dir, timeout_s=timeout_s)


def _start_services_locked(repo_root: Path, run_dir: Path, *, timeout_s: int = 30) -> None:
    import json

    verify_app_role_auth(repo_root)

    # Backend (and embedded auto-worker)
    be_pid_file = run_dir / "backend.pid"
    be_meta_file = run_dir / "backend.meta.json"
    info = get_backend_runtime_info(repo_root)
    if info.get("foreign_occupant"):
        raise RuntimeError(
            "Port 8000 is already in use by an unrelated or non-repo process; "
            "refusing to terminate it."
        )
    if info["http_ok"] and info["stale"]:
        print(f"[services] Restarting stale backend/worker ({info['stale_reason']}) ...")
        _stop_services_locked(repo_root, run_dir, with_db=False)
        info = get_backend_runtime_info(repo_root)

    if _read_pid(be_pid_file) is not None or info["http_ok"]:
        ws = info.get("worker_status") if isinstance(info.get("worker_status"), dict) else {}
        print(
            f"[services] Backend already running at http://127.0.0.1:8000 "
            f"(PID {info.get('pid') or 'unknown'}, worker_alive={ws.get('alive')}, log={run_dir / 'backend.log'})"
        )
    else:
        if check_port_open("127.0.0.1", 8000):
            raise RuntimeError("Port 8000 is already in use by another process.")
        be_log_path = run_dir / "backend.log"
        be_log = be_log_path.open("ab")
        env = os.environ.copy()
        env.setdefault("GAMUT_AUTO_WORKER", "1")
        popen_kwargs: dict[str, object] = {}
        if os.name == "nt":
            popen_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
        else:
            popen_kwargs["start_new_session"] = True
        proc = subprocess.Popen(
            [
                str(venv_python_path(repo_root)),
                "-m",
                "uvicorn",
                "gamut.api.app:app",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
            ],
            cwd=str(repo_root),
            env=env,
            stdout=be_log,
            stderr=subprocess.STDOUT,
            **popen_kwargs,
        )
        _atomic_write_text(be_pid_file, str(proc.pid))
        _atomic_write_text(
            be_meta_file,
            json.dumps(
                {
                    "pid": proc.pid,
                    "repo_root": str(repo_root.resolve()),
                    "git_commit": _current_git_commit(repo_root),
                    "source_fingerprint": _current_source_fingerprint(repo_root),
                    "log_path": str(be_log_path),
                },
                indent=2,
            )
            + "\n",
        )
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if _http_ok("http://127.0.0.1:8000/api/v1/health"):
                break
            if proc.poll() is not None:
                raise RuntimeError(f"Backend exited early; inspect {be_log_path}")
            time.sleep(0.5)
        else:
            _terminate_pid_gracefully(proc.pid)
            be_pid_file.unlink(missing_ok=True)
            be_meta_file.unlink(missing_ok=True)
            raise RuntimeError(f"Backend health check timed out; inspect {be_log_path}")

        worker_status = _http_json("http://127.0.0.1:8000/api/v1/worker/status") or {}
        auto_worker_on = env.get("GAMUT_AUTO_WORKER", "1").strip().lower() not in {"0", "false", "no", "off"}
        if auto_worker_on and (not worker_status.get("alive") or _worker_has_auth_error(worker_status)):
            _terminate_pid_gracefully(proc.pid)
            be_pid_file.unlink(missing_ok=True)
            be_meta_file.unlink(missing_ok=True)
            raise RuntimeError(
                f"Backend started (PID {proc.pid}) but embedded worker failed health/auth check: {worker_status}; "
                f"inspect {be_log_path}"
            )
        print(
            f"[services] Backend healthy at http://127.0.0.1:8000 "
            f"(PID {proc.pid}, worker={worker_status.get('worker_id')}, log={be_log_path})"
        )

    # Frontend
    fe_pid_file = run_dir / "frontend.pid"
    if _read_pid(fe_pid_file) is not None or _http_ok("http://127.0.0.1:5173"):
        print(
            f"[services] Frontend already running at http://127.0.0.1:5173 "
            f"(PID {_read_pid(fe_pid_file) or 'external'}, log={run_dir / 'frontend.log'})"
        )
    else:
        if check_port_open("127.0.0.1", 5173):
            raise RuntimeError("Port 5173 is already in use by another process.")
        fe_log_path = run_dir / "frontend.log"
        fe_log = fe_log_path.open("ab")
        fe_kwargs: dict[str, object] = {}
        if os.name == "nt":
            fe_kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
        else:
            fe_kwargs["start_new_session"] = True
        proc = subprocess.Popen(
            [resolve_npm_executable(), "run", "dev"],
            cwd=str(repo_root / "frontend"),
            stdout=fe_log,
            stderr=subprocess.STDOUT,
            **fe_kwargs,
        )
        _atomic_write_text(fe_pid_file, str(proc.pid))
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if _http_ok("http://127.0.0.1:5173"):
                break
            if proc.poll() is not None:
                raise RuntimeError(f"Frontend exited early; inspect {fe_log_path}")
            time.sleep(0.5)
        else:
            _terminate_pid_gracefully(proc.pid)
            fe_pid_file.unlink(missing_ok=True)
            raise RuntimeError(f"Frontend health check timed out; inspect {fe_log_path}")
        print(f"[services] Frontend reachable at http://127.0.0.1:5173 (PID {proc.pid}, log={fe_log_path})")


def stop_services(repo_root: Path, *, with_db: bool = False) -> None:
    """Stop managed (and repo-owned) backend/frontend processes, preserving PostgreSQL volumes."""
    run_dir = repo_root / RUN_DIR_NAME
    run_dir.mkdir(parents=True, exist_ok=True)
    with _service_lock(run_dir):
        _stop_services_locked(repo_root, run_dir, with_db=with_db)


def _stop_services_locked(repo_root: Path, run_dir: Path, *, with_db: bool = False) -> None:
    stopped_pids: set[int] = set()
    for name in ("frontend", "backend"):
        pid_file = run_dir / f"{name}.pid"
        pid = _read_pid(pid_file)
        if pid is not None:
            if _terminate_pid_gracefully(pid, repo_root=repo_root):
                stopped_pids.add(pid)
                print(f"[services] Stopped {name} (PID {pid})")
        if pid_file.exists():
            pid_file.unlink()
    meta_file = run_dir / "backend.meta.json"
    if meta_file.exists():
        meta_file.unlink()
    for extra_pid in _find_repo_uvicorn_pids(repo_root):
        if extra_pid not in stopped_pids:
            _terminate_pid_gracefully(extra_pid)
            print(f"[services] Stopped unmanaged repo backend/worker (PID {extra_pid})")
    if with_db:
        subprocess.run(["docker", "compose", "stop"], cwd=str(repo_root))
        print("[services] Stopped Docker Compose PostgreSQL container (volume preserved).")


def reset_environment(repo_root: Path, *, yes_destroy_data: bool, force: bool = False) -> None:
    """Explicitly destroy local PostgreSQL volumes and runtime PIDs after confirmation."""
    if not yes_destroy_data:
        raise RuntimeError("Refusing destructive reset without --yes-destroy-data.")
    if not force:
        ans = input(
            "WARNING: This will stop services and permanently DELETE the local PostgreSQL "
            "Docker volume (gamut_pgdata). Type 'RESET' to continue: "
        ).strip()
        if ans != "RESET":
            print("Reset cancelled.")
            return
    stop_services(repo_root, with_db=False)
    _run_checked(["docker", "compose", "down", "-v"], repo_root, "Check Docker status.")
    print("[reset] Local PostgreSQL volume removed.")
