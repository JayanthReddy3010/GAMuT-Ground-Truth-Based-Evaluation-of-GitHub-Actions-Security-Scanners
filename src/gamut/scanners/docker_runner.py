"""Isolated Docker execution helper for pinned GAMuT scanner images."""

from __future__ import annotations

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


def verify_image_digest(image: str, expected_digest: str) -> bool:
    """Verify the local Docker image ID matches the pinned digest in scanners.lock."""
    proc = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", image],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if proc.returncode != 0:
        return False
    return proc.stdout.strip() == expected_digest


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

    if verify_digest and not verify_image_digest(spec.image, spec.image_digest):
        return DockerRunOutput(
            argv=(),
            started_at=started_at,
            runtime_ms=int((time.monotonic() - t0) * 1000),
            exit_code=None,
            stdout="",
            stderr="",
            timed_out=False,
            infra_error=f"image_digest_mismatch_or_missing:{spec.image}@{spec.image_digest}",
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
