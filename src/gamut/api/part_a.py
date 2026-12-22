"""Phase 6 Part A Master-Detail, Guide Summary, and Export API (§15, §23)."""

from __future__ import annotations

import csv
import difflib
import hashlib
import io
import json
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from gamut.api.deps import get_db
from gamut.db.models import (
    Audit,
    Case,
    Execution,
    Experiment,
    Finding,
    Match,
    Scanner,
    Variant,
    Workflow,
)
from gamut.db.models.ops import part_a_benchmark_predicate
from gamut.match.models import ALLOWED_TOLERANCES
from gamut.metrics.service import compute_benchmark_metrics, get_case_evaluation

router = APIRouter(prefix="/api/v1/part-a", tags=["part_a"])

DetailTab = Literal["diff", "ground_truth", "validation", "scanners", "evaluation"]


class PartAWorkflowItem(BaseModel):
    id: int
    source_repo: str | None
    path: str | None
    archetype: str | None
    source_kind: str
    licence: str | None
    case_count: int
    classes: list[str]


class PartAWorkflowListResponse(BaseModel):
    page: int
    page_size: int
    total: int
    items: list[PartAWorkflowItem]


class PartACaseSummary(BaseModel):
    case_id: int
    weakness_class: str
    operator_id: str
    review_status: str
    target_path: str
    expected_file: str
    line_start: int
    line_end: int
    region: str | None


class PartAWorkflowCasesResponse(BaseModel):
    workflow: PartAWorkflowItem
    cases: list[PartACaseSummary]


def _read_variant_text(session: Session, variant_id: int) -> str:
    from gamut.config import resolve_storage_path

    var = session.get(Variant, variant_id)
    if var is None or not var.storage_path:
        return ""
    p = resolve_storage_path(var.storage_path)
    if not p.is_file():
        return ""
    return p.read_text(encoding="utf-8", errors="replace")


def _unified_diff(a_text: str, b_text: str, fromfile: str, tofile: str) -> str:
    return "".join(
        difflib.unified_diff(
            a_text.splitlines(keepends=True),
            b_text.splitlines(keepends=True),
            fromfile=fromfile,
            tofile=tofile,
        )
    )


@router.get("/workflows", response_model=PartAWorkflowListResponse)
def list_part_a_workflows(
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    search: str | None = None,
    weakness_class: str | None = Query(default=None, alias="class"),
    archetype: str | None = None,
    source: Literal["real", "synthetic"] | None = None,
) -> PartAWorkflowListResponse:
    """Level 1 — Server-side paginated Part A workflow list with search & filters (§15)."""
    q = select(Workflow).where(Workflow.part.in_(["A", "synthetic"])).order_by(Workflow.id)
    if search:
        like = f"%{search.strip()}%"
        q = q.where(Workflow.source_repo.ilike(like) | Workflow.path.ilike(like))
    if archetype:
        q = q.where(Workflow.archetype == archetype.strip())
    if source == "synthetic":
        q = q.where(Workflow.source_repo == "gamut/synthetic")
    elif source == "real":
        q = q.where(Workflow.source_repo != "gamut/synthetic")

    wfs = db.scalars(q).all()
    wf_ids = [w.id for w in wfs]
    cases_by_wf: dict[int, list[Case]] = {}
    if wf_ids:
        c_rows = db.scalars(
            select(Case).where(Case.workflow_id.in_(wf_ids), Case.review_status == "accepted")
        ).all()
        for c in c_rows:
            cases_by_wf.setdefault(c.workflow_id, []).append(c)

    items: list[PartAWorkflowItem] = []
    for w in wfs:
        w_cases = cases_by_wf.get(w.id, [])
        if not w_cases:
            continue
        classes = sorted({c.weakness_class for c in w_cases})
        if weakness_class and weakness_class not in classes:
            continue
        items.append(
            PartAWorkflowItem(
                id=w.id,
                source_repo=w.source_repo,
                path=w.path,
                archetype=w.archetype,
                source_kind="synthetic" if w.source_repo == "gamut/synthetic" else "real",
                licence=w.licence,
                case_count=len(w_cases),
                classes=classes,
            )
        )

    total = len(items)
    start = (page - 1) * page_size
    return PartAWorkflowListResponse(
        page=page,
        page_size=page_size,
        total=total,
        items=items[start : start + page_size],
    )


@router.get("/workflows/{workflow_id}/cases", response_model=PartAWorkflowCasesResponse)
def get_part_a_workflow_cases(
    workflow_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> PartAWorkflowCasesResponse:
    """Level 2 — Cases for a selected Part A workflow (no YAML returned at this level)."""
    wf = db.get(Workflow, workflow_id)
    if wf is None or wf.part not in {"A", "synthetic"}:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "workflow_not_found",
                "message": f"Part A workflow {workflow_id} not found",
            },
        )
    cases = db.scalars(
        select(Case)
        .where(Case.workflow_id == workflow_id, Case.review_status == "accepted")
        .order_by(Case.id)
    ).all()
    classes = sorted({c.weakness_class for c in cases})
    return PartAWorkflowCasesResponse(
        workflow=PartAWorkflowItem(
            id=wf.id,
            source_repo=wf.source_repo,
            path=wf.path,
            archetype=wf.archetype,
            source_kind="synthetic" if wf.source_repo == "gamut/synthetic" else "real",
            licence=wf.licence,
            case_count=len(cases),
            classes=classes,
        ),
        cases=[
            PartACaseSummary(
                case_id=c.id,
                weakness_class=c.weakness_class,
                operator_id=c.operator_id,
                review_status=c.review_status,
                target_path=c.target_path,
                expected_file=c.expected_file,
                line_start=c.line_start,
                line_end=c.line_end,
                region=c.region,
            )
            for c in cases
        ],
    )


@router.get("/cases/{case_id}/detail")
def get_part_a_case_detail(
    case_id: int,
    db: Annotated[Session, Depends(get_db)],
    tab: DetailTab = Query(default="diff"),
    tolerance: str = Query(default="overlap"),
) -> dict[str, Any]:
    """Level 3 — On-demand tab payload for a selected Part A case (§15)."""
    if tolerance not in ALLOWED_TOLERANCES:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_tolerance", "message": f"Invalid tolerance: {tolerance}"},
        )
    case = db.get(Case, case_id)
    if case is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "case_not_found", "message": f"Case {case_id} not found"},
        )

    if tab == "diff":
        orig_var = db.scalars(
            select(Variant).where(
                Variant.workflow_id == case.workflow_id, Variant.kind == "original"
            )
        ).first()
        orig_txt = _read_variant_text(db, orig_var.id) if orig_var else ""
        hard_txt = _read_variant_text(db, case.hardened_variant_id)
        mut_txt = _read_variant_text(db, case.mutant_variant_id)
        twin_txt = _read_variant_text(db, case.twin_variant_id)
        return {
            "case_id": case.id,
            "tab": tab,
            "original": orig_txt,
            "hardened": hard_txt,
            "mutant": mut_txt,
            "twin": twin_txt,
            "diff_original_to_hardened": _unified_diff(
                orig_txt, hard_txt, "original.yml", "hardened.yml"
            ),
            "diff_hardened_to_mutant": _unified_diff(
                hard_txt, mut_txt, "hardened.yml", "mutant.yml"
            ),
            "diff_mutant_to_twin": _unified_diff(mut_txt, twin_txt, "mutant.yml", "twin.yml"),
        }

    if tab == "ground_truth":
        return {
            "case_id": case.id,
            "tab": tab,
            "workflow_id": case.workflow_id,
            "weakness_class": case.weakness_class,
            "operator_id": case.operator_id,
            "target_path": case.target_path,
            "expected_file": case.expected_file,
            "line_start": case.line_start,
            "line_end": case.line_end,
            "region": case.region,
            "original_value": case.original_value,
            "mutated_value": case.mutated_value,
            "explanation": case.explanation,
            "review_status": case.review_status,
        }

    if tab == "validation":
        return {
            "case_id": case.id,
            "tab": tab,
            "validation": case.validation,
        }

    ev = get_case_evaluation(db, case_id=case.id, tolerance=tolerance)
    scanners = {s.id: s for s in db.scalars(select(Scanner)).all()}
    exec_ids = [
        m["mutant_execution_id"] for m in ev["matches"] if m.get("mutant_execution_id") is not None
    ]
    execs_by_id: dict[int, Execution] = {}
    if exec_ids:
        for ex in db.scalars(select(Execution).where(Execution.id.in_(exec_ids))).all():
            execs_by_id[ex.id] = ex

    enriched = []
    for m in ev["matches"]:
        sc = scanners.get(m["scanner_id"])
        ex = execs_by_id.get(m["mutant_execution_id"]) if m.get("mutant_execution_id") else None
        enriched.append(
            {
                **m,
                "scanner_name": sc.name if sc else f"scanner_{m['scanner_id']}",
                "scanner_version": sc.version if sc else None,
                "mutant_runtime_ms": ex.runtime_ms if ex else None,
                "mutant_raw_output_hash": ex.raw_output_hash if ex else None,
            }
        )

    if tab == "scanners":
        return {"case_id": case.id, "tab": tab, "tolerance": tolerance, "scanners": enriched}

    # tab == "evaluation"
    step_range = (case.validation or {}).get("step_range")
    return {
        "case_id": case.id,
        "tab": tab,
        "tolerance": tolerance,
        "formulas": {
            "matching_rule_6_8": "mapped_class == case.weakness_class AND normalized_file == case.expected_file AND line_ranges_overlap(finding, effective_range(case, tolerance))",
            "differential_twin_control_6_9": "correct_detection <=> mutant_matched AND NOT hardened_matched AND NOT twin_matched; spurious_on_twin <=> twin_matched",
        },
        "case_inputs": {
            "weakness_class": case.weakness_class,
            "expected_file": case.expected_file,
            "line_start": case.line_start,
            "line_end": case.line_end,
            "step_range": step_range,
        },
        "scanner_outcomes": enriched,
    }


@router.get("/guide-summary")
def get_part_a_guide_summary(db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """Return real stored experiment metadata and example case ID for the Guide tab (§15)."""
    exp = db.scalars(
        select(Experiment).where(part_a_benchmark_predicate()).order_by(Experiment.id.desc())
    ).first()
    wf_count = len(
        db.scalars(select(Workflow.id).where(Workflow.part.in_(["A", "synthetic"]))).all()
    )
    case_ids = db.scalars(
        select(Case.id).where(Case.review_status == "accepted").order_by(Case.id)
    ).all()
    scanners = db.scalars(select(Scanner).order_by(Scanner.name)).all()
    example_case_id = 49 if 49 in case_ids else (case_ids[0] if case_ids else None)
    return {
        "experiment": {
            "id": exp.id,
            "source": exp.source,
            "manifest_hash": exp.manifest_hash,
            "created_at": exp.created_at.isoformat(),
        }
        if exp
        else None,
        "workflow_count": wf_count,
        "accepted_case_count": len(case_ids),
        "scanner_versions": [
            {"name": s.name, "version": s.version, "image_digest": s.image_digest} for s in scanners
        ],
        "example_case_id": example_case_id,
    }


@router.get("/exports/json")
def export_part_a_json(
    db: Annotated[Session, Depends(get_db)],
    experiment_id: int | None = Query(default=None, ge=1),
    tolerance: str = Query(default="overlap"),
) -> JSONResponse:
    """Export Part A benchmark metrics as JSON (§15)."""
    exp = (
        db.get(Experiment, experiment_id)
        if experiment_id is not None
        else db.scalars(
            select(Experiment)
            .where(part_a_benchmark_predicate())
            .order_by(Experiment.id.desc())
        ).first()
    )
    if exp is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "experiment_not_found", "message": "No benchmark experiment found"},
        )
    metrics = compute_benchmark_metrics(
        db, experiment_id=exp.id, tolerance=tolerance, replicates=200
    )
    return JSONResponse(
        content=metrics,
        headers={
            "Content-Disposition": f'attachment; filename="part_a_exp_{exp.id}_{tolerance}.json"'
        },
    )


@router.get("/exports/csv")
def export_part_a_csv(
    db: Annotated[Session, Depends(get_db)],
    experiment_id: int | None = Query(default=None, ge=1),
    tolerance: str = Query(default="overlap"),
) -> StreamingResponse:
    """Export Part A per-scanner & per-class recall table as CSV (§15)."""
    exp = (
        db.get(Experiment, experiment_id)
        if experiment_id is not None
        else db.scalars(
            select(Experiment)
            .where(part_a_benchmark_predicate())
            .order_by(Experiment.id.desc())
        ).first()
    )
    if exp is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "experiment_not_found", "message": "No benchmark experiment found"},
        )
    metrics = compute_benchmark_metrics(
        db, experiment_id=exp.id, tolerance=tolerance, replicates=200
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "experiment_id",
            "tolerance",
            "scanner",
            "weakness_class",
            "evaluable",
            "tp",
            "fn",
            "denominator",
            "recall",
            "wilson_lower",
            "wilson_upper",
            "excluded_unsupported",
        ]
    )
    for row in metrics["recall"]:
        w = row["wilson_95"]
        writer.writerow(
            [
                exp.id,
                tolerance,
                row["scanner_name"],
                row["weakness_class"],
                row["evaluable"],
                row["tp"],
                row["fn"],
                row["denominator"],
                row["recall"],
                w["lower"],
                w["upper"],
                row["excluded_unsupported"],
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="part_a_exp_{exp.id}_{tolerance}.csv"'
        },
    )


_REPO_ROOT = Path(__file__).resolve().parents[3]


def _read_json_if_exists(rel_path: str) -> tuple[dict[str, Any] | None, str | None]:
    p = _REPO_ROOT / rel_path
    if not p.is_file():
        return None, None
    raw = p.read_bytes()
    return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest()


def _file_sha256(rel_path: str) -> str | None:
    p = _REPO_ROOT / rel_path
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


@router.get("/findings/{finding_id}")
def get_part_a_finding_detail(
    finding_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Return stored Finding and parent Execution provenance for raw-evidence modal."""
    finding = db.get(Finding, finding_id)
    if finding is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "finding_not_found", "message": f"Finding {finding_id} not found"},
        )
    ex = db.get(Execution, finding.execution_id)
    sc = db.get(Scanner, finding.scanner_id)
    return {
        "finding": {
            "id": finding.id,
            "execution_id": finding.execution_id,
            "scanner_id": finding.scanner_id,
            "scanner_name": sc.name if sc else None,
            "scanner_version": sc.version if sc else None,
            "rule_id": finding.rule_id,
            "mapped_class": finding.mapped_class,
            "file": finding.file,
            "line_start": finding.line_start,
            "line_end": finding.line_end,
            "severity": finding.severity,
            "message": finding.message,
            "raw": finding.raw,
        },
        "execution": {
            "id": ex.id,
            "experiment_id": ex.experiment_id,
            "status": ex.status,
            "exit_code": ex.exit_code,
            "runtime_ms": ex.runtime_ms,
            "input_hash": ex.input_hash,
            "config_hash": ex.config_hash,
            "raw_output_hash": ex.raw_output_hash,
        }
        if ex
        else None,
    }


@router.get("/audit-quality")
def get_part_a_audit_quality(db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """Return Audit & Data Quality evidence across v1, v2, validation, AI review, and G."""
    v1_man, v1_man_sha = _read_json_if_exists("data/bases/part_a_manifest.json")
    v2_man, v2_man_sha = _read_json_if_exists("data/bases/part_a_v2_manifest.json")
    v2_val, v2_val_sha = _read_json_if_exists("results/phase5_v2_validation_report.json")
    ai_sum, ai_sum_sha = _read_json_if_exists("results/phase5_v2_ai_review_summary.json")
    g_dec, g_dec_sha = _read_json_if_exists("results/phase5_single_author_review_decisions.json")

    audit_db_rows = int(db.scalar(select(func.count(Audit.id))) or 0)
    db_cases = int(db.scalar(select(func.count(Case.id))) or 0)
    db_wfs = int(
        db.scalar(select(func.count(Workflow.id)).where(Workflow.part.in_(["A", "synthetic"]))) or 0
    )

    return {
        "v1_dataset": {
            "manifest_sha256": v1_man_sha,
            "summary": v1_man.get("summary") if v1_man else None,
            "db_history_status": "lost_in_earlier_incident_disk_artifacts_preserved",
        },
        "v2_dataset": {
            "manifest_sha256": v2_man_sha,
            "summary": v2_man.get("summary") if v2_man else None,
            "excluded_cases": v2_man.get("excluded_cases", []) if v2_man else [],
            "db_workflows": db_wfs,
            "db_cases": db_cases,
        },
        "validation": {
            "report_sha256": v2_val_sha,
            "overall_status": v2_val.get("overall_status") if v2_val else None,
            "total_accepted_cases": v2_val.get("total_accepted_cases") if v2_val else None,
            "total_excluded_cases": v2_val.get("total_excluded_cases") if v2_val else None,
            "categories": v2_val.get("validation_categories") if v2_val else [],
        },
        "ai_advisory_review": {
            "summary_sha256": ai_sum_sha,
            "acceptance_decision": ai_sum.get("acceptance_decision") if ai_sum else None,
            "reconciliation": ai_sum.get("reconciliation") if ai_sum else None,
            "reviewers": ai_sum.get("reviewers") if ai_sum else None,
        },
        "human_review": {
            "decisions_sha256": g_dec_sha,
            "audit_table_rows": audit_db_rows,
            "two_independent_human_reviewers_established": False,
            "cohens_kappa_established": False,
            "total_cases_examined": g_dec.get("total_cases_examined") if g_dec else 0,
            "aggregate_counts": g_dec.get("aggregate_counts") if g_dec else None,
            "mandatory_deviation_disclosure": g_dec.get("mandatory_deviation_disclosure")
            if g_dec
            else None,
        },
    }


@router.get("/v1-vs-v2")
def get_part_a_v1_vs_v2(
    tolerance: str = Query(default="overlap"),
) -> dict[str, Any]:
    """Compare preserved v1 disk metrics against v2 E and E.2 metrics without altering v1."""
    if tolerance not in ALLOWED_TOLERANCES:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_tolerance", "message": f"Invalid tolerance: {tolerance}"},
        )

    v1_base, v1_base_sha = _read_json_if_exists("results/part_a_metrics.json")
    v1_corr, v1_corr_sha = _read_json_if_exists("results/part_a_metrics_corrected.json")
    v2_e, v2_e_sha = _read_json_if_exists("results/part_a_v2_metrics.json")
    v2_e2, v2_e2_sha = _read_json_if_exists("results/part_a_v2_metrics_e2.json")

    def _extract_tol_rows(doc: dict[str, Any] | None, tol: str) -> dict[str, Any]:
        if not doc:
            return {"recall": [], "twin_control": []}
        # Handle metrics_by_tolerance, by_tolerance, tolerances, or direct metrics dict
        sub = (
            doc.get("metrics_by_tolerance", {}).get(tol)
            or doc.get("by_tolerance", {}).get(tol)
            or doc.get("tolerances", {}).get(tol)
            or doc
        )
        recall = [r for r in (sub.get("recall") or []) if r.get("tolerance", tol) == tol]
        twin = [t for t in (sub.get("twin_control") or []) if t.get("tolerance", tol) == tol]
        return {"recall": recall, "twin_control": twin}

    r_v1 = _extract_tol_rows(v1_base, tolerance)
    r_v1c = _extract_tol_rows(v1_corr, tolerance)
    r_v2e = _extract_tol_rows(v2_e, tolerance)
    r_v2e2 = _extract_tol_rows(v2_e2, tolerance)

    return {
        "tolerance": tolerance,
        "comparability_note": (
            "v1 used 312 cases (original baseline: 8 scanners, path-corrected: 5 file-shaped "
            "scanners); v2 used 300 remediated cases (12 excluded) across 8 scanners with E.2 "
            "whole_step fix. Differences reflect dataset remediation + path/step-boundary fixes, "
            "not statistical significance tests."
        ),
        "versions": {
            "v1_baseline": {"sha256": v1_base_sha, "cases": 312, "scanners": 8, **r_v1},
            "v1_path_corrected": {"sha256": v1_corr_sha, "cases": 312, "scanners": 5, **r_v1c},
            "v2_e": {"sha256": v2_e_sha, "cases": 300, "scanners": 8, **r_v2e},
            "v2_e2": {"sha256": v2_e2_sha, "cases": 300, "scanners": 8, **r_v2e2},
        },
    }


@router.get("/reproducibility-manifest")
def get_part_a_reproducibility_manifest(
    db: Annotated[Session, Depends(get_db)],
) -> JSONResponse:
    """Export reproducibility manifest with pinned digests, hashes, and dependency notice."""
    exp = db.scalars(
        select(Experiment).where(part_a_benchmark_predicate()).order_by(Experiment.id.desc())
    ).first()
    scanners = db.scalars(select(Scanner).order_by(Scanner.name)).all()
    try:
        alembic_ver = list(
            db.execute(text("SELECT version_num FROM alembic_version")).scalars().all()
        )
    except Exception:
        db.rollback()
        mig_dir = _REPO_ROOT / "alembic/versions"
        alembic_ver = [p.name for p in sorted(mig_dir.glob("*.py"))] if mig_dir.is_dir() else []
    rule_dir = _REPO_ROOT / "truth/rule_mappings"
    rule_hashes = (
        {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(rule_dir.glob("*.yaml"))
        }
        if rule_dir.is_dir()
        else {}
    )
    payload = {
        "reproducibility_note": (
            "Full reproduction requires Docker Engine with the pinned scanner images, PostgreSQL "
            "16, the part_a_v2 dataset inputs, and Python dependencies pinned in uv.lock."
        ),
        "experiment": {
            "id": exp.id,
            "source": exp.source,
            "manifest_hash": exp.manifest_hash,
            "created_at": exp.created_at.isoformat(),
        }
        if exp
        else None,
        "alembic_revisions": alembic_ver,
        "artifact_hashes": {
            "scanners.lock": _file_sha256("scanners.lock"),
            "truth/capability.yaml": _file_sha256("truth/capability.yaml"),
            "data/bases/part_a_manifest.json": _file_sha256("data/bases/part_a_manifest.json"),
            "data/bases/part_a_v2_manifest.json": _file_sha256(
                "data/bases/part_a_v2_manifest.json"
            ),
            "results/part_a_v2_metrics_e2.json": _file_sha256("results/part_a_v2_metrics_e2.json"),
            "results/phase5_single_author_review_decisions.json": _file_sha256(
                "results/phase5_single_author_review_decisions.json"
            ),
            "rule_mappings": rule_hashes,
        },
        "scanners": [
            {
                "name": s.name,
                "version": s.version,
                "image_digest": s.image_digest,
                "config_hash": s.config_hash,
                "adapter_version": s.adapter_version,
            }
            for s in scanners
        ],
        "metric_configuration": {
            "tolerances": list(ALLOWED_TOLERANCES),
            "bootstrap_replicates": 1000,
            "bootstrap_seed": 42,
            "wilson_z": 1.96,
        },
    }
    return JSONResponse(
        content=payload,
        headers={
            "Content-Disposition": 'attachment; filename="part_a_reproducibility_manifest.json"'
        },
    )


@router.get("/disagreements")
def get_part_a_disagreements(
    db: Annotated[Session, Depends(get_db)],
    scanner_a: str = Query(default="zizmor"),
    scanner_b: str = Query(default="semgrep"),
    tolerance: str = Query(default="overlap"),
    weakness_class: str | None = Query(default=None, alias="class"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    """Return Part A cases where two evaluable scanners disagree (no rankings/scores)."""
    if tolerance not in ALLOWED_TOLERANCES:
        raise HTTPException(
            status_code=400,
            detail={"code": "invalid_tolerance", "message": f"Invalid tolerance: {tolerance}"},
        )
    exp = db.scalars(
        select(Experiment).where(part_a_benchmark_predicate()).order_by(Experiment.id.desc())
    ).first()
    if exp is None:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}

    sc_a = db.scalars(select(Scanner).where(Scanner.name == scanner_a)).first()
    sc_b = db.scalars(select(Scanner).where(Scanner.name == scanner_b)).first()
    if sc_a is None or sc_b is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "scanner_not_found",
                "message": f"Scanner {scanner_a} or {scanner_b} not found",
            },
        )

    m_a_rows = db.scalars(
        select(Match).where(
            Match.experiment_id == exp.id,
            Match.scanner_id == sc_a.id,
            Match.tolerance_used == tolerance,
            Match.outcome.notin_(["unsupported", "failed_or_timed_out"]),
        )
    ).all()
    m_b_rows = db.scalars(
        select(Match).where(
            Match.experiment_id == exp.id,
            Match.scanner_id == sc_b.id,
            Match.tolerance_used == tolerance,
            Match.outcome.notin_(["unsupported", "failed_or_timed_out"]),
        )
    ).all()

    by_case_a = {m.case_id: m for m in m_a_rows}
    by_case_b = {m.case_id: m for m in m_b_rows}
    shared_ids = sorted(set(by_case_a.keys()) & set(by_case_b.keys()))

    cases_by_id: dict[int, Case] = {}
    if shared_ids:
        for c in db.scalars(select(Case).where(Case.id.in_(shared_ids))).all():
            cases_by_id[c.id] = c

    disagreements: list[dict[str, Any]] = []
    for cid in shared_ids:
        ma, mb = by_case_a[cid], by_case_b[cid]
        if ma.outcome == mb.outcome:
            continue
        c = cases_by_id.get(cid)
        if c is None or c.review_status != "accepted":
            continue
        if weakness_class and c.weakness_class != weakness_class:
            continue
        disagreements.append(
            {
                "case_id": cid,
                "workflow_id": c.workflow_id,
                "weakness_class": c.weakness_class,
                "operator_id": c.operator_id,
                "expected_file": c.expected_file,
                "scanner_a": scanner_a,
                "scanner_a_outcome": ma.outcome,
                "scanner_a_finding_id": ma.matched_finding_id,
                "scanner_b": scanner_b,
                "scanner_b_outcome": mb.outcome,
                "scanner_b_finding_id": mb.matched_finding_id,
            }
        )

    total = len(disagreements)
    start = (page - 1) * page_size
    return {
        "experiment_id": exp.id,
        "tolerance": tolerance,
        "scanner_a": scanner_a,
        "scanner_b": scanner_b,
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": disagreements[start : start + page_size],
    }


@router.get("/scanner-execution-stats")
def get_part_a_scanner_execution_stats(db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """Return per-scanner runtime quantiles and status counts for the latest benchmark."""
    exp = db.scalars(
        select(Experiment).where(part_a_benchmark_predicate()).order_by(Experiment.id.desc())
    ).first()
    if exp is None:
        return {"experiment_id": None, "by_scanner": []}

    scanners = {s.id: s.name for s in db.scalars(select(Scanner).order_by(Scanner.name)).all()}
    rows = db.execute(
        select(Execution.scanner_id, Execution.status, Execution.runtime_ms).where(
            Execution.experiment_id == exp.id,
            Execution.is_canonical.is_(True),
        )
    ).all()

    by_sid: dict[int, dict[str, Any]] = {}
    for sid, name in scanners.items():
        by_sid[sid] = {
            "scanner_id": sid,
            "scanner_name": name,
            "runtimes": [],
            "completed_with_findings": 0,
            "completed_zero_findings": 0,
            "unsupported": 0,
            "skipped": 0,
            "failed": 0,
            "timed_out": 0,
            "incomplete": 0,
        }
    for sid, status, rt in rows:
        entry = by_sid.get(sid)
        if entry is None:
            continue
        if rt is not None:
            entry["runtimes"].append(int(rt))
        if status in entry:
            entry[status] += 1

    def _pct(vals: list[int], q: float) -> int:
        if not vals:
            return 0
        idx = min(len(vals) - 1, max(0, int(round(q * (len(vals) - 1)))))
        return vals[idx]

    out: list[dict[str, Any]] = []
    for entry in by_sid.values():
        rts = sorted(entry.pop("runtimes"))
        entry["total_executions"] = len(rts)
        entry["runtime_ms"] = {
            "min": rts[0] if rts else 0,
            "p25": _pct(rts, 0.25),
            "median": _pct(rts, 0.50),
            "p75": _pct(rts, 0.75),
            "p95": _pct(rts, 0.95),
            "max": rts[-1] if rts else 0,
        }
        out.append(entry)
    return {"experiment_id": exp.id, "by_scanner": out}
