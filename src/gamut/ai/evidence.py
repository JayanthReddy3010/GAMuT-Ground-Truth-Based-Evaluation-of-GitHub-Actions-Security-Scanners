"""Read-only, allowlisted, bounded, provenance-gated AI evidence builders (Phase 1)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.ai.evidence_compaction import (
    compact_comparison_payload,
    compact_part_a_metrics,
    compact_part_b_metrics,
)
from gamut.ai.provenance import (
    assert_ai_evidence_allowed,
    classify_experiment_provenance,
    classify_workflow_provenance,
)
from gamut.ai.schemas import (
    ComparisonEvidenceContext,
    DetectionMissEvidenceContext,
    EvidenceBundle,
    EvidenceEntityRef,
    EvidenceError,
    EvidenceItem,
    ExplanationType,
    FindingEvidenceContext,
    GroundTruthStatus,
    MetricEvidence,
    MetricsEvidenceContext,
    MutationEvidenceContext,
    ScopeMetadata,
    WorkflowEvidenceContext,
)
from gamut.ai.service import _redact_obj, redact_secrets, sanitize_untrusted_text
from gamut.api.part_a import _unified_diff
from gamut.config import PROJECT_ROOT, resolve_storage_path
from gamut.db.models.execution import Execution, Finding, Match
from gamut.db.models.ops import Experiment, part_a_benchmark_predicate
from gamut.db.models.scanner import Capability, RuleMapping, Scanner
from gamut.db.models.workflow import Case, Variant, Workflow
from gamut.match.models import ALLOWED_TOLERANCES
from gamut.metrics.bootstrap import DEFAULT_BOOTSTRAP_REPLICATES
from gamut.metrics.service import compute_benchmark_metrics, get_case_evaluation
from gamut.part_b.metrics import PART_B_CAPTION, compute_part_b_metrics

MAX_EXCERPT_LINES = 120
MAX_EXCERPT_BYTES = 8192
MAX_FINDINGS = 20
MAX_CASES = 20
MAX_SCANNERS = 8
MAX_EVIDENCE_REFS = 100
MAX_BUNDLE_BYTES = 65536

_ALLOWED_STORAGE_ROOTS: tuple[Path, ...] = (
    PROJECT_ROOT / "data",
    PROJECT_ROOT / "truth",
    PROJECT_ROOT / "results",
)


def _bound_untrusted_excerpt(
    raw: str,
    *,
    label: str,
    line_start: int | None = None,
    line_end: int | None = None,
) -> tuple[str, bool]:
    """Slice to bounded line/byte limits, redact secrets, and wrap as untrusted JSON."""
    lines = raw.splitlines()
    truncated = False
    if line_start is not None and line_start >= 1 and lines:
        safe_end = line_end if (line_end is not None and line_end >= line_start) else line_start
        lo = min(max(0, line_start - 16), len(lines))
        hi = min(len(lines), safe_end + 16)
        if hi - lo > MAX_EXCERPT_LINES:
            hi = lo + MAX_EXCERPT_LINES
            truncated = True
        elif lo > 0 or hi < len(lines):
            truncated = True
        selected = "\n".join(f"{idx + 1}: {lines[idx]}" for idx in range(lo, hi))
    else:
        if len(lines) > MAX_EXCERPT_LINES:
            truncated = True
        selected = "\n".join(
            f"{idx + 1}: {lines[idx]}" for idx in range(min(len(lines), MAX_EXCERPT_LINES))
        )

    encoded = selected.encode("utf-8", errors="replace")
    if len(encoded) > MAX_EXCERPT_BYTES:
        selected = encoded[:MAX_EXCERPT_BYTES].decode("utf-8", errors="ignore")
        truncated = True
    return sanitize_untrusted_text(selected, label), truncated


def _read_variant_text(variant: Variant | None) -> str:
    if variant is None or not variant.storage_path:
        return ""
    resolved = resolve_storage_path(variant.storage_path).resolve()
    if not any(resolved.is_relative_to(root.resolve()) for root in _ALLOWED_STORAGE_ROOTS):
        raise EvidenceError(
            "invalid_storage_path",
            403,
            "Variant storage path is outside approved storage roots.",
        )
    if not resolved.is_file():
        return ""
    return resolved.read_text(encoding="utf-8", errors="replace")


def _finalize_bundle(bundle: EvidenceBundle) -> EvidenceBundle:
    """Populate canonical evidence_refs, cap refs, and enforce MAX_BUNDLE_BYTES."""
    refs: list[str] = []
    seen: set[str] = set()
    for ent in bundle.entities:
        if ent.ref not in seen:
            refs.append(ent.ref)
            seen.add(ent.ref)
    for met in bundle.metrics:
        if met.metric_id not in seen:
            refs.append(met.metric_id)
            seen.add(met.metric_id)
    for item in bundle.evidence_items:
        if item.item_id not in seen:
            refs.append(item.item_id)
            seen.add(item.item_id)
    if len(refs) > MAX_EVIDENCE_REFS:
        refs = refs[:MAX_EVIDENCE_REFS]
        bundle.truncated = True
    bundle.evidence_refs = refs

    encoded_len = len(bundle.model_dump_json().encode("utf-8"))
    if encoded_len > MAX_BUNDLE_BYTES:
        raise EvidenceError(
            "evidence_too_large",
            413,
            f"Evidence bundle exceeds maximum size ({encoded_len} > {MAX_BUNDLE_BYTES} bytes).",
            {"bytes": encoded_len, "max_bytes": MAX_BUNDLE_BYTES},
        )
    return bundle


def build_workflow_evidence(db: Session, ctx: WorkflowEvidenceContext) -> EvidenceBundle:
    wf = db.get(Workflow, ctx.workflow_id)
    if wf is None:
        raise EvidenceError("record_not_found", 404, f"Workflow {ctx.workflow_id} not found.")
    prov = classify_workflow_provenance(wf)
    assert_ai_evidence_allowed(prov)

    orig = db.scalars(
        select(Variant)
        .where(Variant.workflow_id == wf.id, Variant.kind == "original")
        .order_by(Variant.id.asc())
        .limit(1)
    ).first()
    case_rows = db.scalars(
        select(Case).where(Case.workflow_id == wf.id).order_by(Case.id.asc()).limit(MAX_CASES + 1)
    ).all()
    cases_truncated = len(case_rows) > MAX_CASES
    cases = case_rows[:MAX_CASES]

    yaml_txt = _read_variant_text(orig)
    excerpt_wrapped, excerpt_truncated = _bound_untrusted_excerpt(
        yaml_txt, label=f"workflow:{wf.id}"
    )
    truncated = excerpt_truncated or cases_truncated
    limitations: list[str] = []
    if not yaml_txt:
        limitations.append("Original workflow YAML file is not present on disk.")
    if cases_truncated:
        limitations.append(f"Workflow case list capped at {MAX_CASES} records.")
    if wf.has_unresolved_local_refs:
        limitations.append("Workflow contains unresolved local composite/reusable references.")
    if wf.part == "B":
        limitations.append(PART_B_CAPTION)

    gt_status: GroundTruthStatus = (
        "available"
        if wf.part in ("A", "synthetic") and any(c.review_status == "accepted" for c in cases)
        else ("not_applicable" if wf.part == "B" else "missing")
    )
    entities = [
        EvidenceEntityRef(
            ref=f"workflow:{wf.id}",
            entity_type="workflow",
            entity_id=wf.id,
            label=redact_secrets(wf.source_repo or f"workflow-{wf.id}"),
        )
    ]
    if orig is not None:
        entities.append(
            EvidenceEntityRef(
                ref=f"variant:{orig.id}",
                entity_type="variant",
                entity_id=orig.id,
                label="original",
            )
        )
    for c in cases:
        entities.append(
            EvidenceEntityRef(
                ref=f"case:{c.id}",
                entity_type="case",
                entity_id=c.id,
                label=f"{c.weakness_class}/{c.operator_id}",
            )
        )

    part_literal = "B" if wf.part == "B" else ("synthetic" if wf.part == "synthetic" else "A")
    scope = ScopeMetadata(
        scope_ref=f"scope:workflow:{wf.id}",
        part=part_literal,
        ground_truth_status=gt_status,
    )
    items = [
        EvidenceItem(
            item_id=f"item:workflow:{wf.id}",
            kind="workflow_metadata_and_excerpt",
            entity_ref=f"workflow:{wf.id}",
            untrusted=True,
            data={
                "workflow_id": wf.id,
                "part": wf.part,
                "source_repo": sanitize_untrusted_text(wf.source_repo or "", "source_repo"),
                "path": sanitize_untrusted_text(wf.path or "", "workflow_path"),
                "licence": wf.licence,
                "archetype": wf.archetype,
                "valid": wf.valid,
                "excerpt": excerpt_wrapped,
            },
        )
    ]
    return _finalize_bundle(
        EvidenceBundle(
            explanation_type="workflow",
            context=ctx.model_dump(),
            provenance=prov,
            scope=scope,
            entities=entities,
            evidence_items=items,
            limitations=limitations,
            truncated=truncated,
        )
    )


def build_mutation_evidence(db: Session, ctx: MutationEvidenceContext) -> EvidenceBundle:
    case = db.get(Case, ctx.case_id)
    if case is None:
        raise EvidenceError("record_not_found", 404, f"Case {ctx.case_id} not found.")
    wf = db.get(Workflow, case.workflow_id)
    prov = classify_workflow_provenance(wf)
    assert_ai_evidence_allowed(prov)

    hard_v = db.get(Variant, case.hardened_variant_id)
    mut_v = db.get(Variant, case.mutant_variant_id)
    twin_v = db.get(Variant, case.twin_variant_id)
    hard_txt = _read_variant_text(hard_v)
    mut_txt = _read_variant_text(mut_v)
    diff_txt = _unified_diff(hard_txt, mut_txt, "hardened.yml", "mutant.yml")
    diff_wrapped, truncated = _bound_untrusted_excerpt(diff_txt, label=f"case:{case.id}:diff")

    gt_status: GroundTruthStatus = (
        "available"
        if case.review_status == "accepted"
        else ("needs_review" if case.review_status == "needs_review" else "custom_unvalidated")
    )
    limitations: list[str] = []
    if not diff_txt:
        limitations.append(
            "Unified diff could not be computed because variant YAML files are missing."
        )
    if twin_v is None:
        limitations.append("Twin variant record is not present.")
    if gt_status != "available":
        limitations.append(
            f"Case review_status is {case.review_status!r}; not included in primary metrics."
        )

    wf_label = redact_secrets((wf.source_repo if wf else None) or f"wf-{case.workflow_id}")
    entities = [
        EvidenceEntityRef(
            ref=f"case:{case.id}",
            entity_type="case",
            entity_id=case.id,
            label=f"{case.weakness_class}/{case.operator_id}",
        ),
        EvidenceEntityRef(
            ref=f"workflow:{case.workflow_id}",
            entity_type="workflow",
            entity_id=case.workflow_id,
            label=wf_label,
        ),
    ]
    for v in (hard_v, mut_v, twin_v):
        if v is not None:
            entities.append(
                EvidenceEntityRef(
                    ref=f"variant:{v.id}",
                    entity_type="variant",
                    entity_id=v.id,
                    label=v.kind,
                )
            )

    part_literal = (
        "B" if wf and wf.part == "B" else ("synthetic" if wf and wf.part == "synthetic" else "A")
    )
    scope = ScopeMetadata(
        scope_ref=f"scope:case:{case.id}",
        part=part_literal,
        ground_truth_status=gt_status,
    )
    items = [
        EvidenceItem(
            item_id=f"item:mutation:{case.id}",
            kind="mutation_ground_truth_and_diff",
            entity_ref=f"case:{case.id}",
            untrusted=True,
            data={
                "case_id": case.id,
                "weakness_class": case.weakness_class,
                "operator_id": case.operator_id,
                "expected_file": sanitize_untrusted_text(case.expected_file, "expected_file"),
                "line_start": case.line_start,
                "line_end": case.line_end,
                "region": redact_secrets(case.region),
                "original_value": sanitize_untrusted_text(case.original_value, "original_value"),
                "mutated_value": sanitize_untrusted_text(case.mutated_value, "mutated_value"),
                "explanation": sanitize_untrusted_text(case.explanation, "case_explanation"),
                "validation": _redact_obj(case.validation),
                "diff": diff_wrapped,
            },
        )
    ]
    return _finalize_bundle(
        EvidenceBundle(
            explanation_type="mutation",
            context=ctx.model_dump(),
            provenance=prov,
            scope=scope,
            entities=entities,
            evidence_items=items,
            limitations=limitations,
            truncated=truncated,
        )
    )


def build_finding_evidence(db: Session, ctx: FindingEvidenceContext) -> EvidenceBundle:
    finding = db.get(Finding, ctx.finding_id)
    if finding is None:
        raise EvidenceError("record_not_found", 404, f"Finding {ctx.finding_id} not found.")
    ex = db.get(Execution, finding.execution_id)
    if ex is None:
        raise EvidenceError(
            "missing_execution", 404, f"Execution {finding.execution_id} not found."
        )
    variant = db.get(Variant, ex.variant_id)
    wf = db.get(Workflow, variant.workflow_id) if variant else None
    exp = db.get(Experiment, ex.experiment_id)
    scanner = db.get(Scanner, finding.scanner_id)

    wf_prov = classify_workflow_provenance(wf)
    assert_ai_evidence_allowed(wf_prov)
    exp_prov = classify_experiment_provenance(db, exp)
    assert_ai_evidence_allowed(exp_prov)

    yaml_txt = _read_variant_text(variant)
    excerpt_wrapped, truncated = _bound_untrusted_excerpt(
        yaml_txt,
        label=f"finding:{finding.id}:yaml",
        line_start=finding.line_start,
        line_end=finding.line_end,
    )
    match_row = db.scalars(
        select(Match)
        .where(Match.matched_finding_id == finding.id)
        .order_by(Match.id.asc())
        .limit(1)
    ).first()
    gt_status: GroundTruthStatus = (
        "available"
        if match_row is not None
        else ("not_applicable" if wf and wf.part == "B" else "missing")
    )
    limitations: list[str] = []
    if wf and wf.part == "B":
        limitations.append(PART_B_CAPTION)
    elif match_row is None:
        limitations.append(
            "Native scanner finding has no deterministic match record; "
            "treat as a scanner observation, not confirmed ground truth."
        )
    if not yaml_txt:
        limitations.append("Associated variant YAML file is not present on disk.")

    entities = [
        EvidenceEntityRef(
            ref=f"finding:{finding.id}",
            entity_type="finding",
            entity_id=finding.id,
            label=finding.rule_id,
        ),
        EvidenceEntityRef(
            ref=f"execution:{ex.id}",
            entity_type="execution",
            entity_id=ex.id,
            label=ex.status,
        ),
        EvidenceEntityRef(
            ref=f"experiment:{ex.experiment_id}",
            entity_type="experiment",
            entity_id=ex.experiment_id,
            label=exp.source if exp else "unknown",
        ),
    ]
    if scanner is not None:
        entities.append(
            EvidenceEntityRef(
                ref=f"scanner:{scanner.id}",
                entity_type="scanner",
                entity_id=scanner.id,
                label=scanner.name,
            )
        )
    if wf is not None:
        entities.append(
            EvidenceEntityRef(
                ref=f"workflow:{wf.id}",
                entity_type="workflow",
                entity_id=wf.id,
                label=redact_secrets(wf.source_repo or f"wf-{wf.id}"),
            )
        )

    part_literal = (
        "B" if wf and wf.part == "B" else ("synthetic" if wf and wf.part == "synthetic" else "A")
    )
    scope = ScopeMetadata(
        scope_ref=f"scope:finding:{finding.id}",
        part=part_literal,
        experiment_id=ex.experiment_id,
        ground_truth_status=gt_status,
    )
    items = [
        EvidenceItem(
            item_id=f"item:finding:{finding.id}",
            kind="finding_and_execution_evidence",
            entity_ref=f"finding:{finding.id}",
            untrusted=True,
            data={
                "finding_id": finding.id,
                "scanner_name": scanner.name if scanner else None,
                "scanner_version": scanner.version if scanner else None,
                "rule_id": finding.rule_id,
                "mapped_class": finding.mapped_class,
                "file": sanitize_untrusted_text(finding.file, "finding_file"),
                "line_start": finding.line_start,
                "line_end": finding.line_end,
                "severity": finding.severity,
                "message": sanitize_untrusted_text(finding.message, "finding_message"),
                "execution_status": ex.status,
                "raw_output_hash": ex.raw_output_hash,
                "yaml_excerpt": excerpt_wrapped,
            },
        )
    ]
    return _finalize_bundle(
        EvidenceBundle(
            explanation_type="finding",
            context=ctx.model_dump(),
            provenance=wf_prov,
            scope=scope,
            entities=entities,
            evidence_items=items,
            limitations=limitations,
            truncated=truncated,
        )
    )


def build_detection_miss_evidence(
    db: Session, ctx: DetectionMissEvidenceContext
) -> EvidenceBundle:
    if ctx.tolerance not in ALLOWED_TOLERANCES:
        raise EvidenceError("invalid_context", 422, f"Unsupported tolerance: {ctx.tolerance}")
    case = db.get(Case, ctx.case_id)
    scanner = db.get(Scanner, ctx.scanner_id)
    if case is None or scanner is None:
        raise EvidenceError("record_not_found", 404, "Case or scanner not found.")
    wf = db.get(Workflow, case.workflow_id)
    prov = classify_workflow_provenance(wf)
    assert_ai_evidence_allowed(prov)

    eval_data = get_case_evaluation(
        db, case_id=case.id, scanner_id=scanner.id, tolerance=ctx.tolerance
    )
    matches = eval_data.get("matches") or []
    if not matches:
        raise EvidenceError(
            "missing_execution",
            404,
            (
                f"No match/execution record for case {case.id}, "
                f"scanner {scanner.id}, tolerance {ctx.tolerance}."
            ),
        )
    m = matches[0]
    exp = db.get(Experiment, m["experiment_id"])
    exp_prov = classify_experiment_provenance(db, exp)
    assert_ai_evidence_allowed(exp_prov)

    hard_v = db.get(Variant, case.hardened_variant_id)
    mut_v = db.get(Variant, case.mutant_variant_id)
    diff_txt = _unified_diff(
        _read_variant_text(hard_v), _read_variant_text(mut_v), "hardened.yml", "mutant.yml"
    )
    diff_wrapped, truncated = _bound_untrusted_excerpt(diff_txt, label=f"case:{case.id}:diff")

    mut_exec_id = m.get("mutant_execution_id")
    findings: list[Finding] = []
    if mut_exec_id:
        f_rows = db.scalars(
            select(Finding)
            .where(Finding.execution_id == mut_exec_id)
            .order_by(Finding.id.asc())
            .limit(MAX_FINDINGS + 1)
        ).all()
        if len(f_rows) > MAX_FINDINGS:
            truncated = True
        findings = f_rows[:MAX_FINDINGS]

    cap = db.get(Capability, (scanner.id, case.weakness_class))
    rule_mappings = db.scalars(
        select(RuleMapping)
        .where(RuleMapping.scanner_id == scanner.id)
        .order_by(RuleMapping.rule_id.asc(), RuleMapping.weakness_class.asc())
        .limit(MAX_CASES)
    ).all()

    entities = [
        EvidenceEntityRef(
            ref=f"case:{case.id}",
            entity_type="case",
            entity_id=case.id,
            label=f"{case.weakness_class}/{case.operator_id}",
        ),
        EvidenceEntityRef(
            ref=f"scanner:{scanner.id}",
            entity_type="scanner",
            entity_id=scanner.id,
            label=scanner.name,
        ),
        EvidenceEntityRef(
            ref=f"match:{m['id']}",
            entity_type="match",
            entity_id=m["id"],
            label=m["outcome"],
        ),
        EvidenceEntityRef(
            ref=f"experiment:{m['experiment_id']}",
            entity_type="experiment",
            entity_id=m["experiment_id"],
            label=exp.source if exp else "benchmark",
        ),
    ]
    if mut_exec_id:
        entities.append(
            EvidenceEntityRef(
                ref=f"execution:{mut_exec_id}",
                entity_type="execution",
                entity_id=mut_exec_id,
                label=str(m.get("mutant_status")),
            )
        )
    for f in findings:
        entities.append(
            EvidenceEntityRef(
                ref=f"finding:{f.id}",
                entity_type="finding",
                entity_id=f.id,
                label=f.rule_id,
            )
        )

    gt_status: GroundTruthStatus = (
        "available"
        if case.review_status == "accepted"
        else ("needs_review" if case.review_status == "needs_review" else "custom_unvalidated")
    )
    limitations: list[str] = []
    if not m.get("evaluable") or m.get("outcome") == "unsupported":
        limitations.append(
            f"Scanner {scanner.name} is not evaluable for {case.weakness_class} "
            "(unsupported capability, not a detection miss)."
        )
    if m.get("outcome") == "failed_or_timed_out" or m.get("mutant_status") in (
        "failed",
        "timed_out",
        "incomplete",
        "skipped",
    ):
        limitations.append(
            "Scanner execution failed, timed out, or did not complete; "
            "this is an execution failure, not a confirmed detection miss."
        )
    if gt_status != "available":
        limitations.append(
            f"Case review_status is {case.review_status!r}; not included in primary metrics."
        )
    limitations.append(
        "Evidence reflects deterministic match/execution state only; "
        "do not speculate on unverified internal scanner causes."
    )

    scope = ScopeMetadata(
        scope_ref=f"scope:case:{case.id}:scanner:{scanner.id}:{ctx.tolerance}",
        part="synthetic" if wf and wf.part == "synthetic" else "A",
        experiment_id=m["experiment_id"],
        tolerance=ctx.tolerance,
        ground_truth_status=gt_status,
        metric_definitions=["differential_detection", "match_outcome"],
    )
    items = [
        EvidenceItem(
            item_id=f"item:detection_miss:{case.id}:{scanner.id}",
            kind="detection_miss_evidence",
            entity_ref=f"match:{m['id']}",
            untrusted=True,
            data={
                "match": m,
                "capability_level": cap.level if cap else "no",
                "capability_rule_ids": cap.rule_ids if cap else [],
                "rule_mappings": [
                    {"rule_id": rm.rule_id, "class": rm.weakness_class} for rm in rule_mappings
                ],
                "mutant_findings": [
                    {
                        "id": f.id,
                        "rule_id": f.rule_id,
                        "mapped_class": f.mapped_class,
                        "line_start": f.line_start,
                        "line_end": f.line_end,
                        "message": sanitize_untrusted_text(f.message, f"finding:{f.id}:msg"),
                    }
                    for f in findings
                ],
                "diff": diff_wrapped,
            },
        )
    ]
    return _finalize_bundle(
        EvidenceBundle(
            explanation_type="detection_miss",
            context=ctx.model_dump(),
            provenance=prov,
            scope=scope,
            entities=entities,
            evidence_items=items,
            limitations=limitations,
            truncated=truncated,
        )
    )


def _resolve_experiment(db: Session, *, scope: str, experiment_id: int | None) -> Experiment:
    if experiment_id is not None:
        exp = db.get(Experiment, experiment_id)
        if exp is None:
            raise EvidenceError("record_not_found", 404, f"Experiment {experiment_id} not found.")
        return exp
    if scope == "part_a":
        exp = db.scalars(
            select(Experiment).where(part_a_benchmark_predicate()).order_by(Experiment.id.desc())
        ).first()
    else:
        exp = db.scalars(
            select(Experiment)
            .where(Experiment.source == "benchmark", Experiment.manifest["part"].astext == "B")
            .order_by(Experiment.id.desc())
        ).first()
    if exp is None:
        raise EvidenceError("record_not_found", 404, f"No {scope} benchmark experiment found.")
    return exp


def _validate_experiment_scope(exp: Experiment, scope: str) -> None:
    if exp.source != "benchmark":
        raise EvidenceError(
            "incompatible_scope",
            409,
            f"Experiment {exp.id} has source {exp.source!r}; benchmark scope required.",
        )
    is_part_b = isinstance(exp.manifest, dict) and exp.manifest.get("part") == "B"
    if scope == "part_a" and is_part_b:
        raise EvidenceError(
            "incompatible_scope", 409, f"Experiment {exp.id} belongs to Part B, not Part A."
        )
    if scope == "part_b" and not is_part_b:
        raise EvidenceError(
            "incompatible_scope", 409, f"Experiment {exp.id} does not belong to Part B."
        )


def build_metrics_evidence(db: Session, ctx: MetricsEvidenceContext) -> EvidenceBundle:
    if ctx.tolerance not in ALLOWED_TOLERANCES:
        raise EvidenceError("invalid_context", 422, f"Unsupported tolerance: {ctx.tolerance}")
    exp = _resolve_experiment(db, scope=ctx.scope, experiment_id=ctx.experiment_id)
    prov = classify_experiment_provenance(db, exp)
    assert_ai_evidence_allowed(prov)
    _validate_experiment_scope(exp, ctx.scope)

    metrics_list: list[MetricEvidence] = []
    entities: list[EvidenceEntityRef] = [
        EvidenceEntityRef(
            ref=f"experiment:{exp.id}",
            entity_type="experiment",
            entity_id=exp.id,
            label=exp.source,
        )
    ]
    limitations: list[str] = []

    if ctx.scope == "part_a":
        raw = compute_benchmark_metrics(
            db,
            experiment_id=exp.id,
            tolerance=ctx.tolerance,
            replicates=DEFAULT_BOOTSTRAP_REPLICATES,
        )
        scope_ref = f"scope:part_a:exp:{exp.id}:{ctx.tolerance}"
        for idx, row in enumerate(raw.get("recall") or []):
            s_ref = f"scanner:{row['scanner_id']}"
            metrics_list.append(
                MetricEvidence(
                    metric_id=f"metric:recall:{idx}",
                    name="recall",
                    value=row.get("recall"),
                    numerator=row.get("tp"),
                    denominator=row.get("denominator"),
                    scope_ref=scope_ref,
                    entity_ref=s_ref,
                    weakness_class=row.get("weakness_class"),
                )
            )
        if raw.get("unexecuted_scanners"):
            unexec = ", ".join(raw["unexecuted_scanners"])
            limitations.append(f"Unexecuted scanners excluded: {unexec}.")
        scope_meta = ScopeMetadata(
            scope_ref=scope_ref,
            part="A",
            experiment_id=exp.id,
            tolerance=ctx.tolerance,
            ground_truth_status="available",
            metric_definitions=[
                "recall",
                "wilson_95",
                "cluster_bootstrap",
                "twin_control_pass",
                "jaccard_overlap",
            ],
        )
    else:
        raw = compute_part_b_metrics(db, experiment_id=exp.id)
        scope_ref = f"scope:part_b:exp:{exp.id}"
        for s_name, s_data in (raw.get("scanners") or {}).items():
            s_ref = f"scanner:{s_data['scanner_id']}"
            metrics_list.append(
                MetricEvidence(
                    metric_id=f"metric:finding_count:{s_name}",
                    name="finding_count",
                    value=s_data.get("finding_count"),
                    scope_ref=scope_ref,
                    entity_ref=s_ref,
                )
            )
        limitations.append(PART_B_CAPTION)
        scope_meta = ScopeMetadata(
            scope_ref=scope_ref,
            part="B",
            experiment_id=exp.id,
            ground_truth_status="not_applicable",
            metric_definitions=[
                "finding_count",
                "coverage_by_class",
                "pairwise_workflow_jaccard",
                "execution_reliability",
            ],
        )

    sc_rows = db.scalars(select(Scanner).order_by(Scanner.id.asc())).all()
    for sc in sc_rows:
        entities.append(
            EvidenceEntityRef(
                ref=f"scanner:{sc.id}", entity_type="scanner", entity_id=sc.id, label=sc.name
            )
        )

    if ctx.scope == "part_a":
        compact_data, omitted_sections, is_partial = compact_part_a_metrics(raw)
    else:
        compact_data, omitted_sections, is_partial = compact_part_b_metrics(raw)
    if omitted_sections:
        limitations.append(
            "Compact metrics projection omitted oversized subsections: "
            + ", ".join(omitted_sections)
            + "."
        )

    return _finalize_bundle(
        EvidenceBundle(
            explanation_type="metrics",
            context=ctx.model_dump(),
            provenance=prov,
            scope=scope_meta,
            entities=entities,
            metrics=metrics_list,
            evidence_items=[
                EvidenceItem(
                    item_id=f"item:metrics:{ctx.scope}:{exp.id}",
                    kind="deterministic_metrics_snapshot",
                    entity_ref=f"experiment:{exp.id}",
                    untrusted=False,
                    data=compact_data,
                )
            ],
            limitations=limitations,
            truncated=is_partial,
        )
    )


def build_comparison_evidence(db: Session, ctx: ComparisonEvidenceContext) -> EvidenceBundle:
    if ctx.tolerance not in ALLOWED_TOLERANCES:
        raise EvidenceError("invalid_context", 422, f"Unsupported tolerance: {ctx.tolerance}")
    unique_ids = sorted(set(ctx.scanner_ids))
    if len(unique_ids) < 2 or len(unique_ids) > MAX_SCANNERS:
        raise EvidenceError(
            "unsupported_comparison", 409, "Comparison requires 2 to 8 distinct scanner IDs."
        )

    scanners = db.scalars(
        select(Scanner).where(Scanner.id.in_(unique_ids)).order_by(Scanner.id.asc())
    ).all()
    if len(scanners) != len(unique_ids):
        raise EvidenceError(
            "record_not_found", 404, "One or more requested scanner_ids do not exist."
        )

    exp = _resolve_experiment(db, scope=ctx.scope, experiment_id=ctx.experiment_id)
    prov = classify_experiment_provenance(db, exp)
    assert_ai_evidence_allowed(prov)
    _validate_experiment_scope(exp, ctx.scope)

    cap_rows = db.scalars(
        select(Capability)
        .where(Capability.scanner_id.in_(unique_ids))
        .order_by(Capability.scanner_id.asc(), Capability.weakness_class.asc())
    ).all()
    cap_payload = [
        {"scanner_id": c.scanner_id, "weakness_class": c.weakness_class, "level": c.level}
        for c in cap_rows
    ]

    limitations = [
        "Comparisons are strictly scoped to the selected experiment, metric, and "
        "capability table; never infer a universal ranking."
    ]
    entities: list[EvidenceEntityRef] = [
        EvidenceEntityRef(
            ref=f"experiment:{exp.id}",
            entity_type="experiment",
            entity_id=exp.id,
            label=exp.source,
        ),
        *[
            EvidenceEntityRef(
                ref=f"scanner:{s.id}", entity_type="scanner", entity_id=s.id, label=s.name
            )
            for s in scanners
        ],
    ]
    metrics_list: list[MetricEvidence] = []
    scanner_names = {s.name for s in scanners}

    if ctx.scope == "part_a":
        raw = compute_benchmark_metrics(
            db,
            experiment_id=exp.id,
            tolerance=ctx.tolerance,
            replicates=DEFAULT_BOOTSTRAP_REPLICATES,
        )
        scope_ref = f"scope:comparison:part_a:exp:{exp.id}:{ctx.tolerance}"
        filtered_recall = [
            r for r in (raw.get("recall") or []) if r["scanner_id"] in unique_ids
        ]
        filtered_twin = [
            t for t in (raw.get("twin_control") or []) if t["scanner_id"] in unique_ids
        ]
        missing_exec = [n for n in (raw.get("unexecuted_scanners") or []) if n in scanner_names]
        if missing_exec:
            limitations.append(
                f"Selected scanners with missing execution coverage: {', '.join(missing_exec)}."
            )
        for idx, row in enumerate(filtered_recall):
            metrics_list.append(
                MetricEvidence(
                    metric_id=f"metric:cmp_recall:{idx}",
                    name="recall",
                    value=row.get("recall"),
                    numerator=row.get("tp"),
                    denominator=row.get("denominator"),
                    scope_ref=scope_ref,
                    entity_ref=f"scanner:{row['scanner_id']}",
                    weakness_class=row.get("weakness_class"),
                )
            )
        comp_payload: dict[str, Any] = {
            "part": "A",
            "experiment_id": exp.id,
            "tolerance": ctx.tolerance,
            "scanner_ids": unique_ids,
            "recall": filtered_recall,
            "twin_control": filtered_twin,
            "unexecuted_scanners": missing_exec,
            "capabilities": cap_payload,
        }
        scope_meta = ScopeMetadata(
            scope_ref=scope_ref,
            part="A",
            experiment_id=exp.id,
            tolerance=ctx.tolerance,
            ground_truth_status="available",
            metric_definitions=["recall", "twin_control_pass"],
        )
    else:
        raw = compute_part_b_metrics(db, experiment_id=exp.id)
        scope_ref = f"scope:comparison:part_b:exp:{exp.id}"
        sc_map = {
            name: val
            for name, val in (raw.get("scanners") or {}).items()
            if val.get("scanner_id") in unique_ids
        }
        for name, val in sc_map.items():
            metrics_list.append(
                MetricEvidence(
                    metric_id=f"metric:cmp_findings:{name}",
                    name="finding_count",
                    value=val.get("finding_count"),
                    scope_ref=scope_ref,
                    entity_ref=f"scanner:{val['scanner_id']}",
                )
            )
        limitations.append(PART_B_CAPTION)
        comp_payload = {
            "part": "B",
            "experiment_id": exp.id,
            "scanner_ids": unique_ids,
            "scanners": sc_map,
            "capabilities": cap_payload,
        }
        scope_meta = ScopeMetadata(
            scope_ref=scope_ref,
            part="B",
            experiment_id=exp.id,
            ground_truth_status="not_applicable",
            metric_definitions=["finding_count", "coverage_by_class", "execution_reliability"],
        )

    compact_comp, comp_omitted, comp_partial = compact_comparison_payload(comp_payload)
    if comp_omitted:
        limitations.append(
            "Compact comparison projection omitted oversized subsections: "
            + ", ".join(comp_omitted)
            + "."
        )

    return _finalize_bundle(
        EvidenceBundle(
            explanation_type="comparison",
            context=ctx.model_dump(),
            provenance=prov,
            scope=scope_meta,
            entities=entities,
            metrics=metrics_list,
            evidence_items=[
                EvidenceItem(
                    item_id=f"item:comparison:{ctx.scope}:{exp.id}",
                    kind="scoped_scanner_comparison",
                    entity_ref=f"experiment:{exp.id}",
                    untrusted=False,
                    data=compact_comp,
                )
            ],
            limitations=limitations,
            truncated=comp_partial,
        )
    )


def retrieve_evidence(
    db: Session,
    explanation_type: ExplanationType,
    raw_context: dict[str, Any],
) -> EvidenceBundle:
    """Validate context and dispatch to the allowlisted read-only evidence builder."""
    if not isinstance(raw_context, dict):
        raise EvidenceError("invalid_context", 422, "Evidence context must be a JSON object.")
    try:
        if explanation_type == "workflow":
            return build_workflow_evidence(db, WorkflowEvidenceContext(**raw_context))
        if explanation_type == "mutation":
            return build_mutation_evidence(db, MutationEvidenceContext(**raw_context))
        if explanation_type == "finding":
            return build_finding_evidence(db, FindingEvidenceContext(**raw_context))
        if explanation_type == "detection_miss":
            return build_detection_miss_evidence(db, DetectionMissEvidenceContext(**raw_context))
        if explanation_type == "metrics":
            return build_metrics_evidence(db, MetricsEvidenceContext(**raw_context))
        if explanation_type == "comparison":
            return build_comparison_evidence(db, ComparisonEvidenceContext(**raw_context))
    except ValidationError as exc:
        raise EvidenceError(
            "invalid_context", 422, "Invalid evidence context.", {"errors": exc.errors()}
        ) from exc
    raise EvidenceError(
        "unsupported_explanation_type",
        400,
        f"Unsupported explanation_type: {explanation_type!r}",
    )
