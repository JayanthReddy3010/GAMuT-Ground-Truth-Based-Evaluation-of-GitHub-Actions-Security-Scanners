"""Database-backed benchmark metrics & case evaluation service (§6.9, §8)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.db.models.execution import Execution, Match
from gamut.db.models.ops import Experiment, part_a_benchmark_predicate
from gamut.db.models.scanner import Capability, Scanner
from gamut.db.models.workflow import Case, Workflow
from gamut.match.models import ALLOWED_TOLERANCES
from gamut.metrics.bootstrap import DEFAULT_BOOTSTRAP_REPLICATES, DEFAULT_BOOTSTRAP_SEED
from gamut.metrics.controls import compute_twin_control_pass
from gamut.metrics.execution import ExecutionObservation, compute_execution_stats
from gamut.metrics.overlap import compute_jaccard_overlap
from gamut.metrics.recall import MatchObservation, compute_class_recall
from gamut.metrics.sensitivity import compare_tolerances


def _load_benchmark_observations(
    session: Session,
    *,
    tolerance: str | None = None,
    scanner_id: int | None = None,
    weakness_class: str | None = None,
    case_ids: Sequence[int] | None = None,
    experiment_id: int | None = None,
) -> list[MatchObservation]:
    """Load strictly Part A / synthetic accepted benchmark Match rows."""
    stmt = (
        select(Match, Case.workflow_id, Case.weakness_class)
        .join(Experiment, Experiment.id == Match.experiment_id)
        .join(Case, Case.id == Match.case_id)
        .join(Workflow, Workflow.id == Case.workflow_id)
        .where(
            part_a_benchmark_predicate(),
            Workflow.part.in_(("A", "synthetic")),
            Case.review_status == "accepted",
        )
    )
    if experiment_id is not None:
        stmt = stmt.where(Match.experiment_id == experiment_id)
    if case_ids is not None:
        stmt = stmt.where(Case.id.in_([int(c) for c in case_ids]))
    if tolerance is not None:
        stmt = stmt.where(Match.tolerance_used == tolerance)
    if scanner_id is not None:
        stmt = stmt.where(Match.scanner_id == scanner_id)
    if weakness_class is not None:
        stmt = stmt.where(Case.weakness_class == weakness_class)

    rows = session.execute(stmt).all()
    return [
        MatchObservation(
            case_id=m.case_id,
            workflow_id=wf_id,
            scanner_id=m.scanner_id,
            weakness_class=wclass,
            tolerance=m.tolerance_used,
            outcome=m.outcome,
        )
        for m, wf_id, wclass in rows
    ]


def compute_benchmark_metrics(
    session: Session,
    *,
    weakness_class: str | None = None,
    scanner_id: int | None = None,
    tolerance: str = "overlap",
    replicates: int = DEFAULT_BOOTSTRAP_REPLICATES,
    seed: int = DEFAULT_BOOTSTRAP_SEED,
    case_ids: Sequence[int] | None = None,
    experiment_id: int | None = None,
) -> dict[str, Any]:
    """Compute Part A benchmark recall, intervals, twin control, overlap, and execution stats."""
    if tolerance not in ALLOWED_TOLERANCES:
        raise ValueError(f"Unsupported tolerance: {tolerance}")

    effective_case_ids: Sequence[int] | None = case_ids
    manifest_scanner_ids: set[int] | None = None
    if experiment_id is not None:
        exp = session.get(Experiment, experiment_id)
        if exp is None:
            raise KeyError(f"Unknown experiment_id: {experiment_id}")
        if exp.source != "benchmark":
            raise ValueError(
                f"Experiment {experiment_id} has source={exp.source!r}; expected 'benchmark'"
            )
        exp_manifest = exp.manifest or {}
        raw_sids = exp_manifest.get("scanner_ids")
        if raw_sids is not None:
            manifest_scanner_ids = {int(s) for s in raw_sids}
        raw_cids = exp_manifest.get("case_ids")
        if raw_cids is not None:
            manifest_cids = {int(c) for c in raw_cids}
            if effective_case_ids is not None:
                effective_case_ids = [int(c) for c in effective_case_ids if int(c) in manifest_cids]
            else:
                effective_case_ids = sorted(manifest_cids)

    all_obs = _load_benchmark_observations(
        session,
        scanner_id=scanner_id,
        weakness_class=weakness_class,
        case_ids=effective_case_ids,
        experiment_id=experiment_id,
    )

    all_scanners = session.scalars(select(Scanner).order_by(Scanner.id.asc())).all()
    if manifest_scanner_ids is not None:
        scanners = [s for s in all_scanners if s.id in manifest_scanner_ids]
        unexecuted_scanners = [
            {"scanner_id": s.id, "scanner_name": s.name, "status": "not_run"}
            for s in all_scanners
            if s.id not in manifest_scanner_ids
        ]
    else:
        scanners = list(all_scanners)
        unexecuted_scanners = []
    if scanner_id is not None:
        scanners = [s for s in scanners if s.id == scanner_id]

    classes = (
        [weakness_class]
        if weakness_class is not None
        else sorted({o.weakness_class for o in all_obs})
    )

    recall_rows: list[dict[str, Any]] = []
    twin_rows: list[dict[str, Any]] = []
    sensitivity_rows: list[dict[str, Any]] = []

    for sc in scanners:
        for cls in classes:
            cap = session.get(Capability, (sc.id, cls))
            evaluable = cap is not None and cap.level in ("yes", "partial")
            rec = compute_class_recall(
                all_obs,
                scanner_id=sc.id,
                weakness_class=cls,
                tolerance=tolerance,
                evaluable=evaluable,
                replicates=replicates,
                seed=seed,
            )
            twin = compute_twin_control_pass(
                all_obs,
                scanner_id=sc.id,
                weakness_class=cls,
                tolerance=tolerance,
            )
            recall_rows.append({"scanner_name": sc.name, **asdict(rec)})
            twin_rows.append({"scanner_name": sc.name, **asdict(twin)})
            sens = compare_tolerances(
                all_obs,
                scanner_id=sc.id,
                weakness_class=cls,
                evaluable=evaluable,
                replicates=replicates,
                seed=seed,
            )
            sensitivity_rows.append(
                {
                    "scanner_id": sc.id,
                    "scanner_name": sc.name,
                    "weakness_class": cls,
                    "tolerances": [asdict(e) for e in sens],
                }
            )

    jaccard_rows: list[dict[str, Any]] = []
    for i in range(len(scanners)):
        for j in range(i + 1, len(scanners)):
            for cls in classes:
                ov = compute_jaccard_overlap(
                    all_obs,
                    scanner_a_id=scanners[i].id,
                    scanner_b_id=scanners[j].id,
                    weakness_class=cls,
                    tolerance=tolerance,
                )
                jaccard_rows.append(asdict(ov))

    # Execution stats strictly for Part A benchmark experiments (scoped to case_ids if provided)
    exec_stmt = (
        select(Execution.status, Execution.runtime_ms)
        .join(Experiment, Experiment.id == Execution.experiment_id)
        .where(part_a_benchmark_predicate(), Execution.is_canonical.is_(True))
    )
    if effective_case_ids is not None:
        scoped_cases = session.scalars(
            select(Case).where(
                Case.id.in_([int(c) for c in effective_case_ids]),
                Case.review_status == "accepted",
            )
        ).all()
        allowed_vids: set[int] = set()
        for sc_case in scoped_cases:
            for vid in (
                sc_case.hardened_variant_id,
                sc_case.mutant_variant_id,
                sc_case.twin_variant_id,
            ):
                if vid is not None:
                    allowed_vids.add(int(vid))
        exec_stmt = exec_stmt.where(Execution.variant_id.in_(allowed_vids or {-1}))
    if experiment_id is not None:
        exec_stmt = exec_stmt.where(Execution.experiment_id == experiment_id)
    if scanner_id is not None:
        exec_stmt = exec_stmt.where(Execution.scanner_id == scanner_id)
    exec_rows = [
        ExecutionObservation(status=st, runtime_ms=rt)
        for st, rt in session.execute(exec_stmt).all()
    ]
    exec_stats = compute_execution_stats(exec_rows)

    return {
        "part": "A",
        "experiment_id": experiment_id,
        "included_scanner_ids": [s.id for s in scanners],
        "unexecuted_scanners": unexecuted_scanners,
        "tolerance": tolerance,
        "bootstrap_config": {"replicates": replicates, "seed": seed},
        "recall": recall_rows,
        "twin_control": twin_rows,
        "jaccard_overlap": jaccard_rows,
        "sensitivity": sensitivity_rows,
        "execution": asdict(exec_stats),
    }


def get_case_evaluation(
    session: Session,
    *,
    case_id: int,
    scanner_id: int | None = None,
    tolerance: str = "overlap",
) -> dict[str, Any]:
    """Return traceable evaluation inputs and persisted match outcomes for one case."""
    if tolerance not in ALLOWED_TOLERANCES:
        raise ValueError(f"Unsupported tolerance: {tolerance}")

    case = session.get(Case, case_id)
    if case is None:
        raise KeyError(f"Case {case_id} not found")

    stmt = select(Match).where(Match.case_id == case_id, Match.tolerance_used == tolerance)
    if scanner_id is not None:
        stmt = stmt.where(Match.scanner_id == scanner_id)
    matches = session.scalars(stmt.order_by(Match.scanner_id.asc())).all()

    enriched_matches: list[dict[str, Any]] = []
    for m in matches:
        cap = session.get(Capability, (m.scanner_id, case.weakness_class))
        cap_level = cap.level if cap is not None else None
        ex_m = session.get(Execution, m.mutant_execution_id) if m.mutant_execution_id else None
        ex_h = session.get(Execution, m.hardened_execution_id) if m.hardened_execution_id else None
        ex_t = session.get(Execution, m.twin_execution_id) if m.twin_execution_id else None
        enriched_matches.append(
            {
                "id": m.id,
                "experiment_id": m.experiment_id,
                "scanner_id": m.scanner_id,
                "capability_level": cap_level,
                "evaluable": cap_level in ("yes", "partial"),
                "outcome": m.outcome,
                "tolerance_used": m.tolerance_used,
                "mutant_execution_id": m.mutant_execution_id,
                "mutant_status": ex_m.status if ex_m else None,
                "hardened_execution_id": m.hardened_execution_id,
                "hardened_status": ex_h.status if ex_h else None,
                "twin_execution_id": m.twin_execution_id,
                "twin_status": ex_t.status if ex_t else None,
                "matched_finding_id": m.matched_finding_id,
                "hardened_matching_finding_id": m.hardened_matching_finding_id,
                "twin_matching_finding_id": m.twin_matching_finding_id,
            }
        )

    return {
        "case_id": case.id,
        "workflow_id": case.workflow_id,
        "weakness_class": case.weakness_class,
        "operator_id": case.operator_id,
        "expected_file": case.expected_file,
        "line_start": case.line_start,
        "line_end": case.line_end,
        "review_status": case.review_status,
        "tolerance": tolerance,
        "matches": enriched_matches,
    }
