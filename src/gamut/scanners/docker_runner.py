"""Isolated Docker execution helper for pinned GAMuT scanner images."""

from __future__ import annotations

import json
import subprocess
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from gamut.scanners.models import ExecutionConfig, ScannerSpec


@dataclass(frozen=True)
class DockerRunOutput:
    """Raw subprocess capture from a single Docker container run."""

    argv: tuple[str, ...]
    started_at: datetime
    runtime_ms: int
    exit_code: int | None
    stdout: str
    stderr: str
    timed_out: bool
    infra_error: str | None = None


def verify_image_identity(
    image: str,
    expected_digest: str,
    *,
    expected_build_input_hash: str | None = None,
    expected_version: str | None = None,
) -> tuple[bool, str]:
    """Verify local Docker image matches the pinned digest or deterministic build_input_hash.

    Returns (ok, status_or_error).
    """
    try:
        proc = subprocess.run(
            ["docker", "image", "inspect", "--format", "{{json .}}", image],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"docker_unavailable:{exc}"

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        lower = err.lower()
        if any(
            tok in lower
            for tok in ("cannot connect to the docker daemon", "permission denied", "is the docker daemon running")
        ):
            return False, f"docker_unavailable:{err}"
        return False, f"image_missing:{image} (run ./gamut.sh setup to build pinned scanner images)"

    try:
        info = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return False, f"image_digest_mismatch:{image}@{expected_digest} (invalid inspect JSON)"

    img_id = str(info.get("Id") or "").strip()
    if img_id == expected_digest:
        return True, "exact_lock_digest"

    labels = (info.get("Config") or {}).get("Labels") or {}
    local_build_hash = str(labels.get("org.gamut.build_input_hash") or "").strip()
    local_version = labels.get("org.gamut.scanner_version")
    version_ok = expected_version is None or local_version in (None, expected_version)
    if expected_build_input_hash and local_build_hash == expected_build_input_hash and version_ok:
        return True, "local_build_verified"

    return (
        False,
        f"image_digest_mismatch:{image}@{expected_digest} "
        f"(got {img_id or 'unknown'}; run ./gamut.sh setup --rebuild-scanners)",
    )


def verify_image_digest(
    image: str,
    expected_digest: str,
    *,
    expected_build_input_hash: str | None = None,
    expected_version: str | None = None,
) -> bool:
    """Verify the local Docker image matches the pinned digest or deterministic build_input_hash."""
    ok, _ = verify_image_identity(
        image,
        expected_digest,
        expected_build_input_hash=expected_build_input_hash,
        expected_version=expected_version,
    )
    return ok


def _validate_execution_config(cfg: ExecutionConfig) -> None:
    """Enforce non-privileged, network-isolated, resource-bounded scanner execution settings."""
    if cfg.network.strip().lower() != "none":
        raise ValueError(f"Unsafe scanner container network '{cfg.network}'; must be 'none'")
    if cfg.timeout_seconds <= 0 or cfg.timeout_seconds > 600:
        raise ValueError(f"Invalid scanner timeout_seconds={cfg.timeout_seconds}; must be in 1..600")
    if cfg.pids_limit <= 0 or cfg.pids_limit > 512:
        raise ValueError(f"Invalid scanner pids_limit={cfg.pids_limit}; must be in 1..512")


def build_docker_argv(
    *,
    spec: ScannerSpec,
    cfg: ExecutionConfig,
    mounts: tuple[str, ...],
    scanner_args: tuple[str, ...],
    env: dict[str, str] | None = None,
    container_name: str | None = None,
) -> tuple[str, ...]:
    """Build a hardened, non-privileged `docker run` argument vector."""
    _validate_execution_config(cfg)
    argv: list[str] = [
        "docker",
        "run",
        "--rm",
    ]
    if container_name:
        argv.extend(["--name", container_name])
    argv.extend(
        [
            f"--network={cfg.network}",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            f"--cpus={cfg.cpus}",
            f"--memory={cfg.memory}",
            f"--pids-limit={cfg.pids_limit}",
        ]
    )
    if cfg.read_only_root:
        argv.append("--read-only")
    for k, v in sorted((env or {}).items()):
        argv.extend(["-e", f"{k}={v}"])
    for m in mounts:
        argv.extend(["-v", m])
    argv.append(spec.image)
    argv.extend(scanner_args)
    return tuple(argv)


def _cleanup_docker_container(container_name: str) -> str | None:
    """Stop and remove a timed-out scanner container by its unique name."""
    errors: list[str] = []
    for cmd in (
        ["docker", "stop", "-t", "2", container_name],
        ["docker", "rm", "-f", container_name],
    ):
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=15,
            )
            if proc.returncode != 0:
                msg = (proc.stderr or proc.stdout or "").strip()
                if "No such container" not in msg:
                    errors.append(f"{cmd[1]}:{msg or proc.returncode}")
        except (OSError, subprocess.TimeoutExpired) as exc:
            errors.append(f"{cmd[1]}:{exc}")
    return ";".join(errors) if errors else None


def run_docker_scanner(
    *,
    spec: ScannerSpec,
    cfg: ExecutionConfig,
    mounts: tuple[str, ...],
    scanner_args: tuple[str, ...],
    env: dict[str, str] | None = None,
    verify_digest: bool = True,
) -> DockerRunOutput:
    """Execute a pinned scanner container with strict isolation and hard timeout."""
    started_at = datetime.now(UTC)
    t0 = time.monotonic()

    if verify_digest:
        ok, verify_detail = verify_image_identity(
            spec.image,
            spec.image_digest,
            expected_build_input_hash=spec.build_input_hash,
            expected_version=spec.version,
        )
        if not ok:
            return DockerRunOutput(
                argv=(),
                started_at=started_at,
                runtime_ms=int((time.monotonic() - t0) * 1000),
                exit_code=None,
                stdout="",
                stderr="",
                timed_out=False,
                infra_error=verify_detail,
            )

    container_name = f"gamut-scan-{uuid.uuid4().hex[:12]}"
    argv = build_docker_argv(
        spec=spec,
        cfg=cfg,
        mounts=mounts,
        scanner_args=scanner_args,
        env=env,
        container_name=container_name,
    )
    try:
        proc = subprocess.run(
            list(argv),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=cfg.timeout_seconds,
        )
        runtime_ms = max(0, int((time.monotonic() - t0) * 1000))
        return DockerRunOutput(
            argv=argv,
            started_at=started_at,
            runtime_ms=runtime_ms,
            exit_code=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            timed_out=False,
        )
    except subprocess.TimeoutExpired as exc:
        runtime_ms = max(0, int((time.monotonic() - t0) * 1000))
        cleanup_err = _cleanup_docker_container(container_name)
        out_s = (
            exc.stdout.decode("utf-8", errors="replace")
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        err_s = (
            exc.stderr.decode("utf-8", errors="replace")
            if isinstance(exc.stderr, bytes)
            else (exc.stderr or "")
        )
        infra = f"timeout_after_{cfg.timeout_seconds}s"
        if cleanup_err:
            infra = f"{infra};cleanup_error:{cleanup_err}"
        return DockerRunOutput(
            argv=argv,
            started_at=started_at,
            runtime_ms=runtime_ms,
            exit_code=None,
            stdout=out_s,
            stderr=err_s,
            timed_out=True,
            infra_error=infra,
        )
    except OSError as exc:
        runtime_ms = max(0, int((time.monotonic() - t0) * 1000))
        return DockerRunOutput(
            argv=argv,
            started_at=started_at,
            runtime_ms=runtime_ms,
            exit_code=None,
            stdout="",
            stderr=str(exc),
            timed_out=False,
            infra_error=f"docker_exec_error:{exc}",
        )
