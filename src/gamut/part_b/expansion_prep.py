"""Part B corpus expansion preparation: licence verification, validation, deduplication, and manifest generation."""

from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.db.models.workflow import Workflow
from gamut.part_a.provenance import ALLOWED_SPDX_LICENSES
from gamut.part_b.corpus import parse_and_extract_workflow_metadata


def normalize_repo_id(repo: str) -> str:
    """Return canonical lowercase owner/repo identifier."""
    return repo.strip().lower()


def normalize_workflow_path(workflow_file: str) -> str:
    """Normalize a workflow filename or relative path to .github/workflows/<name>."""
    cleaned = workflow_file.strip().lstrip("/")
    if not cleaned.startswith(".github/workflows/"):
        cleaned = f".github/workflows/{cleaned}"
    return cleaned


def load_existing_corpus_index(session: Session) -> dict[str, Any]:
    """Load read-only identity and hash indexes from existing Part B workflows."""
    rows = session.scalars(
        select(Workflow).where(Workflow.part == "B").order_by(Workflow.id.asc())
    ).all()
    repo_paths: dict[tuple[str, str], int] = {}
    norm_hashes: dict[str, int] = {}
    file_hashes: dict[str, int] = {}
    eligible_count = 0
    invalid_count = 0
    for wf in rows:
        key = (normalize_repo_id(wf.source_repo), wf.path.strip())
        repo_paths.setdefault(key, wf.id)
        if wf.normalised_hash:
            norm_hashes.setdefault(wf.normalised_hash, wf.id)
        if wf.file_hash:
            file_hashes.setdefault(wf.file_hash, wf.id)
        if wf.valid:
            eligible_count += 1
        else:
            invalid_count += 1
    return {
        "total_imported": len(rows),
        "eligible_count": eligible_count,
        "invalid_count": invalid_count,
        "repo_paths": repo_paths,
        "norm_hashes": norm_hashes,
        "file_hashes": file_hashes,
    }


def verify_repo_licence_github(
    repo: str,
    client: httpx.Client,
    *,
    verified_at: str | None = None,
) -> dict[str, Any]:
    """Verify repository SPDX licence, default branch, pinned commit SHA, and LICENSE file."""
    ts = verified_at or datetime.now(UTC).isoformat()
    api_url = f"https://api.github.com/repos/{repo}"
    resp = client.get(api_url, timeout=15.0)
    if resp.status_code != 200:
        return {
            "repo": repo,
            "spdx_license": None,
            "eligible": False,
            "reason": f"github_api_http_{resp.status_code}",
            "evidence_url": api_url,
            "verified_at": ts,
        }

    meta = resp.json()
    lic_obj = meta.get("license") or {}
    spdx = str(lic_obj.get("spdx_id") or "").strip() or None
    default_branch = str(meta.get("default_branch") or "main").strip()

    if spdx not in ALLOWED_SPDX_LICENSES:
        return {
            "repo": repo,
            "spdx_license": spdx or "NONE",
            "eligible": False,
            "reason": f"non_permissive_or_unverified_spdx:{spdx or 'NONE'}",
            "evidence_url": api_url,
            "default_branch": default_branch,
            "verified_at": ts,
        }

    commit_url = f"https://api.github.com/repos/{repo}/commits/{default_branch}"
    c_resp = client.get(commit_url, timeout=15.0)
    if c_resp.status_code != 200:
        return {
            "repo": repo,
            "spdx_license": spdx,
            "eligible": False,
            "reason": f"commit_lookup_http_{c_resp.status_code}",
            "evidence_url": commit_url,
            "default_branch": default_branch,
            "verified_at": ts,
        }
    commit_sha = str(c_resp.json().get("sha") or "").strip()
    if len(commit_sha) != 40:
        return {
            "repo": repo,
            "spdx_license": spdx,
            "eligible": False,
            "reason": "invalid_commit_sha",
            "evidence_url": commit_url,
            "default_branch": default_branch,
            "verified_at": ts,
        }

    # Check pinned-commit LICENSE file via raw.githubusercontent.com (0 core API quota)
    license_file_ref = None
    for fname in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"):
        raw_lic_url = f"https://raw.githubusercontent.com/{repo}/{commit_sha}/{fname}"
        l_resp = client.get(raw_lic_url, timeout=15.0)
        if l_resp.status_code == 200 and len(l_resp.text.strip()) > 20:
            license_file_ref = raw_lic_url
            break

    if license_file_ref is None:
        return {
            "repo": repo,
            "spdx_license": spdx,
            "eligible": False,
            "reason": "missing_pinned_license_file",
            "evidence_url": api_url,
            "default_branch": default_branch,
            "commit_sha": commit_sha,
            "verified_at": ts,
        }

    return {
        "repo": repo,
        "spdx_license": spdx,
        "eligible": True,
        "reason": "permissive_spdx_and_pinned_license_verified",
        "evidence_url": api_url,
        "default_branch": default_branch,
        "commit_sha": commit_sha,
        "license_file_ref": license_file_ref,
        "verified_at": ts,
    }


def load_catalog_rows(catalog_csv: Path) -> list[dict[str, str]]:
    """Load candidate rows from the sparkrew reference catalog CSV."""
    with catalog_csv.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def evaluate_candidate_records(
    *,
    raw_candidates: list[dict[str, Any]],
    existing_index: dict[str, Any],
    target_total: int = 1500,
) -> dict[str, Any]:
    """Validate, deduplicate, and classify candidate workflows without DB writes."""
    existing_repo_paths: dict[tuple[str, str], int] = existing_index["repo_paths"]
    existing_norm_hashes: dict[str, int] = existing_index["norm_hashes"]

    seen_repo_paths: dict[tuple[str, str], str] = {}
    seen_norm_hashes: dict[str, str] = {}

    import_ready: list[dict[str, Any]] = []
    invalid_candidates: list[dict[str, Any]] = []
    duplicate_candidates: list[dict[str, Any]] = []
    licence_rejected: list[dict[str, Any]] = []
    licence_unverified: list[dict[str, Any]] = []
    retrieval_failed: list[dict[str, Any]] = []
    needs_review: list[dict[str, Any]] = []

    for item in raw_candidates:
        cid = str(item["candidate_id"])
        repo = str(item["repo"])
        org = repo.split("/")[0] if "/" in repo else ""
        wf_path = normalize_workflow_path(str(item["workflow_path"]))
        repo_norm = normalize_repo_id(repo)
        rp_key = (repo_norm, wf_path)

        base_rec: dict[str, Any] = {
            "candidate_id": cid,
            "repo": repo,
            "organization": org,
            "repository_url": f"https://github.com/{repo}",
            "workflow_path": wf_path,
            "commit_sha": item.get("commit_sha"),
            "licence": item.get("licence"),
            "licence_verification_status": item.get("licence_verification_status"),
            "licence_evidence_ref": item.get("licence_evidence_ref"),
            "source_url": item.get("source_url"),
            "retrieval_timestamp": item.get("retrieval_timestamp"),
            "original_yaml_path": item.get("original_yaml_path"),
        }

        lic_status = item.get("licence_verification_status")
        if lic_status == "rejected":
            base_rec["category"] = "licence_rejected"
            base_rec["exclusion_reason"] = item.get("exclusion_reason") or "licence_rejected"
            licence_rejected.append(base_rec)
            continue
        if lic_status == "unverified":
            base_rec["category"] = "licence_unverified"
            base_rec["exclusion_reason"] = item.get("exclusion_reason") or "licence_unverified"
            licence_unverified.append(base_rec)
            continue
        if lic_status == "needs_review":
            base_rec["category"] = "needs_review"
            base_rec["exclusion_reason"] = item.get("exclusion_reason") or "licence_needs_review"
            needs_review.append(base_rec)
            continue

        # Check repo/path duplication against existing corpus BEFORE counting retrieval/validation
        if rp_key in existing_repo_paths:
            base_rec["category"] = "duplicate"
            base_rec["duplicate_status"] = "duplicate_of_existing_corpus_repo_path"
            base_rec["existing_corpus_status"] = f"existing_workflow:{existing_repo_paths[rp_key]}"
            base_rec["canonical_workflow_id"] = existing_repo_paths[rp_key]
            base_rec["exclusion_reason"] = "duplicate_existing_repo_path"
            duplicate_candidates.append(base_rec)
            continue
        if rp_key in seen_repo_paths:
            base_rec["category"] = "duplicate"
            base_rec["duplicate_status"] = "duplicate_of_candidate_repo_path"
            base_rec["existing_corpus_status"] = "not_in_existing_corpus"
            base_rec["canonical_candidate_id"] = seen_repo_paths[rp_key]
            base_rec["exclusion_reason"] = "duplicate_candidate_repo_path"
            duplicate_candidates.append(base_rec)
            continue

        yaml_text = item.get("yaml_text")
        if yaml_text is None:
            base_rec["category"] = "retrieval_failed"
            base_rec["exclusion_reason"] = item.get("retrieval_error") or "retrieval_failed"
            retrieval_failed.append(base_rec)
            continue

        meta = parse_and_extract_workflow_metadata(yaml_text)
        base_rec["original_yaml_hash"] = meta["file_hash"]
        base_rec["normalized_yaml_hash"] = meta["normalised_hash"]
        base_rec["validation_status"] = "valid" if meta["valid"] else "invalid"
        base_rec["invalid_reason"] = meta["invalid_reason"]
        base_rec["local_reference_status"] = (
            "unresolved_local_refs" if meta["has_unresolved_local_refs"] else "self_contained"
        )
        base_rec["local_dependencies"] = meta["local_dependencies"]
        base_rec["triggers"] = meta["triggers"]
        base_rec["job_count"] = meta["job_count"]

        if not meta["valid"]:
            base_rec["category"] = "invalid"
            base_rec["existing_corpus_status"] = "not_imported"
            base_rec["exclusion_reason"] = meta["invalid_reason"] or "schema_or_yaml_invalid"
            invalid_candidates.append(base_rec)
            continue

        nhash = meta["normalised_hash"]
        if nhash in existing_norm_hashes:
            base_rec["category"] = "duplicate"
            base_rec["duplicate_status"] = "duplicate_of_existing_corpus_normalized_hash"
            base_rec["existing_corpus_status"] = f"existing_workflow:{existing_norm_hashes[nhash]}"
            base_rec["canonical_workflow_id"] = existing_norm_hashes[nhash]
            base_rec["exclusion_reason"] = "duplicate_existing_normalized_hash"
            duplicate_candidates.append(base_rec)
            continue
        if nhash in seen_norm_hashes:
            base_rec["category"] = "duplicate"
            base_rec["duplicate_status"] = "duplicate_of_candidate_normalized_hash"
            base_rec["existing_corpus_status"] = "not_in_existing_corpus"
            base_rec["canonical_candidate_id"] = seen_norm_hashes[nhash]
            base_rec["exclusion_reason"] = "duplicate_candidate_normalized_hash"
            duplicate_candidates.append(base_rec)
            continue

        seen_repo_paths[rp_key] = cid
        seen_norm_hashes[nhash] = cid
        base_rec["category"] = "import_ready"
        base_rec["duplicate_status"] = "unique"
        base_rec["existing_corpus_status"] = "new_unique"
        base_rec["exclusion_reason"] = None
        import_ready.append(base_rec)

    by_org = Counter(r["organization"] for r in import_ready)
    by_repo = Counter(r["repo"] for r in import_ready)
    by_licence = Counter(r["licence"] for r in import_ready)
    unresolved_ready = sum(
        1 for r in import_ready if r.get("local_reference_status") == "unresolved_local_refs"
    )
    existing_eligible = int(existing_index["eligible_count"])
    projected_total = existing_eligible + len(import_ready)
    shortfall = max(0, target_total - projected_total)

    return {
        "summary": {
            "total_evaluated": len(raw_candidates),
            "import_ready_count": len(import_ready),
            "invalid_count": len(invalid_candidates),
            "duplicate_count": len(duplicate_candidates),
            "licence_rejected_count": len(licence_rejected),
            "licence_unverified_count": len(licence_unverified),
            "retrieval_failed_count": len(retrieval_failed),
            "needs_review_count": len(needs_review),
            "existing_eligible_count": existing_eligible,
            "projected_total_eligible": projected_total,
            "target_total": target_total,
            "shortfall_to_target": shortfall,
            "import_ready_unresolved_local_refs": unresolved_ready,
            "by_organization": dict(by_org.most_common()),
            "by_repo": dict(by_repo.most_common()),
            "by_licence": dict(by_licence.most_common()),
        },
        "import_ready": import_ready,
        "invalid": invalid_candidates,
        "duplicates": duplicate_candidates,
        "licence_rejected": licence_rejected,
        "licence_unverified": licence_unverified,
        "retrieval_failed": retrieval_failed,
        "needs_review": needs_review,
    }


def write_manifest_json(path: Path, payload: dict[str, Any]) -> None:
    """Write deterministic formatted JSON manifest."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
