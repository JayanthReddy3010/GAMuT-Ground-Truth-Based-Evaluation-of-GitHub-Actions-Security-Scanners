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
