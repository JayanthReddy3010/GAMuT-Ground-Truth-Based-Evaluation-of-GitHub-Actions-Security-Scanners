"""Prerequisite, WSL2 platform, port, and .env checks for GAMuT setup automation."""

from __future__ import annotations

import os
import platform
import secrets
import shutil
import socket
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CheckResult:
    name: str
    ok: bool
    detail: str
    recovery: str = ""


def detect_platform_mode() -> str:
    """Return 'wsl2', 'linux', or 'windows_native' based on runtime environment."""
    sys_name = platform.system().lower()
    if sys_name == "windows":
        return "windows_native"
    if sys_name == "linux":
        rel = platform.release().lower()
        if "microsoft" in rel or "wsl" in rel or os.environ.get("WSL_DISTRO_NAME"):
            return "wsl2"
        return "linux"
    return sys_name


def is_mnt_c_path(repo_root: Path) -> bool:
    """Return True if repo_root sits on a Windows DrvFs mount (/mnt/<drive>)."""
    parts = repo_root.resolve().parts
    return len(parts) >= 3 and parts[1] == "mnt" and len(parts[2]) == 1


def _run_version(cmd: list[str]) -> tuple[bool, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        out = (proc.stdout or proc.stderr or "").strip().splitlines()
        return proc.returncode == 0, out[0] if out else ""
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)


def venv_bin_dir(repo_root: Path) -> Path:
    """Return the platform-appropriate virtual environment executable directory."""
    if os.name == "nt":
        return repo_root / ".venv" / "Scripts"
    return repo_root / ".venv" / "bin"


def venv_python_path(repo_root: Path) -> Path:
    """Return the platform-appropriate virtual environment Python executable."""
    exe = "python.exe" if os.name == "nt" else "python"
    return venv_bin_dir(repo_root) / exe


def resolve_npm_executable() -> str:
    """Resolve npm executable across POSIX and Windows (npm.cmd)."""
    if os.name == "nt":
        return shutil.which("npm.cmd") or shutil.which("npm") or "npm.cmd"
    return shutil.which("npm") or "npm"


def check_port_open(host: str, port: int, timeout: float = 0.5) -> bool:
    """Return True if a TCP service is currently listening on host:port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def run_doctor(repo_root: Path) -> list[CheckResult]:
    """Run all prerequisite and environment checks without modifying state."""
    results: list[CheckResult] = []
    mode = detect_platform_mode()
    arch = platform.machine().lower()
    supported_arch = arch in {"x86_64", "amd64"}
    if not supported_arch:
        results.append(
            CheckResult(
                "platform",
                False,
                f"Unsupported CPU architecture '{arch}' on {mode}; pinned scanner images require x86_64/amd64.",
                "Run on an x86_64/amd64 Windows or Ubuntu host.",
            )
        )
    elif mode == "windows_native":
        results.append(
            CheckResult(
                "platform",
                True,
                f"Verified native Windows environment ({arch})",
            )
        )
    elif is_mnt_c_path(repo_root):
        results.append(
            CheckResult(
                "platform",
                False,
                f"Repository is under Windows mount {repo_root}; Docker bind-mounts and npm ci degrade on /mnt/c.",
                "Clone into the WSL2 Linux filesystem (e.g., ~/gamut) or run .\\gamut.ps1 from native Windows.",
            )
        )
    else:
        results.append(CheckResult("platform", True, f"Verified Linux/WSL2 environment ({mode}, {arch})"))

    venv_py = venv_python_path(repo_root)
    if venv_py.is_file():
        py_ok, py_ver = _run_version([str(venv_py), "--version"])
        py_ok = py_ok and "3.13." in py_ver
    else:
        py_ok, py_ver = _run_version(["uv", "python", "find", "3.13"])
        if py_ok:
            py_ver = f"uv Python 3.13 available ({py_ver})"
    results.append(
        CheckResult(
            "python",
            py_ok,
            py_ver if py_ok else f"Python 3.13 not found (current Python is {platform.python_version()})",
            "" if py_ok else "Install Python 3.13 via `uv python install 3.13`.",
        )
    )

    uv_path = shutil.which("uv")
    ok, uv_ver = _run_version(["uv", "--version"]) if uv_path else (False, "not found")
    results.append(
        CheckResult(
            "uv",
            ok,
            uv_ver,
            "" if ok else "Install uv: https://docs.astral.sh/uv/getting-started/installation/",
        )
    )

    node_path = shutil.which("node")
    ok, node_ver = _run_version(["node", "--version"]) if node_path else (False, "not found")
    node_major_ok = (
        ok
        and node_ver.lstrip("v").split(".")[0].isdigit()
        and int(node_ver.lstrip("v").split(".")[0]) >= 20
    )
    results.append(
        CheckResult(
            "node",
            node_major_ok,
            node_ver,
            "" if node_major_ok else "Install Node.js >= 20 LTS (v22 LTS or v24 LTS recommended).",
        )
    )

    npm_cmd = resolve_npm_executable()
    npm_path = shutil.which(npm_cmd)
    ok, npm_ver = _run_version([npm_cmd, "--version"]) if npm_path else (False, "not found")
    results.append(
        CheckResult(
            "npm",
            ok,
            f"npm {npm_ver}" if ok else "not found",
            "" if ok else "Install npm alongside Node.js >= 20 LTS.",
        )
    )

    docker_ok, docker_ver = _run_version(["docker", "info", "--format", "{{.ServerVersion}} ({{.OSType}})"])
    linux_containers_ok = docker_ok and "(linux)" in docker_ver.lower()
    if mode == "windows_native" and docker_ok and not linux_containers_ok:
        results.append(
            CheckResult(
                "docker",
                False,
                f"Docker daemon {docker_ver} is not in Linux container mode",
                "Switch Docker Desktop to Linux containers.",
            )
        )
    else:
        results.append(
            CheckResult(
                "docker",
                docker_ok,
                f"Docker daemon {docker_ver}" if docker_ok else f"Docker unavailable ({docker_ver})",
                "" if docker_ok else "Start Docker Engine / Docker Desktop (Linux containers).",
            )
        )

    comp_ok, comp_ver = _run_version(["docker", "compose", "version"])
    results.append(
        CheckResult(
            "docker_compose",
            comp_ok,
            comp_ver,
            "" if comp_ok else "Install Docker Compose v2 plugin or update Docker Desktop.",
        )
    )

    env_path = repo_root / ".env"
    setup_cmd = ".\\gamut.ps1 setup" if mode == "windows_native" else "./gamut.sh setup"
    results.append(
        CheckResult(
            "env_file",
            env_path.is_file(),
            ".env present" if env_path.is_file() else ".env not yet created (will be generated from .env.example on setup)",
            "" if env_path.is_file() else f"Run `{setup_cmd}` or copy `.env.example` to `.env`.",
        )
    )
    return results


def ensure_env_file(repo_root: Path) -> tuple[Path, bool]:
    """Create .env from .env.example with generated local passwords if missing.

    Never overwrites an existing .env file and never prints secret values.
    Returns (env_path, created_now).
    """
    env_path = repo_root / ".env"
    example_path = repo_root / ".env.example"
    if env_path.is_file():
        return env_path, False
    if not example_path.is_file():
        raise FileNotFoundError(f"Missing template: {example_path}")

    lines: list[str] = []
    for line in example_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("POSTGRES_PASSWORD=CHANGE_ME"):
            lines.append(f"POSTGRES_PASSWORD={secrets.token_urlsafe(24)}")
        elif line.startswith("GAMUT_APP_PASSWORD=CHANGE_ME"):
            lines.append(f"GAMUT_APP_PASSWORD={secrets.token_urlsafe(24)}")
        else:
            lines.append(line)
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(env_path, 0o600)
    return env_path, True


def read_env_map(env_path: Path) -> dict[str, str]:
    """Parse KEY=VALUE pairs from a .env file without mutating os.environ."""
    data: dict[str, str] = {}
    if not env_path.is_file():
        return data
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        data[k.strip()] = v.strip().strip('"').strip("'")
    return data
