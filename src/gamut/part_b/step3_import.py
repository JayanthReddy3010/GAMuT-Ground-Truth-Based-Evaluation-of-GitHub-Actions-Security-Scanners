"""Controlled, idempotent, resumable batch importer for Part B Step 3 corpus expansion."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from gamut.db.models.workflow import Variant, Workflow
from gamut.part_a.provenance import ALLOWED_SPDX_LICENSES
from gamut.part_b.corpus import parse_and_extract_workflow_metadata
from gamut.part_b.expansion_prep import normalize_repo_id, normalize_workflow_path

DEFAULT_BATCH_SIZE = 25


def import_step3_batch(
    session: Session,
    *,
    candidates: list[dict[str, Any]],
    batch_id: str,
    source_manifest: str,
    repo_root: Path,
    dataset_id: str = "part_b_step3_expansion",
    import_method: str = "step3_controlled_batch",
) -> dict[str, Any]:
    """Import a controlled batch of verified Step 2 candidates idempotently.

    Uses a PostgreSQL advisory lock plus per-candidate SAVEPOINTs so any
    single-candidate failure is isolated and repeated runs never duplicate rows.
    Never creates Experiment, Execution, Finding, or Job rows.
    """
    started_at = datetime.now(UTC)
    session.execute(text("SELECT pg_advisory_xact_lock(hashtext('gamut_part_b_ingest'))"))

    imported_count = 0
    skipped_duplicate_count = 0
    skipped_already_imported_count = 0
    rejected_count = 0
    failed_count = 0
    outcomes: list[dict[str, Any]] = []

    def _rec(
        cid: str,
        repo: str,
        wf_path: str,
        status: str,
        *,
        reason: str | None = None,
        workflow_id: int | None = None,
        variant_id: int | None = None,
        canonical_workflow_id: int | None = None,
    ) -> dict[str, Any]:
        return {
            "candidate_id": cid,
            "repo": repo,
            "workflow_path": wf_path,
            "status": status,
            "reason": reason,
            "workflow_id": workflow_id,
            "variant_id": variant_id,
            "canonical_workflow_id": canonical_workflow_id,
        }

    for cand in candidates:
        cid = str(cand.get("candidate_id") or "")
        repo = str(cand.get("repo") or "").strip()
        wf_path = normalize_workflow_path(str(cand.get("workflow_path") or ""))
        commit_sha = str(cand.get("commit_sha") or "").strip()
        licence = str(cand.get("licence") or "").strip()
        lic_status = str(cand.get("licence_verification_status") or "").strip()
        orig_rel = cand.get("original_yaml_path")

        # 1. Strict licence & provenance pre-checks
        if lic_status != "verified" or licence not in ALLOWED_SPDX_LICENSES:
            rejected_count += 1
            outcomes.append(_rec(cid, repo, wf_path, "rejected_licence", reason=f"licence_not_verified_or_disallowed:{lic_status}:{licence}"))
            continue
        if len(commit_sha) != 40:
            rejected_count += 1
            outcomes.append(_rec(cid, repo, wf_path, "rejected_provenance", reason="invalid_or_missing_commit_sha"))
            continue
        if not orig_rel or not (repo_root / str(orig_rel)).is_file():
            failed_count += 1
            outcomes.append(_rec(cid, repo, wf_path, "failed", reason=f"missing_yaml_file:{orig_rel}"))
            continue

        yaml_file = repo_root / str(orig_rel)
        yaml_text = yaml_file.read_text(encoding="utf-8", errors="replace")
        meta = parse_and_extract_workflow_metadata(yaml_text)
        if not meta["valid"]:
            rejected_count += 1
            outcomes.append(_rec(cid, repo, wf_path, "rejected_invalid", reason=meta["invalid_reason"] or "invalid_yaml_or_schema"))
            continue

        expected_orig_hash = cand.get("original_yaml_hash")
        expected_norm_hash = cand.get("normalized_yaml_hash")
        if expected_orig_hash and meta["file_hash"] != expected_orig_hash:
            failed_count += 1
            outcomes.append(_rec(cid, repo, wf_path, "failed", reason="original_yaml_hash_mismatch"))
            continue
        if expected_norm_hash and meta["normalised_hash"] != expected_norm_hash:
            failed_count += 1
            outcomes.append(_rec(cid, repo, wf_path, "failed", reason="normalized_yaml_hash_mismatch"))
            continue

        # 2. Per-candidate savepoint for safe isolation
        try:
            with session.begin_nested():
                repo_norm = normalize_repo_id(repo)
                existing_rp = session.scalars(
                    select(Workflow).where(
                        Workflow.part == "B",
                        func.lower(Workflow.source_repo) == repo_norm,
                        Workflow.path == wf_path,
                    )
                ).first()
                if existing_rp is not None:
                    if existing_rp.file_hash == meta["file_hash"]:
                        existing_var = session.scalars(
                            select(Variant).where(
                                Variant.workflow_id == existing_rp.id,
                                Variant.kind == "original",
                            )
                        ).first()
                        skipped_already_imported_count += 1
                        outcomes.append(
                            _rec(
                                cid,
                                repo,
                                wf_path,
                                "skipped_already_imported",
                                reason="already_imported_exact_match",
                                workflow_id=existing_rp.id,
                                variant_id=existing_var.id if existing_var else None,
                            )
                        )
                    else:
                        skipped_duplicate_count += 1
                        outcomes.append(
                            _rec(
                                cid,
                                repo,
                                wf_path,
                                "skipped_duplicate",
                                reason="duplicate_existing_repo_path",
                                canonical_workflow_id=existing_rp.id,
                            )
                        )
                    continue

                existing_nh = session.scalars(
                    select(Workflow).where(
                        Workflow.part == "B",
                        Workflow.valid.is_(True),
                        Workflow.duplicate_of_workflow_id.is_(None),
                        Workflow.normalised_hash == meta["normalised_hash"],
                    )
                ).first()
                if existing_nh is not None:
                    skipped_duplicate_count += 1
                    outcomes.append(
                        _rec(
                            cid,
                            repo,
                            wf_path,
                            "skipped_duplicate",
                            reason="duplicate_existing_normalized_hash",
                            canonical_workflow_id=existing_nh.id,
                        )
                    )
                    continue

                prov_details = {
                    k: cand[k]
                    for k in ("licence_evidence_ref", "source_url", "retrieval_timestamp", "candidate_id")
                    if cand.get(k) is not None
                }
                prov_details["batch_id"] = batch_id
                prov_details["source_manifest"] = source_manifest

                categories = {
                    "triggers": meta["triggers"],
                    "job_count": meta["job_count"],
                    "has_reusable": meta["has_reusable"],
                    "has_matrix": meta["has_matrix"],
                    "dedup_status": "unique",
                    "invalid_reason": None,
                    "unsupported_constructs": list(meta["unsupported_constructs"]),
                    "local_dependencies": meta["local_dependencies"],
                    "source_org": repo.split("/")[0] if "/" in repo else repo,
                    "provenance_details": prov_details,
                }

                wf = Workflow(
                    part="B",
                    source_repo=repo,
                    path=wf_path,
                    commit_sha=commit_sha,
                    licence=licence,
                    file_hash=meta["file_hash"],
                    normalised_hash=meta["normalised_hash"],
                    valid=True,
                    eligibility=meta["eligibility"],
                    categories=categories,
                    archetype="corpus",
                    dataset_id=dataset_id,
                    import_method=import_method,
                    collection_date=started_at,
                    has_unresolved_local_refs=meta["has_unresolved_local_refs"],
                    duplicate_of_workflow_id=None,
                )
                session.add(wf)
                session.flush()

                var = Variant(
                    workflow_id=wf.id,
                    kind="original",
                    content_hash=meta["file_hash"],
                    storage_path=str(yaml_file),
                )
                session.add(var)
                session.flush()

                imported_count += 1
                outcomes.append(
                    _rec(
                        cid,
                        repo,
                        wf_path,
                        "imported",
                        workflow_id=wf.id,
                        variant_id=var.id,
                    )
                )
        except Exception as exc:
            failed_count += 1
            outcomes.append(_rec(cid, repo, wf_path, "failed", reason=f"db_error:{type(exc).__name__}"))

    finished_at = datetime.now(UTC)
    return {
        "batch_id": batch_id,
        "source_manifest": source_manifest,
        "dataset_id": dataset_id,
        "started_at": started_at.isoformat(),
        "completed_at": finished_at.isoformat(),
        "total_candidates": len(candidates),
        "imported_count": imported_count,
        "skipped_already_imported_count": skipped_already_imported_count,
        "skipped_duplicate_count": skipped_duplicate_count,
        "rejected_count": rejected_count,
        "failed_count": failed_count,
        "resumption_status": "complete" if failed_count == 0 else "partial_with_failures",
        "outcomes": outcomes,
    }


def run_controlled_step3_batches(
    session_factory: Any,
    *,
    candidates: list[dict[str, Any]],
    source_manifest: str,
    repo_root: Path,
    batch_size: int = DEFAULT_BATCH_SIZE,
    batches_out_dir: Path | None = None,
) -> dict[str, Any]:
    """Execute controlled sequential batches with per-batch commits and audit logs."""
    batch_reports: list[dict[str, Any]] = []
    for idx in range(0, len(candidates), batch_size):
        chunk = candidates[idx : idx + batch_size]
        batch_num = (idx // batch_size) + 1
        batch_id = f"step3_batch_{batch_num:02d}"
        with session_factory.begin() as session:
            rep = import_step3_batch(
                session,
                candidates=chunk,
                batch_id=batch_id,
                source_manifest=source_manifest,
                repo_root=repo_root,
            )
        batch_reports.append(rep)
        if batches_out_dir is not None:
            batches_out_dir.mkdir(parents=True, exist_ok=True)
            (batches_out_dir / f"{batch_id}.json").write_text(
                json.dumps(rep, indent=2) + "\n", encoding="utf-8"
            )

    return {
        "total_batches": len(batch_reports),
        "batch_size": batch_size,
        "total_candidates": len(candidates),
        "total_imported": sum(b["imported_count"] for b in batch_reports),
        "total_skipped_already_imported": sum(b["skipped_already_imported_count"] for b in batch_reports),
        "total_skipped_duplicate": sum(b["skipped_duplicate_count"] for b in batch_reports),
        "total_rejected": sum(b["rejected_count"] for b in batch_reports),
        "total_failed": sum(b["failed_count"] for b in batch_reports),
        "batches": batch_reports,
    }
