"""Part B finding-label sampling, submission, and precision bounds (§8.3, §27.2)."""

from __future__ import annotations

import json
import math
import random
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from gamut.db.models import (
    Execution,
    Finding,
    FindingLabel,
    FindingSampleItem,
    Scanner,
    Variant,
    Workflow,
)
from gamut.metrics.agreement import compute_cohens_kappa

VALID_LABELS = ("true_positive", "false_alarm", "unclear")
VALID_FALSE_ALARM_REASONS = (
    "not_exploitable_in_context",
    "informational_or_lint",
    "wrong_location",
    "duplicate",
    "other",
)


def _wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float | None, float | None]:
    if n <= 0:
        return None, None
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)


def generate_finding_label_sample(
    session: Session,
    *,
    experiment_id: int,
    sample_id: str | None = None,
    seed: int = 42,
    target_per_scanner: int = 30,
    manifest_out_path: Path | None = None,
) -> dict[str, Any]:
    """Deduplicate Part B findings and draw a stratified sample (~30/scanner), unlabelled."""
    sid = sample_id or f"part_b_exp_{experiment_id}_seed_{seed}"
    existing = (
        session.execute(select(FindingSampleItem).where(FindingSampleItem.sample_id == sid))
        .scalars()
        .all()
    )
    if existing:
        raise ValueError(f"Sample {sid!r} already exists ({len(existing)} items)")

    rows = session.execute(
        select(Finding, Scanner.name)
        .join(Execution, Execution.id == Finding.execution_id)
        .join(Scanner, Scanner.id == Finding.scanner_id)
        .join(Variant, Variant.id == Execution.variant_id)
        .join(Workflow, Workflow.id == Variant.workflow_id)
        .where(
            Execution.experiment_id == experiment_id,
            Execution.is_canonical.is_(True),
            Workflow.part == "B",
        )
        .order_by(Finding.id)
    ).all()

    # Deduplicate by (scanner_id, rule_id, file, line_start)
    dedup_seen: set[tuple[int, str, str, int | None]] = set()
    by_scanner: dict[str, list[Finding]] = {}
    for f, sc_name in rows:
        key = (f.scanner_id, f.rule_id, f.file, f.line_start)
        if key in dedup_seen:
            continue
        dedup_seen.add(key)
        by_scanner.setdefault(sc_name, []).append(f)

    rng = random.Random(seed)
    selected: list[Finding] = []
    per_scanner_counts: dict[str, dict[str, Any]] = {}

    for sc_name in sorted(by_scanner):
        pool = by_scanner[sc_name]
        # Stratify by mapped_class (round-robin across classes after deterministic shuffle)
        by_cls: dict[str, list[Finding]] = {}
        for f in pool:
            cls_key = f.mapped_class or "unmapped"
            by_cls.setdefault(cls_key, []).append(f)
        for cls_list in by_cls.values():
            rng.shuffle(cls_list)

        chosen: list[Finding] = []
        cls_keys = sorted(by_cls.keys())
        while len(chosen) < target_per_scanner:
            progressed = False
            for ck in cls_keys:
                if len(chosen) >= target_per_scanner:
                    break
                if by_cls[ck]:
                    chosen.append(by_cls[ck].pop(0))
                    progressed = True
            if not progressed:
                break

        selected.extend(chosen)
        per_scanner_counts[sc_name] = {
            "available_dedup_findings": len(pool),
            "target": target_per_scanner,
            "sampled": len(chosen),
            "shortage": max(0, target_per_scanner - len(chosen)),
        }

    rng.shuffle(selected)
    for rank, f in enumerate(selected, start=1):
        session.add(
            FindingSampleItem(
                sample_id=sid,
                experiment_id=experiment_id,
                finding_id=f.id,
                scanner_id=f.scanner_id,
                weakness_class=f.mapped_class,
                sampling_seed=seed,
                presentation_rank=rank,
            )
        )
    session.flush()

    manifest = {
        "sample_id": sid,
        "experiment_id": experiment_id,
        "sampling_seed": seed,
        "target_per_scanner": target_per_scanner,
        "total_dedup_findings": len(dedup_seen),
        "total_sampled": len(selected),
        "per_scanner": per_scanner_counts,
        "created_at": datetime.now(UTC).isoformat(),
        "human_labels_present": False,
    }
    if manifest_out_path is not None:
        manifest_out_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_out_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def submit_finding_label(
    session: Session,
    *,
    finding_id: int,
    reviewer: str,
    label: str,
    false_alarm_reason: str | None = None,
    notes: str | None = None,
    sampling_seed: int = 42,
    sample_id: str | None = None,
) -> FindingLabel:
    """Persist an append-only human finding label with revision tracking (§27.2)."""
    if label not in VALID_LABELS:
        raise ValueError(f"Invalid label {label!r}; expected one of {VALID_LABELS}")
    if (
        label == "false_alarm"
        and false_alarm_reason
        and false_alarm_reason not in VALID_FALSE_ALARM_REASONS
    ):
        raise ValueError(f"Invalid false_alarm_reason {false_alarm_reason!r}")

    latest_existing = session.execute(
        select(FindingLabel)
        .where(
            FindingLabel.finding_id == finding_id,
            FindingLabel.reviewer == reviewer,
        )
        .order_by(FindingLabel.revision.desc())
        .limit(1)
    ).scalar_one_or_none()
    norm_reason = false_alarm_reason if label == "false_alarm" else None
    if latest_existing is not None:
        if (
            latest_existing.label == label
            and latest_existing.false_alarm_reason == norm_reason
            and (latest_existing.notes or None) == (notes or None)
        ):
            raise ValueError("duplicate_reviewer_submission")
        max_rev = latest_existing.revision
    else:
        max_rev = 0
    row = FindingLabel(
        finding_id=finding_id,
        reviewer=reviewer,
        revision=int(max_rev) + 1,
        label=label,
        false_alarm_reason=norm_reason,
        sampling_seed=sampling_seed,
        notes=notes,
        sample_id=sample_id,
    )
    session.add(row)
    session.flush()
    return row


def adjudicate_finding_label(
    session: Session,
    *,
    finding_id: int,
    adjudicated_by: str,
    final_label: str,
    false_alarm_reason: str | None = None,
    reason: str | None = None,
) -> list[FindingLabel]:
    """Record R3 adjudication final_label on FindingLabel rows for finding_id (§27.2)."""
    if final_label not in VALID_LABELS:
        raise ValueError(f"Invalid final_label {final_label!r}")
    if adjudicated_by != "R3":
        raise ValueError(f"Unauthorized adjudicator {adjudicated_by!r}; expected 'R3'")
    rows = (
        session.execute(
            select(FindingLabel)
            .where(FindingLabel.finding_id == finding_id)
            .order_by(FindingLabel.revision.asc())
        )
        .scalars()
        .all()
    )
    if not rows:
        raise KeyError(f"No FindingLabel rows exist for finding_id={finding_id}")
    for row in rows:
        if row.adjudicated_by is not None:
            raise ValueError(f"Finding label {row.id} already adjudicated")
        session.execute(
            text("SELECT public.gamut_adjudicate_finding_label(:fid, :adj, :lbl)"),
            {"fid": row.id, "adj": adjudicated_by, "lbl": final_label},
        )
    session.flush()
    for row in rows:
        session.refresh(row)
    return list(rows)


def _finalize_precision_bucket(b: dict[str, Any]) -> None:
    if b["labelled"] > 0:
        tp = b["true_positive"]
        fa = b["false_alarm"]
        uc = b["unclear"]
        decided = tp + fa
        ci_lo, ci_hi = _wilson_ci(tp, decided)
        b["precision_excluding_unclear"] = round(tp / decided, 4) if decided > 0 else None
        b["precision_wilson_95ci"] = [ci_lo, ci_hi]
        b["precision_lower_bound_unclear_as_fa"] = round(tp / b["labelled"], 4)
        b["precision_upper_bound_unclear_as_tp"] = round((tp + uc) / b["labelled"], 4)
    else:
        b["precision_excluding_unclear"] = None
        b["precision_wilson_95ci"] = [None, None]
        b["precision_lower_bound_unclear_as_fa"] = None
        b["precision_upper_bound_unclear_as_tp"] = None


def compute_finding_label_summary(
    session: Session,
    *,
    sample_id: str | None = None,
) -> dict[str, Any]:
    """Summarize finding-label progress, reviewer agreement, and precision (§27.2)."""
    item_q = select(FindingSampleItem, Scanner.name).join(
        Scanner, Scanner.id == FindingSampleItem.scanner_id
    )
    if sample_id:
        item_q = item_q.where(FindingSampleItem.sample_id == sample_id)
    items = session.execute(item_q.order_by(FindingSampleItem.presentation_rank)).all()

    finding_ids = [it.finding_id for it, _ in items]
    labels_by_finding: dict[int, list[FindingLabel]] = {}
    if finding_ids:
        l_rows = (
            session.execute(
                select(FindingLabel)
                .where(FindingLabel.finding_id.in_(finding_ids))
                .order_by(FindingLabel.finding_id, FindingLabel.revision)
            )
            .scalars()
            .all()
        )
        for lr in l_rows:
            labels_by_finding.setdefault(lr.finding_id, []).append(lr)

    total_labels = sum(len(v) for v in labels_by_finding.values())
    by_scanner: dict[str, dict[str, Any]] = {}
    by_class: dict[str, dict[str, Any]] = {}
    r1_latest: dict[int, str] = {}
    r2_latest: dict[int, str] = {}

    for it, sc_name in items:
        cls_key = it.weakness_class or "unmapped"
        sc_b = by_scanner.setdefault(
            sc_name,
            {"sampled": 0, "labelled": 0, "true_positive": 0, "false_alarm": 0, "unclear": 0},
        )
        cl_b = by_class.setdefault(
            cls_key,
            {"sampled": 0, "labelled": 0, "true_positive": 0, "false_alarm": 0, "unclear": 0},
        )
        sc_b["sampled"] += 1
        cl_b["sampled"] += 1

        flist = labels_by_finding.get(it.finding_id, [])
        if flist:
            for lr in flist:
                if lr.reviewer == "R1":
                    r1_latest[it.finding_id] = lr.label
                elif lr.reviewer == "R2":
                    r2_latest[it.finding_id] = lr.label
            latest = flist[-1]
            eff = latest.final_label or latest.label
            sc_b["labelled"] += 1
            sc_b[eff] += 1
            cl_b["labelled"] += 1
            cl_b[eff] += 1

    for b in by_scanner.values():
        _finalize_precision_bucket(b)
    for b in by_class.values():
        _finalize_precision_bucket(b)

    paired_ids = sorted(set(r1_latest) & set(r2_latest))
    r1_seq = [r1_latest[fid] for fid in paired_ids]
    r2_seq = [r2_latest[fid] for fid in paired_ids]
    disagreements = sum(1 for a, b in zip(r1_seq, r2_seq, strict=True) if a != b)
    if paired_ids:
        mapped_pairs = [
            ("unsure" if a == "unclear" else a, "unsure" if b == "unclear" else b)
            for a, b in zip(r1_seq, r2_seq, strict=True)
        ]
        kres = compute_cohens_kappa(question="finding_label", pairs=mapped_pairs)
        kappa_all = kres.kappa_with_unsure
        kappa_no_unclear = kres.kappa_without_unsure
    else:
        kappa_all = None
        kappa_no_unclear = None

    n_items = len(items)
    r1_cnt = len(r1_latest)
    r2_cnt = len(r2_latest)
    two_reviewer_complete = n_items > 0 and r1_cnt == n_items and r2_cnt == n_items

    return {
        "sample_id": sample_id,
        "total_sampled_items": n_items,
        "total_human_labels": total_labels,
        "human_labels_present": total_labels > 0,
        "r1_completed": r1_cnt,
        "r2_completed": r2_cnt,
        "paired_count": len(paired_ids),
        "disagreement_count": disagreements,
        "two_reviewer_complete": two_reviewer_complete,
        "agreement_kappa_all": kappa_all,
        "agreement_kappa_excluding_unclear": kappa_no_unclear,
        "by_scanner": by_scanner,
        "by_class": by_class,
    }
