"""Deterministic bundle hashing and cross-file dependency resolution (§25)."""

from __future__ import annotations

import hashlib
import pathlib
import re
import unicodedata
from dataclasses import dataclass

LOCAL_REF_RE = re.compile(r"(?m)(?:uses:\s*['\"]?|\s)(\./\.github/(?:actions|workflows)/[^\s'\"]+)")


class BundlePathError(ValueError):
    """Raised when a bundle contains an unsafe, colliding, or non-regular path."""


@dataclass(frozen=True)
class BundleCheckResult:
    """Result of cross-file dependency resolution and bundle hashing."""

    eligible: bool
    reason: str | None
    bundle_hash: str | None
    dependency_hashes: dict[str, str]


def normalize_bundle_path(raw_path: str) -> str:
    """Normalize a relative POSIX path and reject traversal, NUL, or backslashes."""
    if not raw_path or "\x00" in raw_path or "\\" in raw_path:
        raise BundlePathError(f"Unsafe bundle path: {raw_path!r}")
    if raw_path.startswith("/"):
        raise BundlePathError(f"Absolute path not allowed: {raw_path!r}")
    parts = [p for p in raw_path.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise BundlePathError(f"Path traversal not allowed: {raw_path!r}")
    return unicodedata.normalize("NFC", "/".join(parts))


def compute_bundle_hash(files: dict[str, bytes]) -> str:
    """Compute Revision 12.2 length-prefixed binary manifest SHA-256."""
    normalized: dict[str, bytes] = {}
    for raw_path, content in files.items():
        norm = normalize_bundle_path(raw_path)
        if norm in normalized:
            raise BundlePathError(f"NFC normalization collision for {norm!r}")
        normalized[norm] = content

    stream = bytearray()
    for rel_path in sorted(normalized.keys(), key=lambda s: s.encode("utf-8")):
        path_bytes = rel_path.encode("utf-8")
        digest = hashlib.sha256(normalized[rel_path]).digest()
        stream.extend(len(path_bytes).to_bytes(4, "big"))
        stream.extend(path_bytes)
        stream.extend(digest)
    return hashlib.sha256(stream).hexdigest()


def hash_bundle_directory(bundle_root: pathlib.Path) -> str:
    """Hash regular files in a bundle directory, rejecting symlinks."""
    files: dict[str, bytes] = {}
    root_real = bundle_root.resolve()
    for entry in bundle_root.rglob("*"):
        if entry.is_symlink():
            raise BundlePathError(f"Symlink rejected in bundle: {entry}")
        if entry.is_dir():
            continue
        if not entry.is_file():
            raise BundlePathError(f"Non-regular file rejected: {entry}")
        resolved = entry.resolve()
        if not resolved.is_relative_to(root_real):
            raise BundlePathError(f"Path escapes bundle root: {entry}")
        rel = entry.relative_to(bundle_root).as_posix()
        files[rel] = entry.read_bytes()
    return compute_bundle_hash(files)


def inspect_local_dependencies(
    primary_rel_path: str,
    primary_content: str,
    bundle_files: dict[str, bytes] | None = None,
) -> BundleCheckResult:
    """Verify local composite action / workflow references exist in bundle_files."""
    refs = sorted(set(LOCAL_REF_RE.findall(primary_content)))
    if not refs:
        return BundleCheckResult(
            eligible=True, reason=None, bundle_hash=None, dependency_hashes={}
        )
    available = {normalize_bundle_path(k): v for k, v in (bundle_files or {}).items()}
    dep_hashes: dict[str, str] = {}
    missing: list[str] = []
    for ref in refs:
        norm = normalize_bundle_path(ref)
        candidates = [norm, f"{norm}/action.yml", f"{norm}/action.yaml"]
        matched = next((c for c in candidates if c in available), None)
        if matched is None:
            missing.append(ref)
        else:
            dep_hashes[ref] = hashlib.sha256(available[matched]).hexdigest()
    if missing:
        return BundleCheckResult(
            eligible=False,
            reason=f"ineligible_unresolved_dependency: {', '.join(missing)}",
            bundle_hash=None,
            dependency_hashes={},
        )
    full_bundle = dict(available)
    full_bundle[normalize_bundle_path(primary_rel_path)] = primary_content.encode("utf-8")
    return BundleCheckResult(
        eligible=True,
        reason=None,
        bundle_hash=compute_bundle_hash(full_bundle),
        dependency_hashes=dep_hashes,
    )
