"""Unit and integration tests for Stage 4D setup automation (isolated, mocked Docker/subprocesses)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import gamut_dev  # noqa: E402
from setup_lib import checks, scanners, services  # noqa: E402


def test_platform_detection_and_mnt_c_guard(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(checks.platform, "system", lambda: "Windows")
    assert checks.detect_platform_mode() == "windows_native"

    monkeypatch.setattr(checks.platform, "system", lambda: "Linux")
    monkeypatch.setattr(checks.platform, "release", lambda: "6.6.87.2-microsoft-standard-WSL2")
    assert checks.detect_platform_mode() == "wsl2"

    assert checks.is_mnt_c_path(Path("/mnt/c/Users/dev/gamut")) is True
    assert checks.is_mnt_c_path(tmp_path) is False


def test_doctor_reports_missing_dependencies(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(checks, "detect_platform_mode", lambda: "wsl2")
    monkeypatch.setattr(checks.shutil, "which", lambda _name: None)
    monkeypatch.setattr(checks, "_run_version", lambda _cmd: (False, "not found"))
    res = {r.name: r for r in checks.run_doctor(tmp_path)}
    assert res["uv"].ok is False and "Install uv" in res["uv"].recovery
    assert res["node"].ok is False
    assert res["docker"].ok is False
    assert res["env_file"].ok is False


def test_ensure_env_file_idempotent_and_preserves_existing(tmp_path: Path) -> None:
    ex = tmp_path / ".env.example"
    ex.write_text(
        "POSTGRES_PASSWORD=CHANGE_ME_STRONG_POSTGRES_PASSWORD\n"
        "GAMUT_APP_PASSWORD=CHANGE_ME_STRONG_APP_PASSWORD\n"
        "POSTGRES_PORT=5433\n",
        encoding="utf-8",
    )
    env_p, created = checks.ensure_env_file(tmp_path)
    assert created is True
    parsed = checks.read_env_map(env_p)
    assert parsed["POSTGRES_PASSWORD"] != "CHANGE_ME_STRONG_POSTGRES_PASSWORD"
    assert parsed["GAMUT_APP_PASSWORD"] != "CHANGE_ME_STRONG_APP_PASSWORD"
    assert parsed["POSTGRES_PORT"] == "5433"

    # Second run must NOT overwrite existing .env
    before = env_p.read_text(encoding="utf-8")
    _, created2 = checks.ensure_env_file(tmp_path)
    assert created2 is False
    assert env_p.read_text(encoding="utf-8") == before


def test_scanner_lock_parsing_and_identity_states(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    lock_file = tmp_path / "scanners.lock"
    lock_file.write_text((REPO_ROOT / "scanners.lock").read_text(encoding="utf-8"), encoding="utf-8")
    for name in ("zizmor", "poutine", "actionlint", "semgrep", "scharf", "gitleaks", "scorecard", "octoscan"):
        d = tmp_path / "docker" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")

    lock_dict = scanners.load_lock_dict(lock_file)
    assert len(lock_dict["scanners"]) == 8
    assert "frizbee" not in lock_dict["scanners"]

    z_entry = lock_dict["scanners"]["zizmor"]
    scanners.compute_build_input_hash(tmp_path, "zizmor", z_entry)

    def fake_inspect(tag: str) -> tuple[str | None, str | None]:
        if tag == z_entry["image"]:
            return z_entry["image_digest"], None  # exact_lock_digest
        if "poutine" in tag:
            p_hash = scanners.compute_build_input_hash(tmp_path, "poutine", lock_dict["scanners"]["poutine"])
            return "sha256:local123", p_hash  # local_build_verified
        if "actionlint" in tag:
            return "sha256:old999", "outdated_hash"  # stale
        return None, None  # missing

    monkeypatch.setattr(scanners, "inspect_local_image", fake_inspect)
    by_name = {s.name: s for s in scanners.evaluate_scanner_status(tmp_path, lock_file)}
    assert by_name["zizmor"].status == "exact_lock_digest"
    assert by_name["poutine"].status == "local_build_verified"
    assert by_name["actionlint"].status == "stale"
    assert by_name["semgrep"].status == "missing"


def test_inspect_local_image_parses_json_safely(monkeypatch: pytest.MonkeyPatch) -> None:
    payload = json.dumps({"Id": "sha256:abc", "Config": {"Labels": None}})
    monkeypatch.setattr(
        scanners.subprocess,
        "run",
        lambda *a, **kw: MagicMock(returncode=0, stdout=payload),
    )
    img_id, lbl = scanners.inspect_local_image("gamut-zizmor:phase1")
    assert img_id == "sha256:abc"
    assert lbl is None


def test_wait_for_postgres_timeout_and_migration_calls(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / ".env").write_text("POSTGRES_USER=gamut\nPOSTGRES_DB=gamut\n", encoding="utf-8")
    monkeypatch.setattr(services, "_run_checked", lambda *a, **kw: None)
    monkeypatch.setattr(
        services.subprocess,
        "run",
        lambda *a, **kw: MagicMock(returncode=1, stdout="", stderr="not ready"),
    )
    monkeypatch.setattr(services.time, "sleep", lambda _s: None)
    with pytest.raises(RuntimeError, match="did not become ready"):
        services.wait_for_postgres(tmp_path, timeout_s=1)

    called: list[list[str]] = []
    monkeypatch.setattr(services, "_run_checked", lambda cmd, cwd, hint: called.append(cmd))
    services.initialize_database(tmp_path)
    assert [Path(c[0]).name for c in called] == ["gamut", "alembic", "gamut"]
    assert called[1][1:] == ["upgrade", "head"]
    assert called[2][1:] == ["sync-scanners"]


def test_reset_requires_explicit_confirmation_and_setup_is_idempotent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with pytest.raises(RuntimeError, match="yes-destroy-data"):
        services.reset_environment(tmp_path, yes_destroy_data=False)

    monkeypatch.setattr(gamut_dev, "cmd_doctor", lambda _r: 0)
    monkeypatch.setattr(gamut_dev, "ensure_env_file", lambda _r: (tmp_path / ".env", False))
    monkeypatch.setattr(gamut_dev, "ensure_python_env", lambda _r: None)
    monkeypatch.setattr(gamut_dev, "ensure_frontend_deps", lambda _r: None)
    monkeypatch.setattr(gamut_dev, "wait_for_postgres", lambda _r: None)
    monkeypatch.setattr(gamut_dev, "ensure_test_database", lambda _r: None)
    monkeypatch.setattr(gamut_dev, "initialize_database", lambda _r: None)
    monkeypatch.setattr(gamut_dev, "provision_scanners", lambda _r, rebuild=False: [])
    monkeypatch.setattr(gamut_dev, "ensure_semgrep_rules", lambda _r: None)

    assert gamut_dev.cmd_setup(tmp_path) == 0
    assert gamut_dev.cmd_setup(tmp_path) == 0


def test_start_port_conflict_and_safe_stop(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(services, "_http_ok", lambda _u: False)
    monkeypatch.setattr(services, "check_port_open", lambda _h, port: port == 8000)
    with pytest.raises(RuntimeError, match="Port 8000 is already in use"):
        services.start_services(tmp_path, timeout_s=1)

    # Safe stop removes stale PID files without calling docker compose down -v
    run_dir = tmp_path / services.RUN_DIR_NAME
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "backend.pid").write_text("999999", encoding="utf-8")
    services.stop_services(tmp_path, with_db=False)
    assert not (run_dir / "backend.pid").exists()


def test_seed_database_if_empty_handles_preregistered_scanners_and_errors(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import json

    seed_file = tmp_path / "data" / "seed" / "gamut_seed.sql.gz"
    seed_file.parent.mkdir(parents=True, exist_ok=True)
    seed_file.write_bytes(b"")
    py_bin = tmp_path / ".venv" / "bin" / "python"

    # 0. Missing .venv/bin/python when seed exists must raise instead of silently skipping
    with pytest.raises(RuntimeError, match="Missing virtual environment Python"):
        services.seed_database_if_empty(tmp_path)

    py_bin.parent.mkdir(parents=True, exist_ok=True)
    py_bin.write_text("", encoding="utf-8")

    def make_counts(**overrides: int) -> str:
        base = {
            "workflow": 0,
            "variant": 0,
            "case": 0,
            "experiment": 0,
            "execution": 0,
            "finding": 0,
            "match": 0,
            "audit": 0,
            "finding_label": 0,
            "finding_sample_item": 0,
            "ai_advisory_assessment": 0,
            "ai_call": 0,
            "job": 0,
            "scanner": 0,
        }
        base.update(overrides)
        return json.dumps(base)

    # 1. Inspection failure must raise instead of silently returning False
    monkeypatch.setattr(
        services.subprocess,
        "run",
        lambda *a, **kw: MagicMock(returncode=1, stdout="", stderr="db down"),
    )
    with pytest.raises(RuntimeError, match="Failed to inspect database state"):
        services.seed_database_if_empty(tmp_path)

    # 2. Already-populated workflow table skips seeding
    monkeypatch.setattr(
        services.subprocess,
        "run",
        lambda *a, **kw: MagicMock(
            returncode=0,
            stdout=make_counts(workflow=711, variant=1902, case=315, experiment=24, execution=16136, finding=25563, scanner=8),
            stderr="",
        ),
    )
    assert services.seed_database_if_empty(tmp_path) is False

    # 3. workflow=0 with non-scanner rows (experiment, ai_call, or job) raises without deleting scanners
    for non_scanner_col in ("experiment", "ai_call", "job"):
        sub_calls = 0

        def count_only_run(*a, _col=non_scanner_col, **kw):
            nonlocal sub_calls
            sub_calls += 1
            return MagicMock(
                returncode=0,
                stdout=make_counts(**{_col: 1, "scanner": 8}),
                stderr="",
            )

        monkeypatch.setattr(services.subprocess, "run", count_only_run)
        with pytest.raises(RuntimeError, match="unexpected non-empty tables"):
            services.seed_database_if_empty(tmp_path)
        assert sub_calls == 1

    # 4. workflow=0 with pre-registered scanners (e.g. from sync-scanners) sets _SEED_CLEAR_SCANNERS=1
    calls: list[dict[str, str]] = []

    def fake_run(*args, **kwargs):
        if len(calls) == 0:
            calls.append({"phase": "inspect"})
            return MagicMock(returncode=0, stdout=make_counts(scanner=8), stderr="")
        calls.append({"phase": "load", "clear": kwargs["env"]["_SEED_CLEAR_SCANNERS"]})
        return MagicMock(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(services.subprocess, "run", fake_run)
    assert services.seed_database_if_empty(tmp_path) is True
    assert calls[1] == {"phase": "load", "clear": "1"}


def test_stale_backend_detection_restart_and_stop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import json

    run_dir = tmp_path / services.RUN_DIR_NAME
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "backend.pid").write_text("424242", encoding="utf-8")
    (run_dir / "backend.meta.json").write_text(
        json.dumps({"pid": 424242, "git_commit": "oldcommit123"}),
        encoding="utf-8",
    )

    monkeypatch.setattr(services, "_read_pid", lambda p: 424242 if p.name == "backend.pid" else None)
    monkeypatch.setattr(services, "_find_repo_uvicorn_pids", lambda _r: [424242])
    monkeypatch.setattr(services, "_http_ok", lambda _u: True)
    monkeypatch.setattr(
        services,
        "_http_json",
        lambda _u: {"enabled": True, "alive": True, "worker_id": "w1"},
    )
    monkeypatch.setattr(services, "_current_git_commit", lambda _r: "newcommit456")

    info = services.get_backend_runtime_info(tmp_path)
    assert info["stale"] is True
    assert "oldcommit123" in str(info["stale_reason"])

    # Up-to-date commit with alive worker is NOT stale
    monkeypatch.setattr(services, "_current_git_commit", lambda _r: "oldcommit123")
    info_ok = services.get_backend_runtime_info(tmp_path)
    assert info_ok["stale"] is False

    # Dead embedded worker marks backend stale
    monkeypatch.setattr(
        services,
        "_http_json",
        lambda _u: {"enabled": True, "alive": False, "worker_id": "w1"},
    )
    info_dead = services.get_backend_runtime_info(tmp_path)
    assert info_dead["stale"] is True
    assert "worker" in str(info_dead["stale_reason"]).lower()

    # stop_services terminates unmanaged repo uvicorn PIDs and removes backend.meta.json
    terminated: list[int] = []
    monkeypatch.setattr(services, "_read_pid", lambda _p: None)
    monkeypatch.setattr(services, "_find_repo_uvicorn_pids", lambda _r: [98765])
    monkeypatch.setattr(services, "_terminate_pid_gracefully", lambda pid: terminated.append(pid))
    services.stop_services(tmp_path, with_db=False)
    assert terminated == [98765]
    assert not (run_dir / "backend.meta.json").exists()

    # start_services restarts stale backend before launching new uvicorn
    stopped_calls: list[bool] = []
    monkeypatch.setattr(
        services,
        "get_backend_runtime_info",
        lambda _r: {
            "http_ok": True,
            "pid": 111,
            "managed": False,
            "stale": True,
            "stale_reason": "unmanaged",
            "worker_status": {},
            "log_path": str(run_dir / "backend.log"),
        }
        if not stopped_calls
        else {
            "http_ok": False,
            "pid": None,
            "managed": False,
            "stale": False,
            "stale_reason": None,
            "worker_status": None,
            "log_path": str(run_dir / "backend.log"),
        },
    )
    monkeypatch.setattr(services, "_stop_services_locked", lambda _r, _rd, with_db=False: stopped_calls.append(with_db))
    monkeypatch.setattr(services, "check_port_open", lambda _h, port: port == 8000)
    with pytest.raises(RuntimeError, match="Port 8000 is already in use"):
        services.start_services(tmp_path, timeout_s=1)
    assert stopped_calls == [False]


def test_proc_matching_metadata_pid_guard_and_worker_fail_cleanup(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import json

    repo = tmp_path / "gamut"
    other_repo = tmp_path / "gamut_v2"
    repo.mkdir()
    other_repo.mkdir()

    # Fake /proc entries: 1001 belongs to repo, 1002 belongs to prefix-similar other_repo, 1003 is postgres
    fake_proc = tmp_path / "proc"
    for pid_str, args, cwd_target in (
        ("1001", [f"{repo}/.venv/bin/python", "-m", "uvicorn", "gamut.api.app:app"], repo),
        ("1002", [f"{other_repo}/.venv/bin/python", "-m", "uvicorn", "gamut.api.app:app"], other_repo),
        ("1003", ["postgres", "-D", "/var/lib/postgresql/data"], repo),
    ):
        pdir = fake_proc / pid_str
        pdir.mkdir(parents=True)
        (pdir / "cmdline").write_bytes("\x00".join(args).encode("utf-8") + b"\x00")
        (pdir / "cwd").symlink_to(cwd_target)

    matched = services._find_repo_uvicorn_pids(repo, proc_root=fake_proc)
    assert matched == [1001]

    # Missing git binary returns None cleanly
    monkeypatch.setattr(
        services.subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(FileNotFoundError("git")),
    )
    (repo / ".git").mkdir()
    assert services._current_git_commit(repo) is None

    # Stale metadata with mismatched PID is ignored (marks backend stale)
    run_dir = repo / services.RUN_DIR_NAME
    run_dir.mkdir(parents=True)
    (run_dir / "backend.pid").write_text("1001", encoding="utf-8")
    (run_dir / "backend.meta.json").write_text(
        json.dumps({"pid": 9999, "git_commit": "abc123"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(services, "_read_pid", lambda p: 1001 if p.name == "backend.pid" else None)
    monkeypatch.setattr(services, "_find_repo_uvicorn_pids", lambda _r: [1001])
    monkeypatch.setattr(services, "_http_ok", lambda _u: True)
    monkeypatch.setattr(services, "_http_json", lambda _u: {"enabled": True, "alive": True})
    monkeypatch.setattr(services, "_current_git_commit", lambda _r: "abc123")
    info = services.get_backend_runtime_info(repo)
    assert info["running_commit"] is None
    assert info["stale"] is True

    # Failed worker startup terminates spawned backend PID and cleans up files
    cleaned: list[int] = []
    monkeypatch.setattr(
        services,
        "get_backend_runtime_info",
        lambda _r: {"http_ok": False, "pid": None, "managed": False, "stale": False, "stale_reason": None, "worker_status": None, "log_path": ""},
    )
    monkeypatch.setattr(services, "_read_pid", lambda _p: None)
    monkeypatch.setattr(services, "check_port_open", lambda _h, _p: False)
    fake_proc_obj = MagicMock(pid=55555)
    fake_proc_obj.poll.return_value = None
    monkeypatch.setattr(services.subprocess, "Popen", lambda *a, **kw: fake_proc_obj)
    monkeypatch.setattr(services, "_http_ok", lambda _u: True)
    monkeypatch.setattr(services, "_http_json", lambda _u: {"enabled": True, "alive": False})
    monkeypatch.setattr(services, "_terminate_pid_gracefully", lambda pid: cleaned.append(pid))

    with pytest.raises(RuntimeError, match="embedded worker failed health/auth check"):
        services.start_services(repo, timeout_s=1)
    assert cleaned == [55555]
    assert not (run_dir / "backend.pid").exists()
    assert not (run_dir / "backend.meta.json").exists()
