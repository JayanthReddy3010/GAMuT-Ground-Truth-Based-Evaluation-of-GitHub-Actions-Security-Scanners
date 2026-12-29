"""Focused regression tests for startup application-role DB authentication checks."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from setup_lib import services  # noqa: E402


def test_worker_has_auth_error_detects_pg_auth_failure() -> None:
    assert services._worker_has_auth_error(
        {"alive": True, "last_error": 'FATAL: password authentication failed for user "gamut_app"'}
    )
    assert not services._worker_has_auth_error({"alive": True, "last_error": None})
    assert not services._worker_has_auth_error({"alive": True, "last_error": "temporary timeout"})
    assert not services._worker_has_auth_error(None)


def test_verify_app_role_auth_actionable_error_without_secret(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    py = tmp_path / ".venv" / "bin" / "python"
    py.parent.mkdir(parents=True, exist_ok=True)
    py.write_text("", encoding="utf-8")
    (tmp_path / ".env").write_text(
        "GAMUT_APP_USER=gamut_app\nGAMUT_APP_PASSWORD=super_secret_do_not_leak\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(services, "venv_python_path", lambda _root: py)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=1,
            stderr='FATAL: password authentication failed for user "gamut_app"',
            stdout="",
        ),
    )
    with pytest.raises(RuntimeError) as exc_info:
        services.verify_app_role_auth(tmp_path)
    msg = str(exc_info.value)
    assert "gamut_app" in msg
    assert "./gamut.sh setup" in msg
    assert "super_secret_do_not_leak" not in msg


def test_get_backend_runtime_info_marks_worker_auth_error_stale(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run_dir = tmp_path / services.RUN_DIR_NAME
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "backend.pid").write_text("12345", encoding="utf-8")
    monkeypatch.setattr(services, "check_port_open", lambda _h, _p: True)
    monkeypatch.setattr(services, "_pid_alive", lambda _pid: True)
    monkeypatch.setattr(services, "_find_repo_uvicorn_pids", lambda _root: [12345])
    monkeypatch.setattr(services, "_current_git_commit", lambda _root: None)
    monkeypatch.setattr(services, "_current_source_fingerprint", lambda _root: "fp1")

    def fake_http_json(url: str, timeout: float = 2.0):
        if url.endswith("/health"):
            return {"status": "ok", "source_fingerprint": "fp1"}
        if url.endswith("/worker/status"):
            return {
                "enabled": True,
                "alive": True,
                "last_error": 'password authentication failed for user "gamut_app"',
            }
        return None

    monkeypatch.setattr(services, "_http_ok", lambda _u, timeout=2.0: True)
    monkeypatch.setattr(services, "_http_json", fake_http_json)
    info = services.get_backend_runtime_info(tmp_path)
    assert info["stale"] is True
    assert "database authentication error" in str(info["stale_reason"])
