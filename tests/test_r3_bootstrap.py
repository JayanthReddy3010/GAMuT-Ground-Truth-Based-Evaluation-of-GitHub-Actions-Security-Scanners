"""R3 Automatic Installation and Startup cross-platform regression tests."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import gamut_dev  # noqa: E402
from setup_lib import checks, services  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_gamut_ps1_has_no_wsl_delegation() -> None:
    text = (REPO_ROOT / "gamut.ps1").read_text(encoding="utf-8")
    assert "wsl.exe" not in text
    assert "wslpath" not in text
    assert "scripts\\gamut_dev.py" in text


def test_gamut_sh_syntax_is_valid() -> None:
    proc = subprocess.run(["bash", "-n", str(REPO_ROOT / "gamut.sh")], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


def test_windows_native_doctor_supported_and_arm64_unsupported(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("POSTGRES_PASSWORD=test\n", encoding="utf-8")

    with (
        patch.object(checks, "detect_platform_mode", return_value="windows_native"),
        patch.object(checks.platform, "machine", return_value="AMD64"),
        patch.object(checks, "venv_python_path", return_value=tmp_path / ".venv" / "Scripts" / "python.exe"),
        patch.object(checks, "_run_version", side_effect=[
            (True, "3.13.18"),
            (True, "uv 0.13.13"),
            (True, "v22.22.1"),
            (True, "10.9.0"),
            (True, "29.8.2 (linux)"),
            (True, "Docker Compose version v5.5.1"),
        ]),
        patch.object(checks.shutil, "which", return_value="C:\\tool.exe"),
    ):
        res = {r.name: r for r in checks.run_doctor(tmp_path)}
        assert res["platform"].ok is True
        assert res["docker"].ok is True
        assert res["node"].ok is True

    # ARM64 must be rejected clearly
    with (
        patch.object(checks, "detect_platform_mode", return_value="windows_native"),
        patch.object(checks.platform, "machine", return_value="ARM64"),
        patch.object(checks, "_run_version", return_value=(False, "missing")),
        patch.object(checks.shutil, "which", return_value=None),
    ):
        res_arm = {r.name: r for r in checks.run_doctor(tmp_path)}
        assert res_arm["platform"].ok is False
        assert "ARM64" in res_arm["platform"].detail or "arm64" in res_arm["platform"].detail

    # Windows Docker Desktop in Windows-container mode must fail cleanly
    with (
        patch.object(checks, "detect_platform_mode", return_value="windows_native"),
        patch.object(checks.platform, "machine", return_value="AMD64"),
        patch.object(checks, "_run_version", side_effect=[
            (True, "3.13.18"),
            (True, "uv 0.13.13"),
            (True, "v22.22.1"),
            (True, "10.9.0"),
            (True, "29.8.2 (windows)"),
            (True, "Docker Compose version v5.5.1"),
        ]),
        patch.object(checks.shutil, "which", return_value="C:\\tool.exe"),
    ):
        res_win_ctr = {r.name: r for r in checks.run_doctor(tmp_path)}
        assert res_win_ctr["docker"].ok is False
        assert "Linux container" in res_win_ctr["docker"].detail


def test_cross_platform_venv_and_npm_paths(tmp_path: Path) -> None:
    with patch.object(checks.os, "name", "nt"):
        assert checks.venv_python_path(tmp_path) == tmp_path / ".venv" / "Scripts" / "python.exe"
        with patch.object(checks.shutil, "which", side_effect=lambda x: f"C:\\node\\{x}" if x == "npm.cmd" else None):
            assert checks.resolve_npm_executable() == "C:\\node\\npm.cmd"

    with patch.object(checks.os, "name", "posix"):
        assert checks.venv_python_path(tmp_path) == tmp_path / ".venv" / "bin" / "python"


def test_windows_process_management_uses_taskkill_not_posix_signals(tmp_path: Path) -> None:
    with (
        patch.object(services.os, "name", "nt"),
        patch.object(services, "_pid_alive", return_value=True),
        patch.object(services, "_verify_windows_pid_ownership", return_value=True),
        patch.object(services.subprocess, "run") as mock_run,
    ):
        acted = services._terminate_pid_gracefully(12345, repo_root=tmp_path)
        assert acted is True
        mock_run.assert_called_once()
        cmd = mock_run.call_args[0][0]
        assert cmd == ["taskkill", "/PID", "12345", "/T", "/F"]

    # Ambiguous or foreign PID must NOT be terminated
    with (
        patch.object(services.os, "name", "nt"),
        patch.object(services, "_pid_alive", return_value=True),
        patch.object(services, "_verify_windows_pid_ownership", return_value=False),
        patch.object(services.subprocess, "run") as mock_run_refused,
    ):
        acted_refused = services._terminate_pid_gracefully(99999, repo_root=tmp_path)
        assert acted_refused is False
        mock_run_refused.assert_not_called()


def test_cmd_setup_13_phases_and_ai_config_no_secret_leak(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".env").write_text(
        "POSTGRES_PASSWORD=secret_pg\nGAMUT_AI_PROVIDER=gemini\nGAMUT_AI_API_KEY=AIzaSuperSecretDoNotPrint\n",
        encoding="utf-8",
    )
    with (
        patch.object(gamut_dev, "cmd_doctor", return_value=0),
        patch.object(gamut_dev, "ensure_env_file", return_value=(tmp_path / ".env", False)),
        patch.object(gamut_dev, "ensure_python_env"),
        patch.object(gamut_dev, "ensure_frontend_deps"),
        patch.object(gamut_dev, "wait_for_postgres"),
        patch.object(gamut_dev, "ensure_test_database"),
        patch.object(gamut_dev, "initialize_database"),
        patch.object(gamut_dev, "get_backend_runtime_info", return_value={"http_ok": False, "stale": False}),
    ):
        rc = gamut_dev.cmd_setup(tmp_path, skip_scanners=True)
        assert rc == 0
    out = capsys.readouterr().out
    assert "[Phase 1/13]" in out
    assert "[Phase 13/13]" in out
    assert "SKIPPED (--skip-scanners)" in out
    assert "AIzaSuperSecretDoNotPrint" not in out
    assert "secret_pg" not in out


@pytest.mark.parametrize(
    ("node_ver", "expected_ok"),
    [
        ("v20.19.0", True),
        ("v22.22.1", True),
        ("v24.18.0", True),
        ("v18.20.4", False),
    ],
)
def test_node_version_compatibility_policy(
    tmp_path: Path, node_ver: str, expected_ok: bool
) -> None:
    (tmp_path / ".env").write_text("POSTGRES_PASSWORD=test\n", encoding="utf-8")
    with (
        patch.object(checks, "detect_platform_mode", return_value="linux"),
        patch.object(checks.platform, "machine", return_value="x86_64"),
        patch.object(checks, "venv_python_path", return_value=tmp_path / ".venv" / "bin" / "python"),
        patch.object(
            checks,
            "_run_version",
            side_effect=[
                (True, "3.13.18"),
                (True, "uv 0.13.13"),
                (True, node_ver),
                (True, "10.9.0"),
                (True, "29.8.2 (linux)"),
                (True, "Docker Compose version v5.5.1"),
            ],
        ),
        patch.object(checks.shutil, "which", return_value="/usr/bin/tool"),
    ):
        res = {r.name: r for r in checks.run_doctor(tmp_path)}
        assert res["node"].ok is expected_ok


def test_gamut_sh_docker_package_selection_never_mixes_repos() -> None:
    text = (REPO_ROOT / "gamut.sh").read_text(encoding="utf-8")
    assert "docker.io docker-compose-v2" in text
    assert "docker-ce docker-ce-cli containerd.io docker-compose-plugin" in text
    assert "elif ! docker compose version >/dev/null 2>&1; then" in text
    assert "dpkg -s docker-ce" in text


def test_windows_pid_ownership_and_negative_safety_cases(tmp_path: Path) -> None:
    repo = tmp_path / "gamut"
    repo.mkdir()
    other_repo = tmp_path / "other_gamut"
    other_repo.mkdir()
    repo_str = str(repo.resolve())
    other_str = str(other_repo.resolve())

    # 1. GAMuT-owned backend accepted
    be_cmd = f'"{repo_str}\\.venv\\Scripts\\python.exe" -m uvicorn gamut.api.app:app --port 8000'
    with patch.object(
        services.subprocess,
        "run",
        return_value=subprocess.CompletedProcess(["powershell"], 0, stdout=be_cmd, stderr=""),
    ):
        assert services._verify_windows_pid_ownership(1111, repo) is True

    # 2. GAMuT-owned frontend accepted (descendant vite.js under repo/frontend)
    fe_tree = "\n".join(
        [
            'C:\\WINDOWS\\system32\\cmd.exe /c ""C:\\Program Files\\nodejs\\npm.cmd" run dev"',
            f'"node" "{repo_str}\\frontend\\node_modules\\vite\\bin\\vite.js" --port 5173',
        ]
    )
    with patch.object(
        services.subprocess,
        "run",
        return_value=subprocess.CompletedProcess(["powershell"], 0, stdout=fe_tree, stderr=""),
    ):
        assert services._verify_windows_pid_ownership(2222, repo) is True

    # 3. Repository path mismatch rejected
    other_cmd = f'"{other_str}\\.venv\\Scripts\\python.exe" -m uvicorn gamut.api.app:app'
    with patch.object(
        services.subprocess,
        "run",
        return_value=subprocess.CompletedProcess(["powershell"], 0, stdout=other_cmd, stderr=""),
    ):
        assert services._verify_windows_pid_ownership(3333, repo) is False

    # 4. Ambiguous / empty / non-GAMuT process rejected
    for out_text, rc in [("", 0), ("python.exe -m http.server 8000", 0), ("", 1)]:
        with patch.object(
            services.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(
                ["powershell"], rc, stdout=out_text, stderr=""
            ),
        ):
            assert services._verify_windows_pid_ownership(4444, repo) is False

    # 5. Foreign process referenced by PID file is NOT killed; PID file is cleaned up
    run_dir = repo / services.RUN_DIR_NAME
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "backend.pid").write_text("55555", encoding="utf-8")
    with (
        patch.object(services.os, "name", "nt"),
        patch.object(services, "_pid_alive", return_value=True),
        patch.object(services, "_verify_windows_pid_ownership", return_value=False),
        patch.object(services, "_find_repo_uvicorn_pids", return_value=[]),
        patch.object(services.subprocess, "run") as mock_stop_run,
    ):
        services._stop_services_locked(repo, run_dir, with_db=False)
        mock_stop_run.assert_not_called()
        assert not (run_dir / "backend.pid").exists()

    # 6. Stale PID file (dead PID) never invokes taskkill and unlinks cleanly
    (run_dir / "frontend.pid").write_text("66666", encoding="utf-8")
    with (
        patch.object(services.os, "name", "nt"),
        patch.object(services, "_pid_alive", return_value=False),
        patch.object(services, "_find_repo_uvicorn_pids", return_value=[]),
        patch.object(services.subprocess, "run") as mock_stale_run,
    ):
        services._stop_services_locked(repo, run_dir, with_db=False)
        mock_stale_run.assert_not_called()
        assert not (run_dir / "frontend.pid").exists()

    # 7. Foreign process occupying GAMuT port raises RuntimeError without killing
    with (
        patch.object(
            services,
            "get_backend_runtime_info",
            return_value={"foreign_occupant": True, "http_ok": True, "stale": False},
        ),
        patch.object(services, "_stop_services_locked") as mock_stop,
    ):
        with pytest.raises(RuntimeError, match="Port 8000 is already in use"):
            services._start_services_locked(repo, run_dir)
        mock_stop.assert_not_called()
