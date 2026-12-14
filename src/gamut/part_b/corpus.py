"""Part B corpus ingestion, metadata extraction, provenance, and deduplication (§8.1, §9, §25)."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.db.models import Variant, Workflow
from gamut.mutate.bundle import LOCAL_REF_RE, inspect_local_dependencies
from gamut.part_a.provenance import normalized_yaml_hash, raw_yaml_hash
from gamut.validate.schema import parse_safe_yaml, validate_github_workflow_schema

SPARKREW_REPO_URL = "https://github.com/sparkrew/github-actions-security"
SPARKREW_COMMIT_SHA = "327c162df95c967d01dd34d815c6e01283f5b032"

_SECRET_REDACT_PATTERNS = [
    (re.compile(r"\b(ghp_[A-Za-z0-9]{10,})\b"), "[REDACTED_GHP_TOKEN]"),
    (re.compile(r"\b(gho_[A-Za-z0-9]{10,})\b"), "[REDACTED_GHO_TOKEN]"),
    (re.compile(r"\b(github_pat_[A-Za-z0-9_]{10,})\b"), "[REDACTED_GH_PAT]"),
    (re.compile(r"\b(AKIA[0-9A-Z]{16})\b"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]{16,}", re.I), r"\1[REDACTED_BEARER]"),
]


def redact_secrets(text: str) -> str:
    """Redact credential-like tokens before persisting raw scanner output."""
    out = text
    for pat, repl in _SECRET_REDACT_PATTERNS:
        out = pat.sub(repl, out)
    return out


def _extract_triggers(doc: dict[str, Any]) -> list[str]:
    on_val = doc.get("on")
    if on_val is None and True in doc:
        on_val = doc[True]
    if isinstance(on_val, str):
        return [on_val]
    if isinstance(on_val, list):
        return sorted({str(x) for x in on_val})
    if isinstance(on_val, dict):
        return sorted({str(k) for k in on_val})
    return []


def parse_and_extract_workflow_metadata(yaml_text: str) -> dict[str, Any]:
    """Parse YAML safely and extract Part B structural metadata, eligibility, and hashes."""
    file_hash = raw_yaml_hash(yaml_text)
    doc, parse_res = parse_safe_yaml(yaml_text)
    if not parse_res.passed or not isinstance(doc, dict):
        return {
            "valid": False,
            "file_hash": file_hash,
            "normalised_hash": file_hash,
            "invalid_reason": parse_res.reason or "yaml_not_a_mapping",
            "triggers": [],
            "job_count": 0,
            "has_reusable": False,
            "has_matrix": False,
            "has_unresolved_local_refs": False,
            "local_dependencies": [],
            "unsupported_constructs": ["invalid_yaml"],
            "eligibility": {},
        }

    schema_res = validate_github_workflow_schema(yaml_text)
    local_refs = sorted(set(LOCAL_REF_RE.findall(yaml_text)))
    dep_res = inspect_local_dependencies(
        ".github/workflows/workflow.yml", yaml_text, bundle_files=None
    )
    has_unresolved_local = not dep_res.eligible
    triggers = _extract_triggers(doc)
    jobs = doc.get("jobs") if isinstance(doc.get("jobs"), dict) else {}
    job_count = len(jobs)

    has_reusable = "workflow_call" in triggers or any(
        isinstance(j, dict) and isinstance(j.get("uses"), str) for j in jobs.values()
    )
    has_matrix = any(
        isinstance(j, dict) and isinstance(j.get("strategy"), dict) and "matrix" in j["strategy"]
        for j in jobs.values()
    )

    unsupported: list[str] = []
    if not schema_res.passed:
        unsupported.append("schema_invalid")
    if has_unresolved_local:
        unsupported.append("unresolved_local_refs")

    has_run = any(
        isinstance(j, dict)
        and isinstance(j.get("steps"), list)
        and any(isinstance(s, dict) and "run" in s for s in j["steps"])
        for j in jobs.values()
    )
    has_uses = any(
        isinstance(j, dict)
        and (
            "uses" in j
            or (
                isinstance(j.get("steps"), list)
                and any(isinstance(s, dict) and "uses" in s for s in j["steps"])
            )
        )
        for j in jobs.values()
    )
    privileged_trig = any(
        t in {"pull_request_target", "issue_comment", "workflow_run"} for t in triggers
    )

    eligibility = {
        "injection": bool(has_run),
        "excessive_permissions": bool(job_count > 0),
        "unpinned_dependencies": bool(has_uses),
        "privileged_triggers": bool(privileged_trig or "pull_request" in triggers),
        "secrets_exposure": bool(job_count > 0),
    }

    norm_hash = normalized_yaml_hash(yaml_text)
    return {
        "valid": bool(schema_res.passed),
        "file_hash": file_hash,
        "normalised_hash": norm_hash,
        "invalid_reason": None if schema_res.passed else "; ".join(schema_res.errors[:3]),
        "triggers": triggers,
        "job_count": job_count,
        "has_reusable": has_reusable,
        "has_matrix": has_matrix,
        "has_unresolved_local_refs": bool(has_unresolved_local),
        "local_dependencies": local_refs,
        "unsupported_constructs": unsupported,
        "eligibility": eligibility,
    }


def build_sparkrew_catalog_summary(csv_path: Path) -> dict[str, Any]:
    """Count verified rows, repositories, and organizations in the sparkrew catalog CSV."""
    raw = csv_path.read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))
    repos = {r.get("repo", "").strip() for r in rows if r.get("repo")}
    orgs = {r.split("/")[0] for r in repos if "/" in r}
    return {
        "repo_url": SPARKREW_REPO_URL,
        "commit_sha": SPARKREW_COMMIT_SHA,
        "dataset_license": None,
        "license_status": "unverified_no_license_file",
        "csv_path": str(csv_path),
        "csv_sha256": hashlib.sha256(raw).hexdigest(),
        "total_workflows": len(rows),
        "distinct_repositories": len(repos),
        "distinct_organizations": len(orgs),
    }


def ingest_corpus_directory(
    session: Session,
    corpus_dir: Path,
    *,
    dataset_id: str,
    source_metadata_map: dict[str, dict[str, Any]] | None = None,
    import_method: str = "corpus_directory_import",
    manifest_out_path: Path | None = None,
) -> dict[str, Any]:
    """Ingest a Part B corpus directory into PostgreSQL without altering original files."""
    files = sorted(
        p for p in corpus_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".yml", ".yaml"}
    )
    now = datetime.now(UTC)
    src_map = source_metadata_map or {}

    # Seed seen normalised hashes from existing Part B unique workflows
    seen_norm: dict[str, int] = {}
    existing_unique = session.execute(
        select(Workflow.id, Workflow.normalised_hash).where(
            Workflow.part == "B",
            Workflow.valid.is_(True),
            Workflow.duplicate_of_workflow_id.is_(None),
        )
    ).all()
    for wf_id, nh in existing_unique:
        seen_norm.setdefault(nh, wf_id)

    ingested_ids: list[int] = []
    unique_count = 0
    duplicate_count = 0
    invalid_count = 0
    unresolved_count = 0
    unsupported_count = 0

    for fp in files:
        rel = fp.relative_to(corpus_dir).as_posix()
        yaml_text = fp.read_text(encoding="utf-8", errors="replace")
        meta = parse_and_extract_workflow_metadata(yaml_text)
        prov = src_map.get(rel, {})
        source_repo = prov.get("source_repo") or (
            rel.split("/")[0] + "/" + rel.split("/")[1] if rel.count("/") >= 2 else "local/corpus"
        )
        orig_path = prov.get("path") or rel
        commit_sha = prov.get("commit_sha")
        licence = prov.get("licence") or "unknown"

        dup_of: int | None = None
        if not meta["valid"]:
            dedup_status = "invalid"
            invalid_count += 1
        elif meta["normalised_hash"] in seen_norm:
            dup_of = seen_norm[meta["normalised_hash"]]
            dedup_status = "duplicate"
            duplicate_count += 1
        else:
            dedup_status = "unique"
            unique_count += 1

        if meta["has_unresolved_local_refs"]:
            unresolved_count += 1
        if meta["unsupported_constructs"]:
            unsupported_count += 1

        categories = {
            "triggers": meta["triggers"],
            "job_count": meta["job_count"],
            "has_reusable": meta["has_reusable"],
            "has_matrix": meta["has_matrix"],
            "dedup_status": dedup_status,
            "invalid_reason": meta["invalid_reason"],
            "unsupported_constructs": meta["unsupported_constructs"],
            "local_dependencies": meta["local_dependencies"],
            "source_org": source_repo.split("/")[0] if "/" in source_repo else source_repo,
        }

        wf = Workflow(
            part="B",
            source_repo=source_repo,
            path=orig_path,
            commit_sha=commit_sha,
            licence=licence,
            file_hash=meta["file_hash"],
            normalised_hash=meta["normalised_hash"],
            valid=meta["valid"],
            eligibility=meta["eligibility"],
            categories=categories,
            archetype="corpus",
            dataset_id=dataset_id,
            import_method=import_method,
            collection_date=now,
            has_unresolved_local_refs=meta["has_unresolved_local_refs"],
            duplicate_of_workflow_id=dup_of,
        )
        session.add(wf)
        session.flush()

        if dedup_status == "unique":
            seen_norm[meta["normalised_hash"]] = wf.id

        # Create original variant pointing to unchanged corpus file
        variant = Variant(
            workflow_id=wf.id,
            kind="original",
            content_hash=meta["file_hash"],
            storage_path=str(fp),
        )
        session.add(variant)
        ingested_ids.append(wf.id)

    session.flush()

    summary = {
        "dataset_id": dataset_id,
        "corpus_dir": str(corpus_dir),
        "ingested_at": now.isoformat(),
        "total_files": len(files),
        "unique_workflows": unique_count,
        "duplicate_workflows": duplicate_count,
        "invalid_workflows": invalid_count,
        "unsupported_workflows": unsupported_count,
        "unresolved_local_refs_workflows": unresolved_count,
        "workflow_ids": ingested_ids,
    }
    if manifest_out_path is not None:
        manifest_out_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary
