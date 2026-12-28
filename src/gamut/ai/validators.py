"""Mandatory six-category validation for Phase 2 AI explanations."""

from __future__ import annotations

import json
import math
import re
from typing import Any

from pydantic import ValidationError

from gamut.ai.schemas import (
    EvidenceBundle,
    MetricEvidence,
    ProviderExplanationOutput,
    RenderedMetricClaim,
    ValidationCategoryResult,
    ValidationReport,
)

MAX_PROVIDER_OUTPUT_BYTES = 32768

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE | re.MULTILINE)
_REF_TOKEN_RE = re.compile(
    r"\b(?:workflow|variant|case|execution|finding|scanner|experiment|match|capability):\d+\b"
)
_ITEM_SCOPE_RE = re.compile(r"\b(?:item|metric|scope):[A-Za-z0-9_:.-]+\b")
_VERSION_DATE_RE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|v?\d+\.\d+\.\d+)\b")
_SCI_NUM_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(%?)"
)

_PART_B_FORBIDDEN_RE = re.compile(
    r"\b(?:true positive|false negative|false positive|benchmark recall|"
    r"recall is|ground truth confirms|confirmed vulnerability)\b",
    re.IGNORECASE,
)
_NEGATION_RE = re.compile(
    r"\b(?:no|not|without|cannot|unable|unavailable|not_applicable|never)\b",
    re.IGNORECASE,
)
_UNIVERSAL_RANKING_RE = re.compile(
    r"\b(?:universally best|best overall|overall best(?:\s+scanner)?|ranked\s*#?\s*1\b|"
    r"superior across all|overall winner|"
    r"always outperforms|outperforms every other|universally superior|"
    r"no other scanner performs better|best for every workflow|"
    r"apply to all github actions workflows|applies to all workflows|"
    r"benchmark-wide superiority|proves benchmark-wide)\b",
    re.IGNORECASE,
)
_CONFIRMED_GT_RE = re.compile(
    r"\b(?:confirmed ground truth|verified true positive|confirmed vulnerability|"
    r"proven true positive)\b",
    re.IGNORECASE,
)
_FALSE_MISS_RE = re.compile(
    r"\b(?:confirmed miss|confirmed detection miss|scanner missed|"
    r"missed the vulnerability|failed to detect|overlooked the case|"
    r"overlooked the vulnerability)\b",
    re.IGNORECASE,
)
_MISS_NEGATION_RE = re.compile(
    r"\b(?:not a confirmed|cannot be established|cannot establish|"
    r"not established|not confirmed|rather than a confirmed)\b",
    re.IGNORECASE,
)

_ID_KEYS = frozenset({
    "id",
    "workflow_id",
    "variant_id",
    "case_id",
    "execution_id",
    "finding_id",
    "experiment_id",
    "scanner_id",
    "matched_finding_id",
    "hardened_execution_id",
    "twin_execution_id",
    "mutant_execution_id",
    "hardened_matching_finding_id",
    "twin_matching_finding_id",
})
_UNTRUSTED_TEXT_KEYS = frozenset({
    "excerpt",
    "diff",
    "message",
    "original_value",
    "mutated_value",
    "explanation",
    "source_repo",
    "path",
    "expected_file",
    "file",
    "region",
})


def _strip_ref_tokens(text: str, bundle: EvidenceBundle) -> str:
    cleaned = _REF_TOKEN_RE.sub(" ", text)
    cleaned = _ITEM_SCOPE_RE.sub(" ", cleaned)
    cleaned = _VERSION_DATE_RE.sub(" ", cleaned)
    for ent in bundle.entities:
        if ent.label:
            cleaned = cleaned.replace(ent.label, " ")
    return cleaned


def _extract_nums_with_pct(text: str) -> list[tuple[float, bool]]:
    out: list[tuple[float, bool]] = []
    for raw_num, pct in _SCI_NUM_RE.findall(text):
        try:
            val = float(raw_num)
            if math.isfinite(val):
                out.append((val, pct == "%"))
        except ValueError:
            continue
    return out


def _collect_scoped_numbers(
    data: Any,
    *,
    _out: set[float] | None = None,
    _key: str | None = None,
) -> set[float]:
    """Collect deterministic numbers from non-ID, non-untrusted-text fields."""
    out = _out if _out is not None else set()
    if _key in _ID_KEYS or _key in _UNTRUSTED_TEXT_KEYS:
        return out
    if isinstance(data, bool):
        return out
    if isinstance(data, (int, float)) and math.isfinite(float(data)):
        out.add(float(data))
        return out
    if isinstance(data, dict):
        for k, v in data.items():
            _collect_scoped_numbers(v, _out=out, _key=str(k))
    elif isinstance(data, list):
        for item in data:
            _collect_scoped_numbers(item, _out=out, _key=_key)
    return out


def _number_matches_allowed(
    num: float, is_pct: bool, allowed: set[float], *, allow_pct_scale: bool = True
) -> bool:
    if is_pct:
        # e.g. "80%" -> 0.8 or 80.0
        for cand in allowed:
            if allow_pct_scale and 0.0 <= cand <= 1.0:
                if math.isclose(num, cand * 100.0, rel_tol=0.0, abs_tol=0.05):
                    return True
            elif math.isclose(num, cand, rel_tol=0.0, abs_tol=0.05):
                return True
        return False
    for cand in allowed:
        if float(cand).is_integer() and float(num).is_integer():
            if int(num) == int(cand):
                return True
        elif math.isclose(num, cand, rel_tol=0.0, abs_tol=1e-4):
            return True
    return False


def _parse_provider_output(
    raw_text: str,
) -> tuple[ProviderExplanationOutput | None, list[str]]:
    encoded = raw_text.encode("utf-8", errors="replace")
    if len(encoded) > MAX_PROVIDER_OUTPUT_BYTES:
        return None, [
            f"Provider output exceeds maximum size ({len(encoded)} > {MAX_PROVIDER_OUTPUT_BYTES})."
        ]
    cleaned = _JSON_FENCE_RE.sub("", raw_text).strip()
    obj: Any = None
    try:
        obj = json.loads(cleaned)
    except ValueError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                obj = json.loads(cleaned[start : end + 1])
            except ValueError:
                obj = None
    if not isinstance(obj, dict):
        return None, ["Provider output is not a valid JSON object."]
    try:
        parsed = ProviderExplanationOutput.model_validate(obj)
        return parsed, []
    except ValidationError as exc:
        return None, [f"Schema validation error: {err['msg']}" for err in exc.errors()[:5]]


def _validate_citations(
    parsed: ProviderExplanationOutput, bundle: EvidenceBundle
) -> list[str]:
    errors: list[str] = []
    allowed_refs = set(bundle.evidence_refs)
    for claim in parsed.claims:
        if len(claim.cited_refs) != len(set(claim.cited_refs)):
            errors.append(f"Claim {claim.claim_id}: duplicate cited_refs.")
        for ref in claim.cited_refs:
            if ref not in allowed_refs:
                errors.append(f"Claim {claim.claim_id}: fabricated or out-of-scope ref {ref!r}.")
        for eref in claim.entity_refs:
            if eref not in allowed_refs:
                errors.append(
                    f"Claim {claim.claim_id}: cited entity_ref {eref!r} not in bundle."
                )
    return errors


def _validate_entities(
    parsed: ProviderExplanationOutput, bundle: EvidenceBundle
) -> list[str]:
    errors: list[str] = []
    entity_refs = {e.ref for e in bundle.entities}
    for claim in parsed.claims:
        for eref in claim.entity_refs:
            if eref not in entity_refs:
                errors.append(f"Claim {claim.claim_id}: unknown entity_ref {eref!r}.")
        for tok in _REF_TOKEN_RE.findall(claim.statement):
            if tok not in entity_refs:
                errors.append(f"Claim {claim.claim_id}: out-of-context entity {tok!r}.")
    for tok in _REF_TOKEN_RE.findall(parsed.summary):
        if tok not in entity_refs:
            errors.append(f"Summary references out-of-context entity {tok!r}.")
    return errors


def _split_clauses(text: str) -> list[str]:
    return [c.strip() for c in re.split(r"[.;\n]+|\band\b", text) if c.strip()]


def _validate_scope(
    parsed: ProviderExplanationOutput, bundle: EvidenceBundle
) -> list[str]:
    errors: list[str] = []
    all_texts = [
        parsed.summary,
        *(c.statement for c in parsed.claims),
        *parsed.limitations_acknowledged,
        *([parsed.uncertainty] if parsed.uncertainty else []),
    ]

    for txt in all_texts:
        if _UNIVERSAL_RANKING_RE.search(txt):
            errors.append(
                "Scope violation: unsupported universal ranking or cross-corpus claim."
            )

    if bundle.scope.part == "B":
        for txt in all_texts:
            for clause in _split_clauses(txt):
                if _PART_B_FORBIDDEN_RE.search(clause) and not _NEGATION_RE.search(clause):
                    errors.append(
                        "Part B scope violation: cannot assert benchmark accuracy or ground truth."
                    )

    if bundle.scope.ground_truth_status in (
        "missing",
        "not_applicable",
        "needs_review",
        "custom_unvalidated",
    ):
        for txt in all_texts:
            for clause in _split_clauses(txt):
                if _CONFIRMED_GT_RE.search(clause) and not _NEGATION_RE.search(clause):
                    errors.append(
                        "Scope violation: unverified/native finding labelled "
                        "confirmed ground truth."
                    )

    if bundle.explanation_type == "detection_miss" and bundle.evidence_items:
        match_data = bundle.evidence_items[0].data.get("match") or {}
        outcome = match_data.get("outcome")
        m_status = match_data.get("mutant_status")
        if outcome in ("failed_or_timed_out", "unsupported") or m_status in (
            "failed",
            "timed_out",
            "incomplete",
            "skipped",
        ):
            for txt in all_texts:
                if _FALSE_MISS_RE.search(txt) and not _MISS_NEGATION_RE.search(txt):
                    errors.append(
                        f"Scope violation: {outcome}/{m_status} cannot be labelled "
                        "a confirmed miss."
                    )
    return errors


def _validate_metric_associations_and_numbers(
    parsed: ProviderExplanationOutput, bundle: EvidenceBundle
) -> tuple[list[str], list[str], list[RenderedMetricClaim]]:
    num_errors: list[str] = []
    assoc_errors: list[str] = []
    rendered: list[RenderedMetricClaim] = []

    metrics_by_id: dict[str, MetricEvidence] = {}
    duplicate_metric_ids: set[str] = set()
    for m in bundle.metrics:
        if m.metric_id in metrics_by_id:
            duplicate_metric_ids.add(m.metric_id)
        metrics_by_id[m.metric_id] = m

    items_by_id = {item.item_id: item for item in bundle.evidence_items}
    summary_allowed: set[float] = set()

    for claim in parsed.claims:
        if claim.claim_type == "metric_statement" and claim.metric_ref is None:
            assoc_errors.append(
                f"Claim {claim.claim_id}: metric_statement requires metric_ref."
            )
            continue

        claim_allowed: set[float] = set()
        if claim.metric_ref is not None:
            mref = claim.metric_ref
            if mref.metric_id in duplicate_metric_ids:
                assoc_errors.append(
                    f"Claim {claim.claim_id}: ambiguous duplicate metric_id {mref.metric_id!r}."
                )
                continue
            met = metrics_by_id.get(mref.metric_id)
            if met is None:
                assoc_errors.append(
                    f"Claim {claim.claim_id}: unknown metric_id {mref.metric_id!r}."
                )
                continue

            if mref.metric_id not in claim.cited_refs:
                assoc_errors.append(
                    f"Claim {claim.claim_id}: metric_id {mref.metric_id!r} must be in cited_refs."
                )
            if mref.metric_name != met.name:
                assoc_errors.append(
                    f"Claim {claim.claim_id}: metric_name {mref.metric_name!r} != {met.name!r}."
                )

            # P2-F01: Strict fail-closed association for all applicable dimensions
            if met.entity_ref and met.entity_ref.startswith("scanner:"):
                expected_sid = int(met.entity_ref.split(":", 1)[1])
                if mref.scanner_id != expected_sid:
                    assoc_errors.append(
                        f"Claim {claim.claim_id}: scanner_id {mref.scanner_id} != {expected_sid}."
                    )
            elif mref.scanner_id is not None:
                assoc_errors.append(
                    f"Claim {claim.claim_id}: aggregate metric cannot specify scanner_id."
                )

            if bundle.scope.experiment_id is not None:
                if mref.experiment_id != bundle.scope.experiment_id:
                    assoc_errors.append(
                        f"Claim {claim.claim_id}: experiment_id {mref.experiment_id} != "
                        f"{bundle.scope.experiment_id}."
                    )
            elif mref.experiment_id is not None:
                assoc_errors.append(
                    f"Claim {claim.claim_id}: fabricated experiment_id {mref.experiment_id}."
                )

            if bundle.scope.tolerance is not None:
                if mref.tolerance != bundle.scope.tolerance:
                    assoc_errors.append(
                        f"Claim {claim.claim_id}: tolerance {mref.tolerance!r} != "
                        f"{bundle.scope.tolerance!r}."
                    )
            elif mref.tolerance is not None:
                assoc_errors.append(
                    f"Claim {claim.claim_id}: fabricated tolerance {mref.tolerance!r}."
                )

            if met.weakness_class is not None:
                if mref.weakness_class != met.weakness_class:
                    assoc_errors.append(
                        f"Claim {claim.claim_id}: weakness_class {mref.weakness_class!r} != "
                        f"{met.weakness_class!r}."
                    )
            elif mref.weakness_class is not None:
                assoc_errors.append(
                    f"Claim {claim.claim_id}: fabricated weakness_class {mref.weakness_class!r}."
                )

            # Numerical validation of structured metric_ref.claimed_value
            if mref.claimed_value is not None:
                if met.value is None:
                    num_errors.append(
                        f"Claim {claim.claim_id}: undefined metric {met.metric_id} "
                        f"cannot be reported as {mref.claimed_value}."
                    )
                elif isinstance(met.value, int) and not isinstance(met.value, bool):
                    if (
                        isinstance(mref.claimed_value, bool)
                        or mref.claimed_value != met.value
                    ):
                        num_errors.append(
                            f"Claim {claim.claim_id}: integer count {mref.claimed_value} != "
                            f"{met.value}."
                        )
                else:
                    auth_f = float(met.value)
                    claim_f = float(mref.claimed_value)
                    pct_ok = 0.0 <= auth_f <= 1.0 and math.isclose(
                        claim_f, auth_f * 100.0, rel_tol=0.0, abs_tol=0.05
                    )
                    if not (
                        math.isclose(claim_f, auth_f, rel_tol=0.0, abs_tol=1e-4) or pct_ok
                    ):
                        num_errors.append(
                            f"Claim {claim.claim_id}: claimed_value {mref.claimed_value} != "
                            f"{met.value}."
                        )

            if met.value is not None and not isinstance(met.value, bool):
                claim_allowed.add(float(met.value))
            if met.numerator is not None:
                claim_allowed.add(float(met.numerator))
            if met.denominator is not None:
                claim_allowed.add(float(met.denominator))

            rendered.append(
                RenderedMetricClaim(
                    metric_id=met.metric_id,
                    metric_name=met.name,
                    scanner_id=(
                        int(met.entity_ref.split(":", 1)[1])
                        if met.entity_ref and met.entity_ref.startswith("scanner:")
                        else None
                    ),
                    experiment_id=bundle.scope.experiment_id,
                    tolerance=bundle.scope.tolerance,
                    weakness_class=met.weakness_class,
                    authoritative_value=met.value,
                    numerator=met.numerator,
                    denominator=met.denominator,
                    source=met.source,
                )
            )
        else:
            # Non-metric claim: only numbers from its own cited EvidenceItems/Metrics (no IDs!)
            for ref in claim.cited_refs:
                if ref in items_by_id:
                    _collect_scoped_numbers(items_by_id[ref].data, _out=claim_allowed)
                elif ref in metrics_by_id:
                    m = metrics_by_id[ref]
                    if m.value is not None and not isinstance(m.value, bool):
                        claim_allowed.add(float(m.value))
                    if m.numerator is not None:
                        claim_allowed.add(float(m.numerator))
                    if m.denominator is not None:
                        claim_allowed.add(float(m.denominator))

        # Check prose numbers in claim.statement against claim_allowed ONLY
        stripped_stmt = _strip_ref_tokens(claim.statement, bundle)
        for num, is_pct in _extract_nums_with_pct(stripped_stmt):
            if not _number_matches_allowed(num, is_pct, claim_allowed):
                num_errors.append(
                    f"{claim.claim_id}: unsupported numeric value {num}"
                    f"{'%' if is_pct else ''} for cited claim scope."
                )
        summary_allowed.update(claim_allowed)

    # Check summary numbers only against numbers grounded by the validated claims
    stripped_sum = _strip_ref_tokens(parsed.summary, bundle)
    for num, is_pct in _extract_nums_with_pct(stripped_sum):
        if not _number_matches_allowed(num, is_pct, summary_allowed):
            num_errors.append(
                f"summary: unsupported numeric value {num}"
                f"{'%' if is_pct else ''} not grounded in claims."
            )

    return num_errors, assoc_errors, rendered


def validate_explanation(
    raw_text: str,
    bundle: EvidenceBundle,
) -> tuple[ProviderExplanationOutput | None, list[RenderedMetricClaim], ValidationReport]:
    """Run all six mandatory validation categories; discard output on any failure."""
    parsed, schema_errors = _parse_provider_output(raw_text)
    if parsed is None:
        categories = [
            ValidationCategoryResult(category="schema", passed=False, errors=schema_errors),
            ValidationCategoryResult(category="citation", passed=False, errors=["Skipped."]),
            ValidationCategoryResult(category="numerical", passed=False, errors=["Skipped."]),
            ValidationCategoryResult(category="entity", passed=False, errors=["Skipped."]),
            ValidationCategoryResult(category="scope", passed=False, errors=["Skipped."]),
            ValidationCategoryResult(
                category="metric_association", passed=False, errors=["Skipped."]
            ),
        ]
        return None, [], ValidationReport(passed=False, categories=categories)

    citation_errors = _validate_citations(parsed, bundle)
    entity_errors = _validate_entities(parsed, bundle)
    scope_errors = _validate_scope(parsed, bundle)
    num_errors, assoc_errors, rendered = _validate_metric_associations_and_numbers(parsed, bundle)

    categories = [
        ValidationCategoryResult(category="schema", passed=True, errors=[]),
        ValidationCategoryResult(
            category="citation", passed=not citation_errors, errors=citation_errors
        ),
        ValidationCategoryResult(
            category="numerical", passed=not num_errors, errors=num_errors
        ),
        ValidationCategoryResult(
            category="entity", passed=not entity_errors, errors=entity_errors
        ),
        ValidationCategoryResult(
            category="scope", passed=not scope_errors, errors=scope_errors
        ),
        ValidationCategoryResult(
            category="metric_association", passed=not assoc_errors, errors=assoc_errors
        ),
    ]
    all_passed = all(c.passed for c in categories)
    report = ValidationReport(passed=all_passed, categories=categories)
    if not all_passed:
        return None, [], report
    return parsed, rendered, report
