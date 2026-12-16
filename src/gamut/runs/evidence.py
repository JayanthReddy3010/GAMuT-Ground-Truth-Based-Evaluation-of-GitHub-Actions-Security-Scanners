"""SHA-256 raw scanner evidence storage with secret redaction (§10, §26.3)."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from gamut.scanners.models import AdapterResult

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RUNS_ROOT = _REPO_ROOT / "data" / "runs"

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
)


@dataclass(frozen=True)
class StoredEvidence:
    """Paths and verified SHA-256 digest of stored raw scanner evidence."""

    raw_output_hash: str
    run_dir: Path
    stdout_path: Path
    stderr_path: Path
    result_path: Path | None
    metadata_path: Path


def redact_secrets(text: str) -> str:
    """Redact realistic secret/token patterns before long-term storage."""
    out = text
    for pat in _SECRET_PATTERNS:
        out = pat.sub("[REDACTED_SECRET]", out)
    return out


def _redact_value(value: Any) -> Any:
    """Recursively redact secrets in strings, lists, tuples, and dicts."""
    if isinstance(value, str):
        return redact_secrets(value)
    if isinstance(value, dict):
        return {k: _redact_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact_value(v) for v in value]
    return value


def _canonical_payload_bytes(
    *,
    redacted_stdout: str,
    redacted_stderr: str,
    redacted_machine: str | None,
) -> bytes:
    if redacted_machine is not None:
        return redacted_machine.encode("utf-8")
    return f"{redacted_stdout}\n---STDERR---\n{redacted_stderr}".encode()


def store_raw_evidence(
    result: AdapterResult,
    runs_root: Path | None = None,
) -> StoredEvidence:
    """Persist redacted stdout, stderr, machine output, and metadata under data/runs/<sha256>/."""
    root = (runs_root or DEFAULT_RUNS_ROOT).resolve()
    root.mkdir(parents=True, exist_ok=True)

    red_stdout = redact_secrets(result.stdout)
    red_stderr = redact_secrets(result.stderr)
    red_machine = (
        redact_secrets(result.machine_output) if result.machine_output is not None else None
    )

    payload_bytes = _canonical_payload_bytes(
        redacted_stdout=red_stdout,
        redacted_stderr=red_stderr,
        redacted_machine=red_machine,
    )
    raw_hash = hashlib.sha256(payload_bytes).hexdigest()

    run_dir = root / raw_hash
    run_dir.mkdir(parents=True, exist_ok=True)

    stdout_path = run_dir / "stdout.txt"
    stderr_path = run_dir / "stderr.txt"
    metadata_path = run_dir / "metadata.json"
    result_path = (run_dir / "result.json") if red_machine is not None else None

    if not stdout_path.exists():
        stdout_path.write_text(red_stdout, encoding="utf-8")
    if not stderr_path.exists():
        stderr_path.write_text(red_stderr, encoding="utf-8")
    if result_path is not None and not result_path.exists() and red_machine is not None:
        result_path.write_text(red_machine, encoding="utf-8")

    if not metadata_path.exists():
        meta: dict[str, Any] = {
            "scanner_name": result.scanner_name,
            "scanner_version": result.scanner_version,
            "image_digest": result.image_digest,
            "adapter_version": result.adapter_version,
            "config_hash": result.config_hash,
            "argv": list(result.argv),
            "env": result.env,
            "mounts": list(result.mounts),
            "timeout_seconds": result.timeout_seconds,
            "cpus": result.cpus,
            "memory": result.memory,
            "network": result.network,
            "output_format": result.output_format,
            "input_hash": result.input_hash,
            "started_at": result.started_at.isoformat(),
            "runtime_ms": result.runtime_ms,
            "exit_code": result.exit_code,
            "files_analysed": result.files_analysed,
            "status": result.status,
            "raw_output_hash": raw_hash,
            "error": result.error,
        }
        redacted_meta = _redact_value(meta)
        metadata_path.write_text(
            json.dumps(redacted_meta, indent=2, sort_keys=True), encoding="utf-8"
        )

    return StoredEvidence(
        raw_output_hash=raw_hash,
        run_dir=run_dir,
        stdout_path=stdout_path,
        stderr_path=stderr_path,
        result_path=result_path,
        metadata_path=metadata_path,
    )


def verify_evidence_hash(run_dir: Path, expected_hash: str) -> bool:
    """Verify stored raw evidence matches expected_hash."""
    result_path = run_dir / "result.json"
    if result_path.is_file():
        actual = hashlib.sha256(result_path.read_bytes()).hexdigest()
        return actual == expected_hash
    stdout_path = run_dir / "stdout.txt"
    stderr_path = run_dir / "stderr.txt"
    if not stdout_path.is_file() or not stderr_path.is_file():
        return False
    combined = (
        f"{stdout_path.read_text(encoding='utf-8')}\n"
        f"---STDERR---\n"
        f"{stderr_path.read_text(encoding='utf-8')}"
    ).encode()
    return hashlib.sha256(combined).hexdigest() == expected_hash
