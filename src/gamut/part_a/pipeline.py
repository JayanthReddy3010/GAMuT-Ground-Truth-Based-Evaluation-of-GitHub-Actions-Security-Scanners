"""Idempotent Phase 5 Part A dataset generation, validation, and DB persistence."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.db.models.workflow import Case, Workflow
from gamut.mutate.engine import MutationArtifact, generate_mutation
from gamut.mutate.ground_truth import DEFAULT_CASES_ROOT, persist_ground_truth_case
from gamut.mutate.registry import OPERATORS, discover_targets
from gamut.part_a.selection import SelectionResult
from gamut.validate.validators import ValidationReport, validate_mutation_artifact

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MANIFEST_PATH = _REPO_ROOT / "data" / "bases" / "part_a_manifest.json"

# Operator priority order favors underrepresented classes first when capping per base.
OPERATOR_PRIORITY: tuple[str, ...] = (
    "T1",
    "T2",
    "U3",
    "I2",
    "I1",
    "I3",
    "U1",
    "U2",
    "S2",
    "S1",
    "S3",
    "P1",
    "P2",
    "P3",
)

INERT_CASES_README = """# GAMuT Inert Test Cases (`data/cases/`)

> **WARNING — INERT TEST DATA ONLY**
>
> Files in this directory are generated benchmark inputs (hardened bases,
> mutated workflows, and safe twins) for static security scanner evaluation.
> They MUST NEVER be copied into `.github/workflows/` of any active repository
> or executed by a GitHub Actions runner.
"""


@dataclass(frozen=True)
class PartAPipelineSummary:
    """Summary of persisted Part A bases and generated/validated cases."""

    manifest_path: Path
    total_bases: int
    real_bases: int
    synthetic_bases: int
    excluded_bases: int
    duplicate_count: int
    total_cases: int
    accepted_cases: int
    needs_review_cases: int
    rejected_cases: int
    cases_by_class: dict[str, int]
    distinct_bases_by_class: dict[str, int]
    cases_by_operator: dict[str, int]


def _ensure_inert_readme(cases_root: Path) -> None:
    cases_root.mkdir(parents=True, exist_ok=True)
    readme = cases_root / "README.md"
    if not readme.exists():
        readme.write_text(INERT_CASES_README, encoding="utf-8")


def _get_or_create_workflow(
    session: Session,
    *,
    part: str,
    source_repo: str,
    workflow_path: str,
    file_hash: str,
    normalised_hash: str,
    archetype: str,
    provenance_dict: dict[str, Any],
) -> Workflow:
    existing = session.scalars(
        select(Workflow).where(
            Workflow.part == part,
            Workflow.file_hash == file_hash,
        )
    ).first()
    if existing is not None:
        return existing

    wf = Workflow(
        part=part,
        source_repo=source_repo,
        path=workflow_path,
        file_hash=file_hash,
        normalised_hash=normalised_hash,
        valid=True,
        eligibility={"bundle_eligible": True, "archetype": archetype},
        categories={"archetype": archetype, "provenance": provenance_dict},
    )
    session.add(wf)
    session.flush()
    return wf


def run_part_a_generation(
    session: Session,
    selection: SelectionResult,
    *,
    max_cases_per_base: int = 5,
    cases_root: Path | None = None,
    manifest_path: Path | None = None,
) -> PartAPipelineSummary:
    """Generate, validate, and idempotently persist Part A cases and manifest."""
    resolved_cases_root = (cases_root or DEFAULT_CASES_ROOT).resolve()
    resolved_manifest = (manifest_path or DEFAULT_MANIFEST_PATH).resolve()
    _ensure_inert_readme(resolved_cases_root)
    resolved_manifest.parent.mkdir(parents=True, exist_ok=True)

    case_records: list[dict[str, Any]] = []
    rejected_records: list[dict[str, Any]] = []
    cases_by_class: dict[str, int] = {}
    bases_by_class: dict[str, set[int]] = {}
    cases_by_op: dict[str, int] = {}
    accepted_count = 0
    needs_review_count = 0
    rejected_count = 0

    for sb in selection.selected:
        prov = sb.provenance
        wf = _get_or_create_workflow(
            session,
            part=prov.part,
            source_repo=prov.source_repo,
            workflow_path=prov.workflow_path,
            file_hash=prov.original_hash,
            normalised_hash=prov.normalised_hash,
            archetype=prov.archetype,
            provenance_dict=prov.to_dict(),
        )

        # Avoid duplicate cases if re-run on an existing workflow
        existing_cases = list(
            session.scalars(select(Case).where(Case.workflow_id == wf.id)).all()
        )
        existing_by_key = {(c.operator_id, c.target_path): c for c in existing_cases}

        generated_for_base = 0
        # Enforce at most 1 case per operator per base for clean clustering
        for op_id in OPERATOR_PRIORITY:
            if generated_for_base >= max_cases_per_base:
                break
            op_spec = OPERATORS[op_id]
            try:
                targets = discover_targets(sb.yaml_content, op_id)
            except Exception:
                continue
            if not targets:
                continue
            target = targets[0]

            if (op_id, target.target_path) in existing_by_key:
                case_obj = existing_by_key[(op_id, target.target_path)]
                if case_obj.review_status == "pending":
                    val = case_obj.validation or {}
                    if val.get("valid") is True:
                        case_obj.review_status = "accepted"
                        session.flush()
                if case_obj.review_status == "accepted":
                    accepted_count += 1
                    cases_by_class[case_obj.weakness_class] = (
                        cases_by_class.get(case_obj.weakness_class, 0) + 1
                    )
                    bases_by_class.setdefault(case_obj.weakness_class, set()).add(wf.id)
                    cases_by_op[case_obj.operator_id] = (
                        cases_by_op.get(case_obj.operator_id, 0) + 1
                    )
                elif case_obj.review_status == "needs_review":
                    needs_review_count += 1
                generated_for_base += 1
                case_records.append(
                    {
                        "case_id": case_obj.id,
                        "workflow_id": wf.id,
                        "source_repo": prov.source_repo,
                        "operator_id": op_id,
                        "weakness_class": op_spec.weakness_class,
                        "target_path": target.target_path,
                        "review_status": case_obj.review_status,
                        "reused": True,
                    }
                )
                continue

            try:
                artifact: MutationArtifact = generate_mutation(
                    workflow_yaml=sb.yaml_content,
                    operator_id=op_id,
                    target_path=target.target_path,
                    expected_file=prov.workflow_path,
                )
                report: ValidationReport = validate_mutation_artifact(artifact)
            except Exception as exc:
                rejected_count += 1
                rejected_records.append(
                    {
                        "workflow_id": wf.id,
                        "source_repo": prov.source_repo,
                        "operator_id": op_id,
                        "target_path": target.target_path,
                        "reason": f"generation_exception:{type(exc).__name__}:{exc}",
                    }
                )
                continue

            if report.review_status == "rejected":
                rejected_count += 1
                rejected_records.append(
                    {
                        "workflow_id": wf.id,
                        "source_repo": prov.source_repo,
                        "operator_id": op_id,
                        "target_path": target.target_path,
                        "reasons": list(report.reasons),
                    }
                )
                continue

            persisted = persist_ground_truth_case(
                session,
                artifact=artifact,
                report=report,
                workflow_id=wf.id,
                part=prov.part,
                source_repo=prov.source_repo,
                workflow_path=prov.workflow_path,
                cases_root=resolved_cases_root,
            )
            case_row = session.get(Case, persisted.case_id)
            assert case_row is not None
            if report.valid and case_row.review_status == "pending":
                case_row.review_status = "accepted"
                session.flush()

            if case_row.review_status == "accepted":
                accepted_count += 1
                cases_by_class[op_spec.weakness_class] = (
                    cases_by_class.get(op_spec.weakness_class, 0) + 1
                )
                bases_by_class.setdefault(op_spec.weakness_class, set()).add(wf.id)
                cases_by_op[op_id] = cases_by_op.get(op_id, 0) + 1
            elif case_row.review_status == "needs_review":
                needs_review_count += 1

            generated_for_base += 1
            case_records.append(
                {
                    "case_id": case_row.id,
                    "workflow_id": wf.id,
                    "source_repo": prov.source_repo,
                    "commit_sha": prov.commit_sha,
                    "spdx_license": prov.spdx_license,
                    "operator_id": op_id,
                    "weakness_class": op_spec.weakness_class,
                    "target_path": target.target_path,
                    "expected_file": artifact.expected_file,
                    "line_start": artifact.line_start,
                    "line_end": artifact.line_end,
                    "original_hash": artifact.original_hash,
                    "hardened_hash": artifact.hardened_hash,
                    "mutant_hash": artifact.mutant_hash,
                    "twin_hash": artifact.twin_hash,
                    "review_status": case_row.review_status,
                    "reused": False,
                }
            )

    real_bases = sum(1 for sb in selection.selected if sb.provenance.part == "A")
    syn_bases = sum(1 for sb in selection.selected if sb.provenance.part == "synthetic")
    distinct_bases_by_class = {k: len(v) for k, v in bases_by_class.items()}

    manifest = {
        "dataset_version": "part_a_v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "selection_seed": selection.seed,
        "summary": {
            "total_bases": len(selection.selected),
            "real_bases": real_bases,
            "synthetic_bases": syn_bases,
            "excluded_bases": len(selection.excluded),
            "duplicate_count": selection.duplicate_count,
            "accepted_cases": accepted_count,
            "needs_review_cases": needs_review_count,
            "rejected_cases": rejected_count,
            "cases_by_class": cases_by_class,
            "distinct_bases_by_class": distinct_bases_by_class,
            "cases_by_operator": cases_by_op,
            "archetype_counts": selection.archetype_counts,
            "license_counts": selection.license_counts,
        },
        "selected_bases": [sb.provenance.to_dict() for sb in selection.selected],
        "excluded_bases": [ex.to_dict() for ex in selection.excluded],
        "cases": case_records,
        "rejected_case_attempts": rejected_records,
    }
    resolved_manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return PartAPipelineSummary(
        manifest_path=resolved_manifest,
        total_bases=len(selection.selected),
        real_bases=real_bases,
        synthetic_bases=syn_bases,
        excluded_bases=len(selection.excluded),
        duplicate_count=selection.duplicate_count,
        total_cases=accepted_count + needs_review_count,
        accepted_cases=accepted_count,
        needs_review_cases=needs_review_count,
        rejected_cases=rejected_count,
        cases_by_class=cases_by_class,
        distinct_bases_by_class=distinct_bases_by_class,
        cases_by_operator=cases_by_op,
    )
