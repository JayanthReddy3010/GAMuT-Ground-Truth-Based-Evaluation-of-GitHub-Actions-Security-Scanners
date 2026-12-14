"""Controlled Phase 5 v2 reference rehydration and dataset builder (preserves v1 intact)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.audit.service import build_stratified_audit_sample
from gamut.db.models.workflow import Case, Workflow
from gamut.mutate.engine import MutationArtifact, generate_mutation
from gamut.mutate.ground_truth import persist_ground_truth_case
from gamut.mutate.registry import OPERATORS, discover_targets
from gamut.part_a.pipeline import INERT_CASES_README
from gamut.scanners.registry import sync_scanners_to_db
from gamut.validate.validators import ValidationReport, validate_mutation_artifact

_REPO_ROOT = Path(__file__).resolve().parents[3]
V1_MANIFEST_PATH = _REPO_ROOT / "data" / "bases" / "part_a_manifest.json"
V1_CASES_ROOT = _REPO_ROOT / "data" / "cases"
V2_MANIFEST_PATH = _REPO_ROOT / "data" / "bases" / "part_a_v2_manifest.json"
V2_CASES_ROOT = _REPO_ROOT / "data" / "cases_v2"
V2_AUDIT_SAMPLE_PATH = _REPO_ROOT / "data" / "audit" / "part_a_v2_audit_sample.json"

OWNER_EXCLUDED_V1_CASES: dict[int, str] = {
    218: "external_trust_unverified",
    222: "external_trust_unverified",
    298: "unverified_synthetic_image_digest",
}

CASE_LIMITATION_NOTES: dict[int, str] = {
    108: (
        "§25.3 limitation: external reusable workflow "
        "(swiftlang/github-workflows/.github/workflows/swift_package_test.yml@0.0.19) "
        "was not fetched or analysed; retained under same-ecosystem Swift "
        "trusted-target assumption (§6.2) based on local workflow evidence. "
        "Callee permissions and safety were NOT verified."
    ),
}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _find_v1_original_by_hash(
    v1_wf_id: int,
    expected_original_hash: str,
    cases_root: Path,
) -> str:
    for orig_path in sorted(cases_root.glob(f"wf_{v1_wf_id}_*/original.yml")):
        raw = orig_path.read_bytes()
        if _sha256_bytes(raw) == expected_original_hash:
            return raw.decode("utf-8")
    raise RuntimeError(
        f"Could not locate original.yml for v1 workflow_id={v1_wf_id} "
        f"with expected sha256={expected_original_hash}"
    )


def rehydrate_reference_db_for_v2(
    session: Session,
    *,
    v1_manifest_path: Path | None = None,
    v1_cases_root: Path | None = None,
) -> dict[str, Any]:
    """Rehydrate scanners, capability, rule_mappings, and the 57 verified v1 base workflows."""
    m1_path = (v1_manifest_path or V1_MANIFEST_PATH).resolve()
    c1_root = (v1_cases_root or V1_CASES_ROOT).resolve()
    m1 = json.loads(m1_path.read_text(encoding="utf-8"))

    scanners = sync_scanners_to_db(session)

    # Map v1 workflow_id -> base provenance from manifest + cases
    wf_id_by_repo_path: dict[tuple[str, str], int] = {}
    for c in m1["cases"]:
        # Locate workflow_id from case_id directory name or manifest entry
        wf_id = int(c["workflow_id"])
        repo = str(c["source_repo"])
        # Match against selected_bases by reading metadata.json or original.yml
        for orig_path in c1_root.glob(f"wf_{wf_id}_*/original.yml"):
            h = _sha256_bytes(orig_path.read_bytes())
            wf_id_by_repo_path[(repo, h)] = wf_id
            break

    rehydrated_workflows: dict[int, Workflow] = {}
    for base in m1["selected_bases"]:
        orig_hash = str(base["original_hash"])
        repo = str(base["source_repo"])
        v1_wf_id = wf_id_by_repo_path.get((repo, orig_hash))
        if v1_wf_id is None:
            # Fallback scan across all wf_* dirs by hash
            for orig_path in c1_root.glob("wf_*/original.yml"):
                if _sha256_bytes(orig_path.read_bytes()) == orig_hash:
                    v1_wf_id = int(orig_path.parent.name.split("_")[1])
                    break
        if v1_wf_id is None:
            raise RuntimeError(f"Missing original.yml for selected_base {repo} ({orig_hash})")

        _find_v1_original_by_hash(v1_wf_id, orig_hash, c1_root)
        existing = session.scalars(
            select(Workflow).where(
                Workflow.part == str(base["part"]),
                Workflow.file_hash == orig_hash,
            )
        ).first()
        if existing is None:
            wf = Workflow(
                part=str(base["part"]),
                source_repo=repo,
                path=str(base["workflow_path"]),
                commit_sha=str(base.get("commit_sha") or ""),
                licence=str(base.get("spdx_license") or ""),
                file_hash=orig_hash,
                normalised_hash=str(base["normalised_hash"]),
                valid=True,
                eligibility={"bundle_eligible": True, "archetype": base["archetype"]},
                categories={
                    "archetype": base["archetype"],
                    "provenance": base,
                    "rehydrated_from_v1_workflow_id": v1_wf_id,
                },
                archetype=str(base["archetype"]),
                dataset_id=str(base.get("dataset_id") or ""),
                import_method=str(base.get("import_method") or ""),
            )
            session.add(wf)
            session.flush()
        else:
            wf = existing
        rehydrated_workflows[v1_wf_id] = wf

    return {
        "scanners_synced": len(scanners),
        "workflows_rehydrated": len(rehydrated_workflows),
        "workflow_map": rehydrated_workflows,
    }


def build_part_a_v2_dataset(
    session: Session,
    *,
    v1_manifest_path: Path | None = None,
    v1_cases_root: Path | None = None,
    v2_manifest_path: Path | None = None,
    v2_cases_root: Path | None = None,
    v2_audit_sample_path: Path | None = None,
) -> dict[str, Any]:
    """Build v2 manifest, cases_v2/ files, DB v2 case/variant rows, and seed-42 v2 audit sample."""
    m1_path = (v1_manifest_path or V1_MANIFEST_PATH).resolve()
    c1_root = (v1_cases_root or V1_CASES_ROOT).resolve()
    m2_path = (v2_manifest_path or V2_MANIFEST_PATH).resolve()
    c2_root = (v2_cases_root or V2_CASES_ROOT).resolve()
    a2_path = (v2_audit_sample_path or V2_AUDIT_SAMPLE_PATH).resolve()

    c2_root.mkdir(parents=True, exist_ok=True)
    readme = c2_root / "README.md"
    if not readme.exists():
        readme.write_text(
            INERT_CASES_README.replace("data/cases/", "data/cases_v2/"), encoding="utf-8"
        )
    m2_path.parent.mkdir(parents=True, exist_ok=True)

    rehyd = rehydrate_reference_db_for_v2(
        session, v1_manifest_path=m1_path, v1_cases_root=c1_root
    )
    wf_map: dict[int, Workflow] = rehyd["workflow_map"]

    m1 = json.loads(m1_path.read_text(encoding="utf-8"))
    v1_manifest_sha256 = _sha256_bytes(m1_path.read_bytes())

    v2_cases: list[dict[str, Any]] = []
    excluded_cases: list[dict[str, Any]] = []
    cases_by_class: dict[str, int] = {}
    bases_by_class: dict[str, set[int]] = {}
    cases_by_op: dict[str, int] = {}
    selected_wf_ids: set[int] = set()

    for entry in m1["cases"]:
        v1_case_id = int(entry["case_id"])
        v1_wf_id = int(entry["workflow_id"])
        wf = wf_map[v1_wf_id]
        op_id = str(entry["operator_id"])
        op_spec = OPERATORS[op_id]

        if v1_case_id in OWNER_EXCLUDED_V1_CASES:
            excluded_cases.append(
                {
                    "v1_case_id": v1_case_id,
                    "v1_workflow_id": v1_wf_id,
                    "workflow_id": wf.id,
                    "source_repo": wf.source_repo,
                    "operator_id": op_id,
                    "weakness_class": op_spec.weakness_class,
                    "status": "EXCLUDED",
                    "exclusion_reason": OWNER_EXCLUDED_V1_CASES[v1_case_id],
                }
            )
            continue

        orig_yaml = _find_v1_original_by_hash(v1_wf_id, wf.file_hash, c1_root)
        targets = discover_targets(orig_yaml, op_id)

        if not targets:
            if op_id == "I2":
                reason = "i2_no_declared_string_dispatch_input"
            elif op_id == "P2":
                reason = "callee_permissions_unverifiable_under_25_3"
            elif op_id == "S3":
                reason = "s3_no_reachable_run_step"
            else:
                reason = "precondition_ineligible"
            excluded_cases.append(
                {
                    "v1_case_id": v1_case_id,
                    "v1_workflow_id": v1_wf_id,
                    "workflow_id": wf.id,
                    "source_repo": wf.source_repo,
                    "operator_id": op_id,
                    "weakness_class": op_spec.weakness_class,
                    "status": "EXCLUDED",
                    "exclusion_reason": reason,
                }
            )
            continue

        v1_target_path = str(entry["target_path"])
        matched = [t for t in targets if t.target_path == v1_target_path]
        target = matched[0] if matched else targets[0]

        artifact: MutationArtifact = generate_mutation(
            workflow_yaml=orig_yaml,
            operator_id=op_id,
            target_path=target.target_path,
            expected_file=str(wf.path or ".github/workflows/ci.yml"),
        )
        report: ValidationReport = validate_mutation_artifact(artifact)
        if not report.valid or report.review_status != "pending":
            excluded_cases.append(
                {
                    "v1_case_id": v1_case_id,
                    "v1_workflow_id": v1_wf_id,
                    "workflow_id": wf.id,
                    "source_repo": wf.source_repo,
                    "operator_id": op_id,
                    "weakness_class": op_spec.weakness_class,
                    "status": "EXCLUDED",
                    "exclusion_reason": f"validation_failed:{','.join(report.reasons)}",
                }
            )
            continue

        persisted = persist_ground_truth_case(
            session,
            artifact=artifact,
            report=report,
            workflow_id=wf.id,
            part=wf.part,
            source_repo=wf.source_repo,
            workflow_path=wf.path,
            cases_root=c2_root,
        )
        v2_case = session.get(Case, persisted.case_id)
        assert v2_case is not None
        val_payload = dict(v2_case.validation or {})
        val_payload["dataset_version"] = "part_a_v2"
        val_payload["v1_case_id"] = v1_case_id
        if v1_case_id in CASE_LIMITATION_NOTES:
            val_payload["limitation_note"] = CASE_LIMITATION_NOTES[v1_case_id]
        v2_case.validation = val_payload
        v2_case.review_status = "accepted"
        session.flush()

        selected_wf_ids.add(wf.id)
        cases_by_class[op_spec.weakness_class] = cases_by_class.get(op_spec.weakness_class, 0) + 1
        bases_by_class.setdefault(op_spec.weakness_class, set()).add(wf.id)
        cases_by_op[op_id] = cases_by_op.get(op_id, 0) + 1

        rec: dict[str, Any] = {
            "case_id": v2_case.id,
            "v1_case_id": v1_case_id,
            "v1_workflow_id": v1_wf_id,
            "workflow_id": wf.id,
            "source_repo": wf.source_repo,
            "operator_id": op_id,
            "weakness_class": op_spec.weakness_class,
            "target_path": target.target_path,
            "expected_file": v2_case.expected_file,
            "line_start": v2_case.line_start,
            "line_end": v2_case.line_end,
            "case_dir": str(persisted.case_dir.relative_to(_REPO_ROOT)),
            "variant_ids": {
                "original": persisted.original_variant_id,
                "hardened": persisted.hardened_variant_id,
                "mutant": persisted.mutant_variant_id,
                "twin": persisted.twin_variant_id,
            },
            "content_hashes": {
                "original": artifact.original_hash,
                "hardened": artifact.hardened_hash,
                "mutant": artifact.mutant_hash,
                "twin": artifact.twin_hash,
            },
            "review_status": v2_case.review_status,
        }
        if v1_case_id in CASE_LIMITATION_NOTES:
            rec["limitation_note"] = CASE_LIMITATION_NOTES[v1_case_id]
        v2_cases.append(rec)

    v2_case_ids = {c["case_id"] for c in v2_cases}
    audit_sample = build_stratified_audit_sample(
        session,
        sample_size=60,
        seed=42,
        output_path=a2_path,
        eligible_case_ids=v2_case_ids,
    )

    manifest = {
        "dataset_version": "part_a_v2",
        "generated_at": datetime.now(UTC).isoformat(),
        "selection_seed": m1.get("selection_seed", 42),
        "v1_manifest_path": "data/bases/part_a_manifest.json",
        "v1_manifest_sha256": v1_manifest_sha256,
        "selected_bases": m1["selected_bases"],
        "excluded_bases": m1.get("excluded_bases", []),
        "cases": v2_cases,
        "excluded_cases": excluded_cases,
        "audit_sample": {
            "path": "data/audit/part_a_v2_audit_sample.json",
            "sampling_seed": 42,
            "actual_sample_size": audit_sample["actual_sample_size"],
        },
        "summary": {
            "total_v1_cases": len(m1["cases"]),
            "accepted_v2_cases": len(v2_cases),
            "excluded_v2_cases": len(excluded_cases),
            "active_bases_in_v2": len(selected_wf_ids),
            "rehydrated_workflows": rehyd["workflows_rehydrated"],
            "synced_scanners": rehyd["scanners_synced"],
            "cases_by_class": cases_by_class,
            "distinct_bases_by_class": {k: len(v) for k, v in bases_by_class.items()},
            "cases_by_operator": cases_by_op,
        },
    }
    m2_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
