"""Ground-truth record persistence for Phase 2 (§6.5, §26.4)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.orm import Session

from gamut.db.models.workflow import Case, Variant, Workflow
from gamut.mutate.engine import MutationArtifact
from gamut.validate.validators import ValidationReport

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CASES_ROOT = _REPO_ROOT / "data" / "cases"


@dataclass(frozen=True)
class PersistedCaseResult:
    """Identifiers and storage paths for a persisted ground-truth case."""

    workflow_id: int
    case_id: int
    original_variant_id: int
    hardened_variant_id: int
    mutant_variant_id: int
    twin_variant_id: int
    case_dir: Path


def persist_ground_truth_case(
    session: Session,
    *,
    artifact: MutationArtifact,
    report: ValidationReport,
    workflow_id: int | None = None,
    part: str = "A",
    source_repo: str | None = None,
    workflow_path: str | None = None,
    cases_root: Path | None = None,
) -> PersistedCaseResult:
    """Persist Workflow (if needed), Variant (4), and Case rows plus inert case files."""
    if report.review_status == "rejected":
        raise ValueError(f"Cannot persist rejected mutation case: {', '.join(report.reasons)}")

    root = (cases_root or DEFAULT_CASES_ROOT).resolve()
    root.mkdir(parents=True, exist_ok=True)

    if workflow_id is None:
        wf = Workflow(
            part=part,
            source_repo=source_repo,
            path=workflow_path or artifact.expected_file,
            file_hash=artifact.original_hash,
            normalised_hash=artifact.hardened_hash,
            valid=report.valid,
            eligibility={"bundle_eligible": artifact.bundle_check.eligible},
            categories={"weakness_class": artifact.weakness_class},
        )
        session.add(wf)
        session.flush()
        resolved_workflow_id = wf.id
    else:
        resolved_workflow_id = workflow_id

    case_slug = f"wf_{resolved_workflow_id}_{artifact.operator_id}_{artifact.mutant_hash[:12]}"
    case_dir = root / case_slug
    created_dir = not case_dir.exists()
    case_dir.mkdir(parents=True, exist_ok=True)

    orig_path = case_dir / "original.yml"
    hard_path = case_dir / "hardened.yml"
    mut_path = case_dir / "mutant.yml"
    twin_path = case_dir / "twin.yml"

    written_files: list[Path] = []
    for path, content in (
        (orig_path, artifact.original_yaml),
        (hard_path, artifact.hardened_yaml),
        (mut_path, artifact.mutant_yaml),
        (twin_path, artifact.twin_yaml),
    ):
        path.write_text(content, encoding="utf-8")
        written_files.append(path)

    def _cleanup_files(_session: Session) -> None:
        for fpath in written_files:
            fpath.unlink(missing_ok=True)
        if created_dir and case_dir.exists():
            try:
                case_dir.rmdir()
            except OSError:
                pass

    def _disarm(_session: Session) -> None:
        if event.contains(session, "after_rollback", _cleanup_files):
            event.remove(session, "after_rollback", _cleanup_files)

    event.listen(session, "after_rollback", _cleanup_files, once=True)
    event.listen(session, "after_commit", _disarm, once=True)

    bundle_hash = artifact.bundle_check.bundle_hash

    v_orig = Variant(
        workflow_id=resolved_workflow_id,
        kind="original",
        parent_id=None,
        content_hash=artifact.original_hash,
        bundle_hash=bundle_hash,
        storage_path=str(orig_path),
    )
    session.add(v_orig)
    session.flush()

    v_hard = Variant(
        workflow_id=resolved_workflow_id,
        kind="hardened",
        parent_id=v_orig.id,
        content_hash=artifact.hardened_hash,
        bundle_hash=bundle_hash,
        storage_path=str(hard_path),
    )
    session.add(v_hard)
    session.flush()

    v_mut = Variant(
        workflow_id=resolved_workflow_id,
        kind="mutant",
        parent_id=v_hard.id,
        content_hash=artifact.mutant_hash,
        bundle_hash=bundle_hash,
        storage_path=str(mut_path),
    )
    v_twin = Variant(
        workflow_id=resolved_workflow_id,
        kind="twin",
        parent_id=v_hard.id,
        content_hash=artifact.twin_hash,
        bundle_hash=bundle_hash,
        storage_path=str(twin_path),
    )
    session.add_all([v_mut, v_twin])
    session.flush()

    case_row = Case(
        workflow_id=resolved_workflow_id,
        weakness_class=artifact.weakness_class,
        operator_id=artifact.operator_id,
        target_path=artifact.target_path,
        expected_file=artifact.expected_file,
        line_start=artifact.line_start,
        line_end=artifact.line_end,
        region=artifact.region,
        original_value=artifact.original_value,
        mutated_value=artifact.mutated_value,
        explanation=artifact.explanation,
        hardened_variant_id=v_hard.id,
        mutant_variant_id=v_mut.id,
        twin_variant_id=v_twin.id,
        validation=report.to_dict(),
        review_status=report.review_status,
    )
    session.add(case_row)
    session.flush()

    return PersistedCaseResult(
        workflow_id=resolved_workflow_id,
        case_id=case_row.id,
        original_variant_id=v_orig.id,
        hardened_variant_id=v_hard.id,
        mutant_variant_id=v_mut.id,
        twin_variant_id=v_twin.id,
        case_dir=case_dir,
    )
