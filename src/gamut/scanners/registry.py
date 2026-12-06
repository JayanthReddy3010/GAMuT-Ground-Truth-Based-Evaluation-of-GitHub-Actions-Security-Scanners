"""Read-only loader for scanners.lock and frozen Phase 1 truth/rule_mappings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.db.models.scanner import Scanner
from gamut.scanners.models import ScannerSpec

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LOCK_PATH = _REPO_ROOT / "scanners.lock"
DEFAULT_MAPPINGS_DIR = _REPO_ROOT / "truth" / "rule_mappings"
DEFAULT_SEMGREP_RULES_DIR = _REPO_ROOT / "data" / "semgrep_rules" / "github-actions"

ADAPTER_VERSION = "1.0.0"

DEFAULT_TIMEOUTS: dict[str, int] = {
    "zizmor": 60,
    "poutine": 60,
    "actionlint": 60,
    "semgrep": 180,
    "scharf": 60,
    "gitleaks": 60,
    "scorecard": 120,
    "octoscan": 60,
}


@lru_cache(maxsize=2)
def load_scanners_lock(lock_path: Path | None = None) -> dict[str, ScannerSpec]:
    """Load the 8 active pinned scanners from scanners.lock."""
    path = lock_path or DEFAULT_LOCK_PATH
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    raw_scanners: dict[str, Any] = data.get("scanners") or {}
    specs: dict[str, ScannerSpec] = {}
    for name, info in raw_scanners.items():
        specs[name] = ScannerSpec(
            name=name,
            version=str(info["version"]),
            tier=str(info["tier"]),
            image=str(info["image"]),
            image_digest=str(info["image_digest"]),
            input_shape=str(info["input_shape"]),
            default_invocation=str(info["default_invocation"]),
            config_hash=str(info["config_hash"]),
            adapter_version=ADAPTER_VERSION,
        )
    return specs


@lru_cache(maxsize=8)
def load_rule_mappings(
    scanner_name: str, mappings_dir: Path | None = None
) -> dict[str, str | None]:
    """Load frozen human-approved rule_id -> weakness_class mapping for a scanner."""
    path = (mappings_dir or DEFAULT_MAPPINGS_DIR) / f"{scanner_name}.yaml"
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    result: dict[str, str | None] = {}
    for entry in data.get("mappings") or []:
        rule_id = str(entry["rule_id"])
        cls = entry.get("class")
        # Preserve unconfirmed catalogue-only candidates as unmapped unless probe_confirmed
        if entry.get("status") == "unconfirmed_catalogue_candidate" and not entry.get(
            "probe_confirmed"
        ):
            continue
        result[rule_id] = str(cls) if cls is not None else None
    return result


def sync_scanners_to_db(session: Session, lock_path: Path | None = None) -> dict[str, Scanner]:
    """Ensure all 8 pinned scanners from scanners.lock exist in the scanner table."""
    specs = load_scanners_lock(lock_path)
    out: dict[str, Scanner] = {}
    for name, spec in specs.items():
        existing = session.scalars(
            select(Scanner).where(
                Scanner.name == spec.name,
                Scanner.version == spec.version,
                Scanner.image_digest == spec.image_digest,
                Scanner.config_hash == spec.config_hash,
            )
        ).first()
        if existing is None:
            existing = Scanner(
                name=spec.name,
                version=spec.version,
                image_digest=spec.image_digest,
                config_hash=spec.config_hash,
                adapter_version=spec.adapter_version,
            )
            session.add(existing)
            session.flush()
        out[name] = existing
    return out
