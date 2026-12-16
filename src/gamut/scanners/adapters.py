"""Independent adapters for all 8 frozen GAMuT scanners (§5, §24)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import yaml

from gamut.scanners.docker_runner import run_docker_scanner
from gamut.scanners.models import AdapterResult, ExecutionConfig, ScannerSpec
from gamut.scanners.registry import (
    DEFAULT_LOCK_PATH,
    DEFAULT_SEMGREP_RULES_DIR,
    DEFAULT_TIMEOUTS,
    load_scanners_lock,
)
from gamut.scanners.status import classify_scanner_status
from gamut.scanners.workspace import PreparedWorkspace


def verify_semgrep_rules_manifest(
    rules_dir: Path | None = None, lock_path: Path | None = None
) -> bool:
    """Verify vendored Semgrep rules match the frozen SHA-256 manifest in scanners.lock."""
    rdir = rules_dir or DEFAULT_SEMGREP_RULES_DIR
    lpath = lock_path or DEFAULT_LOCK_PATH
    if not rdir.is_dir() or not lpath.is_file():
        return False
    lock = yaml.safe_load(lpath.read_text(encoding="utf-8")) or {}
    expected = (lock.get("semgrep_vendored_rules") or {}).get("manifest_sha256")
    if not expected:
        return False
    entries: list[tuple[str, str]] = []
    for f in sorted(rdir.rglob("*")):
        if f.is_file():
            rel = f.relative_to(rdir).as_posix()
            entries.append((rel, hashlib.sha256(f.read_bytes()).hexdigest()))
    manifest = hashlib.sha256(
        "".join(f"{r}\t{d}\n" for r, d in entries).encode("utf-8")
    ).hexdigest()
    return manifest == expected


def _scanner_invocation(
    spec: ScannerSpec,
    workspace: PreparedWorkspace,
    semgrep_rules_dir: Path,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return (mounts, scanner_args) for the given pinned scanner."""
    work_mount = f"{workspace.root}:/work:ro"
    target_in_container = f"/work/{workspace.primary_rel_path}"

    if spec.name == "zizmor":
        return (work_mount,), (
            "--offline",
            "--persona=regular",
            "--format",
            "json",
            target_in_container,
        )
    if spec.name == "poutine":
        return (work_mount,), (
            "analyze_local",
            "--format",
            "json",
            "--disable-version-check",
            "/work",
        )
    if spec.name == "actionlint":
        return (work_mount,), ("-format", "{{json .}}", target_in_container)
    if spec.name == "semgrep":
        rules_mount = f"{semgrep_rules_dir}:/rules:ro"
        return (work_mount, rules_mount), (
            "--config",
            "/rules",
            "--json",
            "--metrics=off",
            "--disable-version-check",
            target_in_container,
        )
    if spec.name == "scharf":
        return (work_mount,), ("audit", "--out", "json", "/work")
    if spec.name == "gitleaks":
        return (work_mount,), (
            "dir",
            "--report-format",
            "json",
            "--report-path",
            "-",
            "--redact",
            "--no-banner",
            target_in_container,
        )
    if spec.name == "scorecard":
        return (work_mount,), (
            "--local",
            "/work",
            "--format",
            "json",
            "--show-details",
            "--checks=Dangerous-Workflow,Pinned-Dependencies,Token-Permissions",
        )
    if spec.name == "octoscan":
        return (work_mount,), ("scan", "--format", "json", target_in_container)
    raise KeyError(f"Unsupported scanner: {spec.name}")


def run_scanner_adapter(
    *,
    scanner_name: str,
    workspace: PreparedWorkspace,
    config: ExecutionConfig | None = None,
    lock_path: Path | None = None,
    semgrep_rules_dir: Path | None = None,
    verify_digest: bool = True,
) -> AdapterResult:
    """Execute one pinned scanner against a PreparedWorkspace and return AdapterResult."""
    specs = load_scanners_lock(lock_path)
    if scanner_name not in specs:
        raise KeyError(f"Unknown scanner: {scanner_name}")
    spec = specs[scanner_name]

    cfg = config or ExecutionConfig(timeout_seconds=DEFAULT_TIMEOUTS.get(scanner_name, 60))
    rules_dir = (semgrep_rules_dir or DEFAULT_SEMGREP_RULES_DIR).resolve()

    if spec.input_shape == "repo" and not workspace.is_repo:
        raise ValueError(f"Scanner {scanner_name} requires repository-shaped workspace")

    if scanner_name == "semgrep" and not verify_semgrep_rules_manifest(rules_dir, lock_path):
        from datetime import UTC, datetime

        return AdapterResult(
            scanner_name=spec.name,
            scanner_version=spec.version,
            image_digest=spec.image_digest,
            adapter_version=spec.adapter_version,
            config_hash=spec.config_hash,
            argv=(),
            env={},
            mounts=(),
            timeout_seconds=cfg.timeout_seconds,
            cpus=cfg.cpus,
            memory=cfg.memory,
            network=cfg.network,
            output_format="json",
            input_hash=workspace.input_hash,
            started_at=datetime.now(UTC),
            runtime_ms=0,
            exit_code=None,
            files_analysed=0,
            status="failed",
            stdout="",
            stderr="",
            machine_output=None,
            error="semgrep_rules_manifest_mismatch",
        )

    mounts, scanner_args = _scanner_invocation(spec, workspace, rules_dir)
    env: dict[str, str] = {}
    if scanner_name == "semgrep":
        env["SEMGREP_SEND_METRICS"] = "off"

    run_out = run_docker_scanner(
        spec=spec,
        cfg=cfg,
        mounts=mounts,
        scanner_args=scanner_args,
        env=env,
        verify_digest=verify_digest,
    )

    status, machine_output, error = classify_scanner_status(
        scanner_name=spec.name,
        exit_code=run_out.exit_code,
        stdout=run_out.stdout,
        stderr=run_out.stderr,
        timed_out=run_out.timed_out,
        infra_error=run_out.infra_error,
    )

    files_analysed = workspace.files_count if status in (
        "completed_with_findings",
        "completed_zero_findings",
    ) else 0

    return AdapterResult(
        scanner_name=spec.name,
        scanner_version=spec.version,
        image_digest=spec.image_digest,
        adapter_version=spec.adapter_version,
        config_hash=spec.config_hash,
        argv=run_out.argv,
        env=env,
        mounts=mounts,
        timeout_seconds=cfg.timeout_seconds,
        cpus=cfg.cpus,
        memory=cfg.memory,
        network=cfg.network,
        output_format="json",
        input_hash=workspace.input_hash,
        started_at=run_out.started_at,
        runtime_ms=run_out.runtime_ms,
        exit_code=run_out.exit_code,
        files_analysed=files_analysed,
        status=status,
        stdout=run_out.stdout,
        stderr=run_out.stderr,
        machine_output=machine_output,
        error=error,
    )
