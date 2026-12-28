"""Read-only loader for scanners.lock and frozen Phase 1 truth/rule_mappings."""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.db.models.scanner import Capability, RuleMapping, Scanner
from gamut.scanners.models import ScannerSpec

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LOCK_PATH = _REPO_ROOT / "scanners.lock"
DEFAULT_CAPABILITY_PATH = _REPO_ROOT / "truth" / "capability.yaml"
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


def compute_build_input_hash(repo_root: Path, name: str, entry: dict[str, Any]) -> str:
    """Compute a deterministic hash of Dockerfile + pinned lockfile inputs."""
    dockerfile = repo_root / "docker" / name / "Dockerfile"
    df_bytes = dockerfile.read_bytes() if dockerfile.is_file() else b""
    payload = {
        "dockerfile_sha256": hashlib.sha256(df_bytes).hexdigest(),
        "version": entry.get("version"),
        "source_url": entry.get("source_url"),
        "archive_sha256": entry.get("archive_sha256"),
        "binary_sha256": entry.get("binary_sha256"),
        "config_hash": entry.get("config_hash"),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@lru_cache(maxsize=2)
def load_scanners_lock(lock_path: Path | None = None) -> dict[str, ScannerSpec]:
    """Load the 8 active pinned scanners from scanners.lock."""
    path = lock_path or DEFAULT_LOCK_PATH
    repo_root = path.resolve().parent if (path.resolve().parent / "docker").is_dir() else _REPO_ROOT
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
            build_input_hash=compute_build_input_hash(repo_root, name, info),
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
    """Register pinned scanners and sync frozen capability/rule_mapping rows into PostgreSQL."""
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

    if DEFAULT_CAPABILITY_PATH.is_file():
        cap_data = yaml.safe_load(DEFAULT_CAPABILITY_PATH.read_text(encoding="utf-8")) or {}
        for s_name, s_info in (cap_data.get("scanners") or {}).items():
            sc_row = out.get(s_name)
            if sc_row is None:
                continue
            for cls_name, cls_info in (s_info.get("classes") or {}).items():
                if session.get(Capability, (sc_row.id, cls_name)) is None:
                    session.add(
                        Capability(
                            scanner_id=sc_row.id,
                            weakness_class=cls_name,
                            level=str(cls_info["level"]),
                            rule_ids=list(cls_info.get("rule_ids") or []),
                            evidence_ref=str(cls_info.get("evidence_ref") or ""),
                        )
                    )
            for rule_id, mapped_cls in load_rule_mappings(s_name).items():
                if mapped_cls is None:
                    continue
                if session.get(RuleMapping, (sc_row.id, rule_id, mapped_cls)) is None:
                    session.add(
                        RuleMapping(
                            scanner_id=sc_row.id,
                            rule_id=rule_id,
                            weakness_class=mapped_cls,
                            reviewed_by="human_phase1_freeze",
                        )
                    )
        session.flush()
    return out
