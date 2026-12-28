"""Typed models for Phase 3 scanner execution, status, and finding normalisation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

ALLOWED_EXECUTION_STATUSES: frozenset[str] = frozenset(
    {
        "completed_with_findings",
        "completed_zero_findings",
        "unsupported",
        "skipped",
        "failed",
        "timed_out",
        "incomplete",
    }
)


@dataclass(frozen=True)
class ScannerSpec:
    """Pinned scanner specification loaded from scanners.lock."""

    name: str
    version: str
    tier: str
    image: str
    image_digest: str
    input_shape: str  # "file" | "repo"
    default_invocation: str
    config_hash: str
    adapter_version: str = "1.0.0"
    build_input_hash: str | None = None


@dataclass(frozen=True)
class ExecutionConfig:
    """Resource, timeout, and isolation settings for a single scanner run."""

    timeout_seconds: int = 60
    cpus: str = "1.0"
    memory: str = "1g"
    pids_limit: int = 128
    network: str = "none"
    read_only_root: bool = False  # some scanners write to /tmp inside container


@dataclass(frozen=True)
class NormalisedFinding:
    """Common normalised finding schema (§6.8)."""

    scanner: str
    rule_id: str
    message: str
    severity: str | None
    file: str
    line_start: int | None
    line_end: int | None
    mapped_class: str | None
    raw_ref: str
    raw_json: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AdapterResult:
    """Structured result returned by a scanner adapter before DB persistence."""

    scanner_name: str
    scanner_version: str
    image_digest: str
    adapter_version: str
    config_hash: str
    argv: tuple[str, ...]
    env: dict[str, str]
    mounts: tuple[str, ...]
    timeout_seconds: int
    cpus: str
    memory: str
    network: str
    output_format: str
    input_hash: str
    started_at: datetime
    runtime_ms: int
    exit_code: int | None
    files_analysed: int
    status: str
    stdout: str
    stderr: str
    machine_output: str | None
    error: str | None = None
