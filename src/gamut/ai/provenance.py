"""Fail-closed provenance classification and upload privacy gate for AI evidence (§10, §26.5)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.ai.schemas import EvidenceError, ProvenanceInfo
from gamut.db.models.execution import Execution, Match
from gamut.db.models.ops import Experiment
from gamut.db.models.workflow import Case, Variant, Workflow


def classify_workflow_provenance(wf: Workflow | None) -> ProvenanceInfo:
    """Classify a single Workflow record fail-closed."""
    if wf is None:
        return ProvenanceInfo(
            classification="unknown",
            allowed_for_ai=False,
            workflow_part=None,
            reason="Workflow record is missing; unknown provenance is blocked.",
        )
    if wf.part == "upload":
        return ProvenanceInfo(
            classification="uploaded",
            allowed_for_ai=False,
            workflow_part=wf.part,
            reason=(
                "User-uploaded workflows are blocked from AI processing by default "
                "(§10, §26.5)."
            ),
        )
    if wf.part == "B":
        if not (wf.source_repo or "").strip():
            return ProvenanceInfo(
                classification="unknown",
                allowed_for_ai=False,
                workflow_part=wf.part,
                reason="Part B workflow lacks source_repo provenance; blocked fail-closed.",
            )
        return ProvenanceInfo(
            classification="public_corpus",
            allowed_for_ai=True,
            workflow_part=wf.part,
            reason="Verified public corpus workflow.",
        )
    if wf.part == "A":
        return ProvenanceInfo(
            classification="controlled_benchmark",
            allowed_for_ai=True,
            workflow_part=wf.part,
            reason="Verified Part A controlled benchmark workflow.",
        )
    if wf.part == "synthetic":
        return ProvenanceInfo(
            classification="synthetic_benchmark",
            allowed_for_ai=True,
            workflow_part=wf.part,
            reason="Verified synthetic benchmark workflow.",
        )
    return ProvenanceInfo(
        classification="unknown",
        allowed_for_ai=False,
        workflow_part=wf.part,
        reason=f"Unrecognized workflow part {wf.part!r}; blocked fail-closed.",
    )


def classify_experiment_provenance(
    db: Session,
    exp: Experiment | None,
    *,
    _seen: set[int] | None = None,
) -> ProvenanceInfo:
    """Classify an Experiment by inheriting the most restrictive provenance of linked records."""
    if exp is None:
        return ProvenanceInfo(
            classification="unknown",
            allowed_for_ai=False,
            experiment_source=None,
            reason="Experiment record is missing; unknown provenance is blocked.",
        )
    seen = set(_seen or ())
    if exp.id in seen:
        return ProvenanceInfo(
            classification="unknown",
            allowed_for_ai=False,
            experiment_source=exp.source,
            reason="Cyclic promoted experiment provenance; blocked fail-closed.",
        )
    seen.add(exp.id)

    if exp.source == "upload":
        return ProvenanceInfo(
            classification="uploaded",
            allowed_for_ai=False,
            experiment_source=exp.source,
            reason="Upload experiments are blocked from AI processing by default (§10, §26.5).",
        )
    manifest = exp.manifest if isinstance(exp.manifest, dict) else {}
    if manifest.get("upload_id") is not None:
        return ProvenanceInfo(
            classification="uploaded",
            allowed_for_ai=False,
            experiment_source=exp.source,
            reason="Experiment references an uploaded workflow; blocked fail-closed.",
        )

    if exp.promoted_from_experiment_id is not None:
        parent_exp = db.get(Experiment, exp.promoted_from_experiment_id)
        parent_prov = classify_experiment_provenance(db, parent_exp, _seen=seen)
        if not parent_prov.allowed_for_ai:
            return ProvenanceInfo(
                classification=parent_prov.classification,
                allowed_for_ai=False,
                workflow_part=parent_prov.workflow_part,
                experiment_source=exp.source,
                reason=f"Experiment inherits restricted parent provenance: {parent_prov.reason}",
            )

    # Check all workflows linked through executions, matches, or manifest workflow_ids.
    wf_ids: set[int] = set(
        db.scalars(
            select(Variant.workflow_id)
            .join(Execution, Execution.variant_id == Variant.id)
            .where(Execution.experiment_id == exp.id)
            .distinct()
        ).all()
    )
    wf_ids.update(
        db.scalars(
            select(Case.workflow_id)
            .join(Match, Match.case_id == Case.id)
            .where(Match.experiment_id == exp.id)
            .distinct()
        ).all()
    )
    for raw_wid in manifest.get("workflow_ids") or []:
        if isinstance(raw_wid, int) and not isinstance(raw_wid, bool) and raw_wid >= 1:
            wf_ids.add(raw_wid)

    if wf_ids:
        linked_wfs = db.scalars(
            select(Workflow).where(Workflow.id.in_(sorted(wf_ids)))
        ).all()
        if len(linked_wfs) != len(wf_ids):
            return ProvenanceInfo(
                classification="unknown",
                allowed_for_ai=False,
                experiment_source=exp.source,
                reason="Experiment references missing workflow provenance; blocked fail-closed.",
            )
        for wf in linked_wfs:
            w_prov = classify_workflow_provenance(wf)
            if not w_prov.allowed_for_ai:
                return ProvenanceInfo(
                    classification=w_prov.classification,
                    allowed_for_ai=False,
                    workflow_part=w_prov.workflow_part,
                    experiment_source=exp.source,
                    reason=(
                        f"Experiment inherits restricted workflow provenance ({wf.id}): "
                        f"{w_prov.reason}"
                    ),
                )

    if exp.source == "benchmark":
        return ProvenanceInfo(
            classification="controlled_benchmark",
            allowed_for_ai=True,
            experiment_source=exp.source,
            reason="Verified benchmark experiment.",
        )
    if exp.source == "interactive":
        if not wf_ids:
            return ProvenanceInfo(
                classification="unknown",
                allowed_for_ai=False,
                experiment_source=exp.source,
                reason=(
                    "Interactive experiment has no verifiable workflow provenance; "
                    "blocked fail-closed."
                ),
            )
        return ProvenanceInfo(
            classification="controlled_benchmark",
            allowed_for_ai=True,
            experiment_source=exp.source,
            reason="Verified interactive experiment on public/benchmark workflows.",
        )
    return ProvenanceInfo(
        classification="unknown",
        allowed_for_ai=False,
        experiment_source=exp.source,
        reason=f"Unrecognized experiment source {exp.source!r}; blocked fail-closed.",
    )


def assert_ai_evidence_allowed(prov: ProvenanceInfo) -> None:
    """Raise structured EvidenceError when provenance is restricted or unknown."""
    if prov.allowed_for_ai:
        return
    if prov.classification == "uploaded":
        raise EvidenceError("restricted_provenance", 403, prov.reason)
    raise EvidenceError("unknown_provenance", 403, prov.reason)
