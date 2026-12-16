"""Part B metrics, coverage, pairwise Jaccard agreement, and reliability (§8.3)."""

from __future__ import annotations

import statistics
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.db.models import Capability, Execution, Experiment, Finding, Scanner, Variant, Workflow

PART_B_CAPTION = "Native scanner findings. No ground truth. Not a measure of accuracy."
CORE_CLASSES = (
    "injection",
    "excessive_permissions",
    "unpinned_dependencies",
    "privileged_triggers",
    "secrets_exposure",
)


def _quantiles(values: list[int]) -> dict[str, float | int | None]:
    if not values:
        return {
            "n": 0,
            "min": None,
            "p25": None,
            "median": None,
            "p75": None,
            "p95": None,
            "max": None,
            "mean": None,
        }
    s = sorted(values)
    n = len(s)

    def pct(p: float) -> float:
        if n == 1:
            return float(s[0])
        idx = (n - 1) * p
        lo = int(idx)
        hi = min(n - 1, lo + 1)
        frac = idx - lo
        return round(s[lo] + (s[hi] - s[lo]) * frac, 2)

    return {
        "n": n,
        "min": s[0],
        "p25": pct(0.25),
        "median": round(float(statistics.median(s)), 2),
        "p75": pct(0.75),
        "p95": pct(0.95),
        "max": s[-1],
        "mean": round(float(statistics.mean(s)), 2),
    }


def resolve_part_b_experiment_id(
    session: Session,
    *,
    experiment_id: int | None = None,
    dataset_id: str | None = None,
) -> int | None:
    """Resolve explicit or latest eligible Part B benchmark experiment ID."""
    if experiment_id is not None:
        return experiment_id

    bench_q = (
        select(Experiment.id)
        .join(Execution, Execution.experiment_id == Experiment.id)
        .join(Variant, Variant.id == Execution.variant_id)
        .join(Workflow, Workflow.id == Variant.workflow_id)
        .where(
            Experiment.source == "benchmark",
            Experiment.manifest["part"].astext == "B",
            Workflow.part == "B",
            Execution.is_canonical.is_(True),
        )
    )
    if dataset_id is not None:
        bench_q = bench_q.where(Workflow.dataset_id == dataset_id)
    resolved = session.execute(bench_q.order_by(Experiment.id.desc()).limit(1)).scalar_one_or_none()
    if resolved is not None:
        return int(resolved)

    fallback_q = (
        select(Execution.experiment_id)
        .join(Variant, Variant.id == Execution.variant_id)
        .join(Workflow, Workflow.id == Variant.workflow_id)
        .where(
            Workflow.part == "B",
            Execution.is_canonical.is_(True),
        )
    )
    if dataset_id is not None:
        fallback_q = fallback_q.where(Workflow.dataset_id == dataset_id)
    fallback = session.execute(
        fallback_q.order_by(Execution.experiment_id.desc()).limit(1)
    ).scalar_one_or_none()
    return int(fallback) if fallback is not None else None


def compute_part_b_metrics(
    session: Session,
    *,
    experiment_id: int | None = None,
    dataset_id: str | None = None,
) -> dict[str, Any]:
    """Compute permitted Part B metrics strictly from stored DB evidence (§8.3)."""
    resolved_experiment_id = resolve_part_b_experiment_id(
        session, experiment_id=experiment_id, dataset_id=dataset_id
    )

    wf_q = select(Workflow).where(Workflow.part == "B")
    if dataset_id:
        wf_q = wf_q.where(Workflow.dataset_id == dataset_id)
    workflows = session.execute(wf_q).scalars().all()

    unique_valid = [w for w in workflows if w.valid and w.duplicate_of_workflow_id is None]
    duplicates = [w for w in workflows if w.duplicate_of_workflow_id is not None]
    invalid = [w for w in workflows if not w.valid]
    unresolved = [w for w in workflows if w.has_unresolved_local_refs]
    unsupported_wf = [w for w in workflows if (w.categories or {}).get("unsupported_constructs")]

    scanners = session.execute(select(Scanner).order_by(Scanner.name)).scalars().all()
    caps = session.execute(select(Capability)).scalars().all()
    cap_map = {(c.scanner_id, c.weakness_class): c.level for c in caps}

    # Canonical Part B executions scoped to a single resolved experiment
    exec_rows: list[Any] = []
    if resolved_experiment_id is not None:
        ex_q = (
            select(Execution, Variant.workflow_id)
            .join(Variant, Variant.id == Execution.variant_id)
            .join(Workflow, Workflow.id == Variant.workflow_id)
            .where(
                Workflow.part == "B",
                Execution.is_canonical.is_(True),
                Execution.experiment_id == resolved_experiment_id,
            )
        )
        if dataset_id is not None:
            ex_q = ex_q.where(Workflow.dataset_id == dataset_id)
        exec_rows = session.execute(ex_q).all()

    exec_ids = [ex.id for ex, _ in exec_rows]
    findings_by_exec: dict[int, list[Finding]] = {}
    if exec_ids:
        f_rows = (
            session.execute(select(Finding).where(Finding.execution_id.in_(exec_ids)))
            .scalars()
            .all()
        )
        for f in f_rows:
            findings_by_exec.setdefault(f.execution_id, []).append(f)

    # Eligible workflow counts per class
    eligible_wf_by_class: dict[str, set[int]] = {
        cls: {w.id for w in unique_valid if (w.eligibility or {}).get(cls, True)}
        for cls in CORE_CLASSES
    }

    per_scanner: dict[str, Any] = {}
    wf_sets_by_scanner: dict[str, set[int]] = {s.name: set() for s in scanners}
    wf_class_sets_by_scanner: dict[str, set[tuple[int, str]]] = {s.name: set() for s in scanners}

    for sc in scanners:
        sc_execs = [(ex, wf_id) for ex, wf_id in exec_rows if ex.scanner_id == sc.id]
        status_counts = {
            "completed_with_findings": 0,
            "completed_zero_findings": 0,
            "unsupported": 0,
            "skipped": 0,
            "failed": 0,
            "timed_out": 0,
            "incomplete": 0,
        }
        runtimes: list[int] = []
        total_findings = 0
        class_hit_wfs: dict[str, set[int]] = {cls: set() for cls in CORE_CLASSES}

        for ex, wf_id in sc_execs:
            status_counts[ex.status] = status_counts.get(ex.status, 0) + 1
            if ex.status in {"completed_with_findings", "completed_zero_findings"}:
                runtimes.append(int(ex.runtime_ms or 0))
            flist = findings_by_exec.get(ex.id, [])
            total_findings += len(flist)
            if flist:
                wf_sets_by_scanner[sc.name].add(wf_id)
            for f in flist:
                if f.mapped_class in class_hit_wfs:
                    class_hit_wfs[f.mapped_class].add(wf_id)
                    wf_class_sets_by_scanner[sc.name].add((wf_id, f.mapped_class))

        completed_total = (
            status_counts["completed_with_findings"] + status_counts["completed_zero_findings"]
        )
        attempted_total = len(sc_execs)
        coverage_by_class = {}
        for cls in CORE_CLASSES:
            cap_lvl = cap_map.get((sc.id, cls), "no")
            denom = len(eligible_wf_by_class[cls]) if cap_lvl in {"yes", "partial"} else 0
            num = len(class_hit_wfs[cls])
            coverage_by_class[cls] = {
                "capability": cap_lvl,
                "numerator_workflows": num,
                "denominator_workflows": denom,
                "coverage_rate": round(num / denom, 4) if denom > 0 else None,
            }

        per_scanner[sc.name] = {
            "scanner_id": sc.id,
            "version": sc.version,
            "attempted": attempted_total,
            "completed": completed_total,
            "success_rate": round(completed_total / attempted_total, 4)
            if attempted_total > 0
            else None,
            "status_counts": status_counts,
            "finding_count": total_findings,
            "finding_density_per_100_workflows": round((total_findings / completed_total) * 100, 2)
            if completed_total > 0
            else None,
            "density_denominator_workflows": completed_total,
            "runtime_ms": _quantiles(runtimes),
            "coverage_by_class": coverage_by_class,
        }

    # Pairwise Jaccard agreement (workflow-level and (workflow, class)-level)
    pairwise_workflow_jaccard: list[dict[str, Any]] = []
    pairwise_class_jaccard: list[dict[str, Any]] = []
    s_names = [s.name for s in scanners]
    for i, s1 in enumerate(s_names):
        for s2 in s_names[i + 1 :]:
            a_wf, b_wf = wf_sets_by_scanner[s1], wf_sets_by_scanner[s2]
            u_wf = a_wf | b_wf
            i_wf = a_wf & b_wf
            pairwise_workflow_jaccard.append(
                {
                    "scanner_a": s1,
                    "scanner_b": s2,
                    "intersection": len(i_wf),
                    "union": len(u_wf),
                    "jaccard": round(len(i_wf) / len(u_wf), 4) if u_wf else None,
                }
            )

            a_cl, b_cl = wf_class_sets_by_scanner[s1], wf_class_sets_by_scanner[s2]
            u_cl = a_cl | b_cl
            i_cl = a_cl & b_cl
            pairwise_class_jaccard.append(
                {
                    "scanner_a": s1,
                    "scanner_b": s2,
                    "intersection": len(i_cl),
                    "union": len(u_cl),
                    "jaccard": round(len(i_cl) / len(u_cl), 4) if u_cl else None,
                }
            )

    repos = {w.source_repo for w in workflows if w.source_repo}
    orgs = {
        (w.categories or {}).get("source_org")
        or (
            w.source_repo.split("/")[0]
            if w.source_repo and "/" in w.source_repo
            else w.source_repo
        )
        for w in workflows
        if w.source_repo
    }
    return {
        "part": "B",
        "caption": PART_B_CAPTION,
        "experiment_id": resolved_experiment_id,
        "dataset_id": dataset_id,
        "corpus_overview": {
            "total_workflows": len(workflows),
            "eligible_workflows": len(unique_valid),
            "excluded_workflows": len(workflows) - len(unique_valid),
            "unique_workflows": len(unique_valid),
            "duplicate_workflows": len(duplicates),
            "invalid_yaml_workflows": len(invalid),
            "unsupported_workflows": len(unsupported_wf),
            "unresolved_local_refs_workflows": len(unresolved),
            "repository_count": len(repos),
            "organisation_count": len(orgs),
        },
        "scanners": per_scanner,
        "pairwise_workflow_jaccard": pairwise_workflow_jaccard,
        "pairwise_class_jaccard": pairwise_class_jaccard,
    }
