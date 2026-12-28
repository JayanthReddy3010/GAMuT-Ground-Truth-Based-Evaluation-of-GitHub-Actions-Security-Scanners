"""R2 Production Architecture Hardening regression tests."""

from __future__ import annotations

import json
import os
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from gamut.api.app import create_app
from gamut.api.deps import get_db
from gamut.config import compute_runtime_fingerprint, get_cors_origins
from gamut.worker.manager import WorkerManager


def test_runtime_fingerprint_changes_on_source_edit(tmp_path: Path) -> None:
    src_dir = tmp_path / "src" / "gamut"
    src_dir.mkdir(parents=True)
    mod = src_dir / "mod.py"
    mod.write_text("X = 1\n", encoding="utf-8")
    (tmp_path / "scanners.lock").write_text("scanners: {}\n", encoding="utf-8")

    fp1 = compute_runtime_fingerprint(tmp_path)
    assert len(fp1) == 16
    assert fp1 == compute_runtime_fingerprint(tmp_path)

    mod.write_text("X = 2\n", encoding="utf-8")
    fp2 = compute_runtime_fingerprint(tmp_path)
    assert fp2 != fp1


def test_get_cors_origins_defaults_and_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GAMUT_CORS_ORIGINS", raising=False)
    assert get_cors_origins() == ["http://127.0.0.1:5173", "http://localhost:5173"]

    monkeypatch.setenv("GAMUT_CORS_ORIGINS", "https://gamut.example.org, http://localhost:4173")
    assert get_cors_origins() == ["https://gamut.example.org", "http://localhost:4173"]


def test_health_endpoint_ok_and_degraded_503() -> None:
    app = create_app()
    fake_db = MagicMock()
    app.dependency_overrides[get_db] = lambda: fake_db

    with patch.object(app.state if hasattr(app, "state") else app, "worker_manager", None, create=True):
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["database"] == "ok"
        assert body["service"] == "gamut-api"
        assert isinstance(body["source_fingerprint"], str) and len(body["source_fingerprint"]) == 16

    fake_db.execute.side_effect = OperationalError("SELECT 1", {}, Exception("secret_pw_leak"))
    resp_err = client.get("/api/v1/health")
    assert resp_err.status_code == 503
    err_body = resp_err.json()
    assert err_body["status"] == "degraded"
    assert err_body["database"] == "unavailable"
    assert "secret_pw_leak" not in json.dumps(err_body)

    # DB restoration returns health to HTTP 200
    fake_db.execute.side_effect = None
    resp_restored = client.get("/api/v1/health")
    assert resp_restored.status_code == 200
    assert resp_restored.json()["status"] == "ok"
    assert resp_restored.json()["database"] == "ok"


def test_unhandled_exception_returns_sanitized_json() -> None:
    app = create_app()

    @app.get("/_test_boom")
    def _boom() -> None:
        raise RuntimeError("sensitive_db_url_token")

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/_test_boom")
    assert resp.status_code == 500
    body = resp.json()
    assert body == {
        "error": {
            "code": "internal_server_error",
            "message": "Internal server error",
            "details": {},
        }
    }
    assert "sensitive_db_url_token" not in resp.text


def test_stale_fingerprint_and_foreign_occupant_detection(tmp_path: Path) -> None:
    import sys

    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from setup_lib import services

    run_dir = tmp_path / ".gamut_run"
    run_dir.mkdir()
    (run_dir / "backend.pid").write_text(str(os.getpid()), encoding="utf-8")
    (run_dir / "backend.meta.json").write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "repo_root": str(tmp_path.resolve()),
                "git_commit": "abc12345",
                "source_fingerprint": "old_fp_00000000",
            }
        ),
        encoding="utf-8",
    )

    with (
        patch.object(services, "_http_ok", return_value=True),
        patch.object(services, "_current_git_commit", return_value="abc12345"),
        patch.object(services, "_current_source_fingerprint", return_value="new_fp_11111111"),
        patch.object(
            services,
            "_http_json",
            side_effect=[
                {
                    "status": "ok",
                    "database": "ok",
                    "service": "gamut-api",
                    "repo_root": str(tmp_path.resolve()),
                    "source_fingerprint": "old_fp_00000000",
                },
                {"enabled": True, "alive": True},
            ],
        ),
    ):
        info = services.get_backend_runtime_info(tmp_path)
        assert info["stale"] is True
        assert "source_fingerprint" in str(info["stale_reason"])
        assert info["foreign_occupant"] is False

    # Foreign occupant on :8000 must not be killed
    with (
        patch.object(services, "_http_ok", return_value=True),
        patch.object(
            services,
            "_http_json",
            return_value={"service": "other-app", "repo_root": "/tmp/other"},
        ),
        patch.object(services, "_stop_services_locked") as mock_stop,
    ):
        with pytest.raises(RuntimeError, match="Port 8000 is already in use"):
            services._start_services_locked(tmp_path, run_dir)
        mock_stop.assert_not_called()


def test_worker_manager_startup_recovers_stale_jobs_and_handles_db_error() -> None:
    fake_engine = MagicMock()
    wm = WorkerManager(engine=fake_engine, poll_interval_seconds=0.05, enabled=True)

    with (
        patch("gamut.worker.manager.recover_stale_jobs", side_effect=RuntimeError("db_down")) as mock_rec,
        patch("gamut.worker.manager.process_one_job", return_value=False),
    ):
        wm._stop_event.clear()
        # Run one iteration then stop
        def _stop_soon(*_a, **_kw):
            wm._stop_event.set()
            return False

        with patch("gamut.worker.manager.process_one_job", side_effect=_stop_soon):
            wm._run_loop()
        assert mock_rec.called
        assert wm.status()["consecutive_errors"] == 0  # cleared after loop succeeds

    # Verify startup recovery failure is surfaced before any successful loop iteration
    wm2 = WorkerManager(engine=fake_engine, poll_interval_seconds=0.05, enabled=True)
    with (
        patch("gamut.worker.manager.recover_stale_jobs", side_effect=RuntimeError("db_down")),
        patch("gamut.worker.manager.process_one_job", side_effect=RuntimeError("db_still_down")),
    ):
        wm2._stop_event.clear()
        def _stop_after_wait(_t=None, timeout=None):
            wm2._stop_event.set()
            return True

        with patch.object(wm2._wake_event, "wait", side_effect=_stop_after_wait):
            wm2._run_loop()
        st = wm2.status()
        assert st["consecutive_errors"] >= 1
        assert st["last_error"] is not None
