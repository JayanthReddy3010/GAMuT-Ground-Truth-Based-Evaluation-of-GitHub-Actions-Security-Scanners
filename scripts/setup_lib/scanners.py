"""Pinned Docker scanner provisioning and Semgrep rule verification."""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from setup_lib.checks import venv_python_path


@dataclass(frozen=True)
class ScannerImageStatus:
    name: str
    version: str
    image_tag: str
    lock_digest: str
    local_image_id: str | None
    build_input_hash: str
    local_build_hash: str | None
    status: str  # exact_lock_digest | local_build_verified | stale | missing


def load_lock_dict(lock_path: Path) -> dict[str, Any]:
    """Load scanners.lock using PyYAML safe_load."""
    return yaml.safe_load(lock_path.read_text(encoding="utf-8")) or {}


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


def inspect_local_image(image_tag: str) -> tuple[str | None, str | None]:
    """Return (image_id, org.gamut.build_input_hash) for a local Docker image."""
    proc = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{json .}}", image_tag],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if proc.returncode != 0:
        return None, None
    try:
        info = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None, None
    img_id = str(info.get("Id") or "").strip() or None
    labels = (info.get("Config") or {}).get("Labels") or {}
    lbl = str(labels.get("org.gamut.build_input_hash") or "").strip() or None
    return img_id, lbl


def evaluate_scanner_status(repo_root: Path, lock_path: Path | None = None) -> list[ScannerImageStatus]:
    """Inspect all 8 active scanners in scanners.lock against local Docker images."""
    lock = load_lock_dict(lock_path or (repo_root / "scanners.lock"))
    scanners: dict[str, Any] = lock.get("scanners") or {}
    statuses: list[ScannerImageStatus] = []
    for name, entry in scanners.items():
        tag = str(entry["image"])
        lock_digest = str(entry["image_digest"])
        expected_hash = compute_build_input_hash(repo_root, name, entry)
        local_id, local_hash = inspect_local_image(tag)
        if local_id is None:
            status = "missing"
        elif local_id == lock_digest:
            status = "exact_lock_digest"
        elif local_hash == expected_hash:
            status = "local_build_verified"
        else:
            status = "stale"
        statuses.append(
            ScannerImageStatus(
                name=name,
                version=str(entry["version"]),
                image_tag=tag,
                lock_digest=lock_digest,
                local_image_id=local_id,
                build_input_hash=expected_hash,
                local_build_hash=local_hash,
                status=status,
            )
        )
    return statuses


def provision_scanners(repo_root: Path, *, rebuild: bool = False) -> list[ScannerImageStatus]:
    """Build any missing or stale scanner images from pinned Dockerfiles and verify all 8."""
    statuses = evaluate_scanner_status(repo_root)
    for st in statuses:
        if not rebuild and st.status in {"exact_lock_digest", "local_build_verified"}:
            print(f"[scanners] {st.name} ({st.version}): OK ({st.status}: {st.local_image_id})")
            continue
        ctx = repo_root / "docker" / st.name
        if not (ctx / "Dockerfile").is_file():
            raise FileNotFoundError(f"Missing Dockerfile for {st.name}: {ctx / 'Dockerfile'}")
        print(f"[scanners] Building {st.image_tag} from {ctx} ...")
        proc = subprocess.run(
            [
                "docker",
                "build",
                "--label",
                f"org.gamut.build_input_hash={st.build_input_hash}",
                "--label",
                f"org.gamut.scanner_version={st.version}",
                "-t",
                st.image_tag,
                str(ctx),
            ],
            cwd=str(repo_root),
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"Docker build failed for scanner '{st.name}' ({st.image_tag}). "
                f"Check network access and retry: docker build -t {st.image_tag} docker/{st.name}"
            )
    final_statuses = evaluate_scanner_status(repo_root)
    bad = [s for s in final_statuses if s.status in {"missing", "stale"}]
    if bad:
        names = ", ".join(f"{s.name}={s.status}" for s in bad)
        raise RuntimeError(f"Scanner verification failed after build: {names}")
    return final_statuses


def ensure_semgrep_rules(repo_root: Path) -> None:
    """Fetch and SHA-256 verify the pinned 27 Semgrep rules via scripts/fetch_semgrep_rules.py."""
    py = venv_python_path(repo_root)
    script = repo_root / "scripts" / "fetch_semgrep_rules.py"
    proc = subprocess.run([str(py), str(script)], cwd=str(repo_root))
    if proc.returncode != 0:
        raise RuntimeError(
            f"Semgrep rule fetch/verification failed. Retry: {py} scripts/fetch_semgrep_rules.py"
        )
