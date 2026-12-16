"""Licensing audit, normalised-YAML deduplication, and pointer-fetch provenance (§9, §19)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from io import StringIO
from typing import Any

from ruamel.yaml import YAML

ALLOWED_SPDX_LICENSES: frozenset[str] = frozenset(
    {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause"}
)

SPARKREW_REPO_URL = "https://github.com/sparkrew/github-actions-security"
SPARKREW_COMMIT_SHA = "327c162df95c967d01dd34d815c6e01283f5b032"


@dataclass(frozen=True)
class LicenseDecision:
    """Explicit permissive-licence eligibility decision for an upstream repository."""

    repo: str
    spdx_license: str | None
    eligible: bool
    reason: str
    evidence_url: str


@dataclass(frozen=True)
class SourceProvenance:
    """Traceable provenance record for a Part A base workflow."""

    source_repo: str
    repo_url: str
    workflow_path: str
    commit_sha: str
    original_hash: str
    normalised_hash: str
    spdx_license: str
    license_evidence: str
    dataset_id: str
    import_method: str
    collection_date: str
    archetype: str
    part: str  # "A" or "synthetic"
    eligible: bool
    exclusion_reason: str | None = None
    duplicate_group: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary."""
        return asdict(self)


def evaluate_repository_license(
    repo: str,
    spdx_license: str | None,
    *,
    evidence_url: str | None = None,
) -> LicenseDecision:
    """Allow only explicitly verified MIT, Apache-2.0, or BSD SPDX licences."""
    ev_url = evidence_url or f"https://api.github.com/repos/{repo}"
    if not spdx_license or spdx_license in ("NONE", "NOASSERTION"):
        return LicenseDecision(
            repo=repo,
            spdx_license=spdx_license,
            eligible=False,
            reason=f"unverified_or_missing_license:{spdx_license or 'NONE'}",
            evidence_url=ev_url,
        )
    if spdx_license not in ALLOWED_SPDX_LICENSES:
        return LicenseDecision(
            repo=repo,
            spdx_license=spdx_license,
            eligible=False,
            reason=f"non_permissive_license:{spdx_license}",
            evidence_url=ev_url,
        )
    return LicenseDecision(
        repo=repo,
        spdx_license=spdx_license,
        eligible=True,
        reason="permissive_spdx_verified",
        evidence_url=ev_url,
    )


def _canonicalize(obj: Any) -> Any:
    if isinstance(obj, dict):
        # Convert boolean/int keys (e.g. YAML `on:` parsed as True in YAML 1.1) deterministically
        norm_items = [
            ("on" if (isinstance(k, bool) and k is True) else str(k), v)
            for k, v in obj.items()
        ]
        return {k: _canonicalize(v) for k, v in sorted(norm_items, key=lambda kv: kv[0])}
    if isinstance(obj, list):
        return [_canonicalize(v) for v in obj]
    return obj


def normalize_yaml_for_dedup(yaml_text: str) -> str:
    """Parse workflow YAML safely and emit canonical JSON for deduplication."""
    yaml = YAML(typ="safe")
    doc = yaml.load(StringIO(yaml_text))
    if doc is None:
        return "null"
    return json.dumps(_canonicalize(doc), sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def normalized_yaml_hash(yaml_text: str) -> str:
    """Return SHA-256 of the normalised workflow structure (falls back to raw SHA-256)."""
    try:
        canonical = normalize_yaml_for_dedup(yaml_text)
    except Exception:
        canonical = yaml_text
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def raw_yaml_hash(yaml_text: str) -> str:
    """Return SHA-256 of the exact untouched workflow bytes."""
    return hashlib.sha256(yaml_text.encode("utf-8")).hexdigest()
