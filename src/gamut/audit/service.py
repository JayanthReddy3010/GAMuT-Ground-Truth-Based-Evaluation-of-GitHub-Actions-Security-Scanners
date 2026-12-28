"""Blinded stratified human audit workflow (§6.10, §27.1)."""

from __future__ import annotations

import json
import random
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from gamut.db.models.audit import Audit
from gamut.db.models.workflow import Case, Variant, Workflow
from gamut.metrics.agreement import AUDIT_QUESTIONS, compute_audit_summary
from gamut.mutate.engine import unified_diff_text
from gamut.mutate.registry import get_operator

_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_AUDIT_SAMPLE_PATH = _REPO_ROOT / "data" / "audit" / "part_a_audit_sample.json"

ALLOWED_REVIEWERS: frozenset[str] = frozenset({"R1", "R2"})
ALLOWED_ANSWERS: frozenset[str] = frozenset({"yes", "no", "unsure"})
DEFAULT_AUDIT_SEED = 42
DEFAULT_AUDIT_SAMPLE_SIZE = 60


def build_stratified_audit_sample(
    session: Session,
    *,
    sample_size: int = DEFAULT_AUDIT_SAMPLE_SIZE,
    seed: int = DEFAULT_AUDIT_SEED,
    output_path: Path | None = None,
    eligible_case_ids: set[int] | None = None,
) -> dict[str, Any]:
    """Select a fixed-seed stratified sample (>=60 or all if fewer) of Part A cases."""
    out_path = (output_path or DEFAULT_AUDIT_SAMPLE_PATH).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    stmt = (
        select(Case)
        .join(Workflow, Case.workflow_id == Workflow.id)
        .where(
            Case.review_status == "accepted",
            Workflow.part.in_(("A", "synthetic")),
        )
    )
    if eligible_case_ids is not None:
        stmt = stmt.where(Case.id.in_(eligible_case_ids))

    cases = list(session.scalars(stmt.order_by(Case.id.asc())).all())

    rng = random.Random(seed)
    by_stratum: dict[tuple[str, str], list[Case]] = {}
    for c in cases:
        by_stratum.setdefault((c.weakness_class, c.operator_id), []).append(c)

    for bucket in by_stratum.values():
        rng.shuffle(bucket)

    target = min(sample_size, len(cases))
    selected: list[Case] = []
    # First pass: round-robin across (weakness_class, operator_id) strata
    strata_keys = sorted(by_stratum.keys())
    while len(selected) < target and any(by_stratum[k] for k in strata_keys):
        for k in strata_keys:
            if by_stratum[k] and len(selected) < target:
                selected.append(by_stratum[k].pop(0))

    case_ids = [c.id for c in selected]
    r1_order = list(case_ids)
    r2_order = list(case_ids)
    random.Random(seed + 101).shuffle(r1_order)
    random.Random(seed + 202).shuffle(r2_order)

    class_counts: dict[str, int] = {}
    op_counts: dict[str, int] = {}
    for c in selected:
        class_counts[c.weakness_class] = class_counts.get(c.weakness_class, 0) + 1
        op_counts[c.operator_id] = op_counts.get(c.operator_id, 0) + 1

    payload = {
        "generated_at": datetime.now(UTC).isoformat(),
        "sampling_seed": seed,
        "requested_sample_size": sample_size,
        "actual_sample_size": len(selected),
        "total_eligible_cases": len(cases),
        "case_ids": case_ids,
        "presentation_order": {
            "R1": r1_order,
            "R2": r2_order,
        },
        "class_counts": class_counts,
        "operator_counts": op_counts,
        "status": "pending_human_review",
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def _load_sample_manifest(sample_path: Path | None = None) -> dict[str, Any]:
    path = (sample_path or DEFAULT_AUDIT_SAMPLE_PATH).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Audit sample manifest not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _read_variant_yaml(variant: Variant | None) -> str:
    from gamut.config import resolve_storage_path

    if variant is None or not variant.storage_path:
        return ""
    p = resolve_storage_path(variant.storage_path)
    if p.is_file():
        return p.read_text(encoding="utf-8")
    return ""


def get_blinded_audit_queue(
    session: Session,
    *,
    reviewer: str,
    sample_path: Path | None = None,
) -> dict[str, Any]:
    """Return the blinded randomized audit queue for R1 or R2."""
    if reviewer not in ALLOWED_REVIEWERS:
        raise ValueError(f"Reviewer must be one of {sorted(ALLOWED_REVIEWERS)}, got {reviewer!r}")

    manifest = _load_sample_manifest(sample_path)
    order: list[int] = [int(cid) for cid in manifest["presentation_order"][reviewer]]
    cases = {
        c.id: c
        for c in session.scalars(select(Case).where(Case.id.in_(order))).all()
    }

    variant_ids: set[int] = set()
    for c in cases.values():
        if c.hardened_variant_id:
            variant_ids.add(c.hardened_variant_id)
        if c.mutant_variant_id:
            variant_ids.add(c.mutant_variant_id)
        if c.twin_variant_id:
            variant_ids.add(c.twin_variant_id)

    variants = {
        v.id: v
        for v in session.scalars(select(Variant).where(Variant.id.in_(variant_ids))).all()
    }

    # Only check whether THIS reviewer has already submitted (never expose the other reviewer).
    own_audits = session.scalars(
        select(Audit).where(Audit.reviewer == reviewer, Audit.case_id.in_(order))
    ).all()
    own_revisions: dict[int, int] = {}
    for row in own_audits:
        own_revisions[row.case_id] = max(own_revisions.get(row.case_id, 0), row.revision)

    items: list[dict[str, Any]] = []
    for cid in order:
        c = cases.get(cid)
        if c is None:
            continue
        op = get_operator(c.operator_id)
        hard_yaml = _read_variant_yaml(variants.get(c.hardened_variant_id))
        mut_yaml = _read_variant_yaml(variants.get(c.mutant_variant_id))
        twin_yaml = _read_variant_yaml(variants.get(c.twin_variant_id))

        items.append(
            {
                "case_id": c.id,
                "weakness_class": c.weakness_class,
                "operator_id": c.operator_id,
                "operator_name": op.name,
                "operator_description": op.description,
                "twin_description": op.twin_description,
                "target_path": c.target_path,
                "region": c.region,
                "expected_file": c.expected_file,
                "line_start": c.line_start,
                "line_end": c.line_end,
                "explanation": c.explanation,
                "hardened_yaml": hard_yaml,
                "mutant_yaml": mut_yaml,
                "twin_yaml": twin_yaml,
                "diff_hardened_to_mutant": unified_diff_text(
                    hard_yaml, mut_yaml, "hardened.yml", "mutant.yml"
                ),
                "diff_mutant_to_twin": unified_diff_text(
                    mut_yaml, twin_yaml, "mutant.yml", "twin.yml"
                ),
                "already_submitted": cid in own_revisions,
                "latest_revision": own_revisions.get(cid, 0),
            }
        )

    return {
        "reviewer": reviewer,
        "sampling_seed": manifest["sampling_seed"],
        "total_cases": len(items),
        "submitted_count": len(own_revisions),
        "items": items,
    }


def submit_audit_label(
    session: Session,
    *,
    case_id: int,
    reviewer: str,
    realistic: str,
    weakness_present: str,
    twin_clean: str,
    notes: str | None = None,
    sampling_seed: int = DEFAULT_AUDIT_SEED,
) -> Audit:
    """Append an independent reviewer submission (creates new revision on edit)."""
    if reviewer not in ALLOWED_REVIEWERS:
        raise ValueError(f"Reviewer must be one of {sorted(ALLOWED_REVIEWERS)}, got {reviewer!r}")
    for field_name, val in (
        ("realistic", realistic),
        ("weakness_present", weakness_present),
        ("twin_clean", twin_clean),
    ):
        if val not in ALLOWED_ANSWERS:
            raise ValueError(
                f"Invalid {field_name}={val!r}; expected one of {sorted(ALLOWED_ANSWERS)}"
            )

    case_row = session.get(Case, case_id)
    if case_row is None:
        raise KeyError(f"Unknown case_id={case_id}")

    existing_revs = session.scalars(
        select(Audit.revision).where(Audit.case_id == case_id, Audit.reviewer == reviewer)
    ).all()
    next_rev = (max(existing_revs) + 1) if existing_revs else 1

    row = Audit(
        case_id=case_id,
        reviewer=reviewer,
        revision=next_rev,
        realistic=realistic,
        weakness_present=weakness_present,
        twin_clean=twin_clean,
        notes=notes,
        sampling_seed=sampling_seed,
    )
    session.add(row)
    session.flush()
    return row


def adjudicate_audit_case(
    session: Session,
    *,
    case_id: int,
    adjudicated_by: str,
    final_realistic: str,
    final_weakness_present: str,
    final_twin_clean: str,
    reason: str | None = None,
    admin_engine: Engine | None = None,
) -> dict[str, Any]:
    """Record R3 adjudication and move failed/unsure cases to needs_review (§27.1)."""
    if adjudicated_by in ALLOWED_REVIEWERS:
        raise ValueError("Adjudicator must be an independent third reviewer (e.g. R3), not R1/R2")
    for field_name, val in (
        ("final_realistic", final_realistic),
        ("final_weakness_present", final_weakness_present),
        ("final_twin_clean", final_twin_clean),
    ):
        if val not in ALLOWED_ANSWERS:
            raise ValueError(
                f"Invalid {field_name}={val!r}; expected one of {sorted(ALLOWED_ANSWERS)}"
            )

    rows = list(
        session.scalars(select(Audit).where(Audit.case_id == case_id)).all()
    )
    if not rows:
        raise KeyError(f"No audit submissions found for case_id={case_id}")

    now = datetime.now(UTC)
    existing_adj_revs = session.scalars(
        select(Audit.revision).where(Audit.case_id == case_id, Audit.reviewer == adjudicated_by)
    ).all()
    next_rev = (max(existing_adj_revs) + 1) if existing_adj_revs else 1

    adj_row = Audit(
        case_id=case_id,
        reviewer=adjudicated_by,
        revision=next_rev,
        realistic=final_realistic,
        weakness_present=final_weakness_present,
        twin_clean=final_twin_clean,
        notes=f"[R3 adjudication]: {reason}" if reason else "[R3 adjudication]",
        final_realistic=final_realistic,
        final_weakness_present=final_weakness_present,
        final_twin_clean=final_twin_clean,
        adjudicated_by=adjudicated_by,
        adjudicated_at=now,
        sampling_seed=rows[0].sampling_seed,
    )
    session.add(adj_row)
    session.flush()

    excluded = any(
        v in ("no", "unsure")
        for v in (final_realistic, final_weakness_present, final_twin_clean)
    )
    case_row = session.get(Case, case_id)
    new_review_status = case_row.review_status if case_row else None
    if excluded and case_row is not None and case_row.review_status != "needs_review":
        if admin_engine is not None:
            with admin_engine.begin() as conn:
                conn.execute(text("SET LOCAL ROLE gamut_owner"))
                conn.execute(
                    text('UPDATE "case" SET review_status = :st WHERE id = :cid'),
                    {"st": "needs_review", "cid": case_id},
                )
            session.expire(case_row)
            new_review_status = "needs_review"
        else:
            case_row.review_status = "needs_review"
            session.flush()
            new_review_status = "needs_review"

    return {
        "case_id": case_id,
        "adjudicated_by": adjudicated_by,
        "adjudicated_at": now.isoformat(),
        "final": {
            "realistic": final_realistic,
            "weakness_present": final_weakness_present,
            "twin_clean": final_twin_clean,
        },
        "excluded_from_primary_metrics": excluded,
        "case_review_status": new_review_status,
    }


def _latest_submissions_by_case(
    session: Session, case_ids: list[int]
) -> dict[tuple[int, str], Audit]:
    rows = session.scalars(
        select(Audit).where(Audit.case_id.in_(case_ids), Audit.reviewer.in_(("R1", "R2")))
    ).all()
    latest: dict[tuple[int, str], Audit] = {}
    for r in rows:
        key = (r.case_id, r.reviewer)
        if key not in latest or r.revision > latest[key].revision:
            latest[key] = r
    return latest


def get_audit_summary(
    session: Session,
    *,
    sample_path: Path | None = None,
) -> dict[str, Any]:
    """Return audit progress and completion-locked Cohen's kappa summary."""
    manifest = _load_sample_manifest(sample_path)
    case_ids = [int(cid) for cid in manifest["case_ids"]]
    required_cases = len(case_ids)

    latest = _latest_submissions_by_case(session, case_ids) if case_ids else {}
    r1_cases = {cid for (cid, rev) in latest if rev == "R1"}
    r2_cases = {cid for (cid, rev) in latest if rev == "R2"}
    paired_cases = sorted(r1_cases & r2_cases)

    paired_by_question: dict[str, list[tuple[str, str]]] = {q: [] for q in AUDIT_QUESTIONS}
    disagreements = 0
    adjudicated_case_ids = {
        cid
        for cid in session.scalars(
            select(Audit.case_id).where(
                Audit.case_id.in_(case_ids), Audit.adjudicated_at.is_not(None)
            )
        ).all()
    } if case_ids else set()
    adjudicated_cases = len(adjudicated_case_ids)

    for cid in paired_cases:
        a1 = latest[(cid, "R1")]
        a2 = latest[(cid, "R2")]
        has_disagree = False
        for q in AUDIT_QUESTIONS:
            v1 = getattr(a1, q)
            v2 = getattr(a2, q)
            paired_by_question[q].append((v1, v2))
            if v1 != v2:
                has_disagree = True
        if has_disagree:
            disagreements += 1

    summary = compute_audit_summary(
        paired_by_question=paired_by_question,
        required_cases=required_cases,
    )

    questions_payload: dict[str, Any] = {}
    for q, res in summary.questions.items():
        questions_payload[q] = {
            "question": res.question,
            "reviewed_count": res.reviewed_count,
            "disagreements": res.disagreements,
            "kappa_with_unsure": res.kappa_with_unsure,
            "unsure_share": res.unsure_share,
            "reviewed_without_unsure": res.reviewed_without_unsure,
            "disagreements_without_unsure": res.disagreements_without_unsure,
            "kappa_without_unsure": res.kappa_without_unsure,
        }

    return {
        "status": "completed" if summary.status == "completed" else "pending_human_review",
        "completion_lock_active": summary.status != "completed",
        "sampling_seed": manifest["sampling_seed"],
        "required_cases": required_cases,
        "r1_completed": len(r1_cases),
        "r2_completed": len(r2_cases),
        "completed_paired_cases": summary.completed_paired_cases,
        "disagreement_cases": disagreements,
        "adjudicated_cases": adjudicated_cases,
        "questions": questions_payload,
    }
