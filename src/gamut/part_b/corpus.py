"""Part B corpus ingestion, metadata extraction, provenance, and deduplication (§8.1, §9, §25)."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from gamut.db.models import Variant, Workflow
from gamut.mutate.bundle import LOCAL_REF_RE, inspect_local_dependencies
from gamut.part_a.provenance import ALLOWED_SPDX_LICENSES, normalized_yaml_hash, raw_yaml_hash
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
    session.execute(text("SELECT pg_advisory_xact_lock(hashtext('gamut_part_b_ingest'))"))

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

        # Idempotent resume: skip inserting if (part='B', source_repo, path, file_hash) exists
        existing_wf = session.execute(
            select(Workflow).where(
                Workflow.part == "B",
                Workflow.source_repo == source_repo,
                Workflow.path == orig_path,
                Workflow.file_hash == meta["file_hash"],
            )
        ).scalar_one_or_none()
        if existing_wf is not None:
            ingested_ids.append(existing_wf.id)
            continue

        licence_ok = licence in ALLOWED_SPDX_LICENSES
        wf_valid = bool(meta["valid"] and licence_ok)
        unsupported_list = list(meta["unsupported_constructs"])
        invalid_reason = meta["invalid_reason"]
        if not licence_ok:
            unsupported_list.append("unverified_or_non_permissive_licence")
            if not invalid_reason:
                invalid_reason = f"unverified_or_non_permissive_licence:{licence}"

        dup_of: int | None = None
        if not meta["valid"]:
            dedup_status = "invalid"
            invalid_count += 1
        elif not licence_ok:
            dedup_status = "ineligible_license"
        elif meta["normalised_hash"] in seen_norm:
            dup_of = seen_norm[meta["normalised_hash"]]
            dedup_status = "duplicate"
            duplicate_count += 1
        else:
            dedup_status = "unique"
            unique_count += 1

        if meta["has_unresolved_local_refs"]:
            unresolved_count += 1
        if unsupported_list:
            unsupported_count += 1

        prov_details = {
            k: prov[k]
            for k in ("license_file_ref", "licence_verified_at", "evidence_url", "source_url")
            if prov.get(k) is not None
        }
        categories = {
            "triggers": meta["triggers"],
            "job_count": meta["job_count"],
            "has_reusable": meta["has_reusable"],
            "has_matrix": meta["has_matrix"],
            "dedup_status": dedup_status,
            "invalid_reason": invalid_reason,
            "unsupported_constructs": unsupported_list,
            "local_dependencies": meta["local_dependencies"],
            "source_org": source_repo.split("/")[0] if "/" in source_repo else source_repo,
            "provenance_details": prov_details,
        }

        wf = Workflow(
            part="B",
            source_repo=source_repo,
            path=orig_path,
            commit_sha=commit_sha,
            licence=licence,
            file_hash=meta["file_hash"],
            normalised_hash=meta["normalised_hash"],
            valid=wf_valid,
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


def preview_corpus_directory_dry_run(
    session: Session,
    corpus_dir: Path,
    *,
    dataset_id: str,
    source_metadata_map: dict[str, dict[str, Any]] | None = None,
    fetch_skipped: list[dict[str, Any]] | None = None,
    manifest_out_path: Path | None = None,
) -> dict[str, Any]:
    """Non-mutating dry-run preview of candidate corpus ingestion (§8.1, §9, §25.4)."""
    src_map = source_metadata_map or {}
    files = sorted(
        p for p in corpus_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".yml", ".yaml"}
    )

    existing_rows = session.execute(
        select(
            Workflow.id,
            Workflow.source_repo,
            Workflow.path,
            Workflow.file_hash,
            Workflow.normalised_hash,
            Workflow.valid,
            Workflow.duplicate_of_workflow_id,
        ).where(Workflow.part == "B")
    ).all()

    existing_source_key: dict[tuple[str, str, str], int] = {}
    existing_file_hash: dict[str, int] = {}
    existing_norm_hash: dict[str, int] = {}
    for wf_id, s_repo, w_path, f_hash, n_hash, is_valid, dup_of in existing_rows:
        existing_source_key[(s_repo, w_path, f_hash)] = wf_id
        if is_valid and dup_of is None:
            existing_file_hash.setdefault(f_hash, wf_id)
            existing_norm_hash.setdefault(n_hash, wf_id)

    batch_file_hash: dict[str, str] = {}
    batch_norm_hash: dict[str, str] = {}
    candidates: list[dict[str, Any]] = []

    counts: dict[str, int] = {
        "new_eligible_unique": 0,
        "exact_duplicate": 0,
        "normalised_duplicate": 0,
        "invalid_yaml": 0,
        "schema_invalid": 0,
        "licence_excluded": 0,
        "licence_unverified": 0,
        "fetch_failure": 0,
    }
    unresolved_local_refs_count = 0
    yaml_valid_count = 0
    schema_valid_count = 0
    licence_eligible_count = 0

    for sk in fetch_skipped or []:
        counts["fetch_failure"] += 1
        candidates.append(
            {
                "source_repo": sk.get("repo"),
                "path": sk.get("path"),
                "classification": "fetch_failure",
                "reason": sk.get("reason"),
                "has_unresolved_local_refs": False,
            }
        )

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
        licence_ok = licence in ALLOWED_SPDX_LICENSES

        doc, pr = parse_safe_yaml(yaml_text)
        yaml_ok = bool(pr.passed and doc is not None)
        if yaml_ok:
            yaml_valid_count += 1
        schema_ok = bool(meta["valid"])
        if schema_ok:
            schema_valid_count += 1
        if licence_ok:
            licence_eligible_count += 1
        if meta["has_unresolved_local_refs"]:
            unresolved_local_refs_count += 1

        f_hash = meta["file_hash"]
        n_hash = meta["normalised_hash"]
        dup_target: dict[str, Any] | None = None

        if not licence_ok:
            classification = (
                "licence_unverified"
                if licence in ("unknown", "NOASSERTION", "", None)
                else "licence_excluded"
            )
        elif not yaml_ok:
            classification = "invalid_yaml"
        elif not schema_ok:
            classification = "schema_invalid"
        elif (source_repo, orig_path, f_hash) in existing_source_key:
            classification = "exact_duplicate"
            dup_target = {
                "scope": "existing_db_same_source",
                "workflow_id": existing_source_key[(source_repo, orig_path, f_hash)],
            }
        elif f_hash in existing_file_hash:
            classification = "exact_duplicate"
            dup_target = {"scope": "existing_db", "workflow_id": existing_file_hash[f_hash]}
        elif f_hash in batch_file_hash:
            classification = "exact_duplicate"
            dup_target = {"scope": "batch", "candidate_rel": batch_file_hash[f_hash]}
        elif n_hash in existing_norm_hash:
            classification = "normalised_duplicate"
            dup_target = {"scope": "existing_db", "workflow_id": existing_norm_hash[n_hash]}
        elif n_hash in batch_norm_hash:
            classification = "normalised_duplicate"
            dup_target = {"scope": "batch", "candidate_rel": batch_norm_hash[n_hash]}
        else:
            classification = "new_eligible_unique"
            batch_file_hash[f_hash] = rel
            batch_norm_hash[n_hash] = rel

        counts[classification] += 1
        candidates.append(
            {
                "rel_path": rel,
                "source_repo": source_repo,
                "path": orig_path,
                "commit_sha": commit_sha,
                "licence": licence,
                "licence_eligible": licence_ok,
                "license_file_ref": prov.get("license_file_ref"),
                "licence_verified_at": prov.get("licence_verified_at"),
                "evidence_url": prov.get("evidence_url"),
                "source_url": prov.get("source_url"),
                "file_hash": f_hash,
                "normalised_hash": n_hash,
                "yaml_valid": yaml_ok,
                "schema_valid": schema_ok,
                "invalid_reason": meta["invalid_reason"],
                "has_unresolved_local_refs": meta["has_unresolved_local_refs"],
                "local_dependencies": meta.get("local_dependencies", []),
                "unsupported_constructs": meta.get("unsupported_constructs", []),
                "triggers": meta.get("triggers", []),
                "job_count": meta.get("job_count", 0),
                "has_matrix": meta.get("has_matrix", False),
                "has_reusable_workflow": meta.get("has_reusable", False),
                "classification": classification,
                "duplicate_of": dup_target,
            }
        )

    summary = {
        "dry_run": True,
        "dataset_id": dataset_id,
        "corpus_dir": str(corpus_dir),
        "generated_at": datetime.now(UTC).isoformat(),
        "total_candidates": len(candidates),
        "fetched_count": len(files),
        "yaml_valid_count": yaml_valid_count,
        "schema_valid_count": schema_valid_count,
        "licence_eligible_count": licence_eligible_count,
        "unresolved_local_refs_count": unresolved_local_refs_count,
        "counts_by_classification": counts,
        "proposed_db_writes": 0,
        "candidates": candidates,
    }
    if manifest_out_path is not None:
        manifest_out_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary
