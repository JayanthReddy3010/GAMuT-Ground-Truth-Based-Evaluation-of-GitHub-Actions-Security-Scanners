"""Orchestration of independent Phase 2 validators (§6.4)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from gamut.mutate.engine import MutationArtifact
from gamut.validate.predicates import evaluate_semantic_predicate
from gamut.validate.schema import parse_safe_yaml, validate_github_workflow_schema


@dataclass(frozen=True)
class ValidationCheck:
    """Single named validator outcome."""

    name: str
    passed: bool
    reason: str
    details: tuple[str, ...] = ()


@dataclass(frozen=True)
class ValidationReport:
    """Structured result of all five independent Phase 2 validators."""

    valid: bool
    review_status: str  # "pending" | "needs_review" | "rejected"
    checks: tuple[ValidationCheck, ...]
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a JSON-compatible dictionary for DB JSONB / API responses."""
        return {
            "valid": self.valid,
            "review_status": self.review_status,
            "checks": [asdict(c) for c in self.checks],
            "reasons": list(self.reasons),
        }


def _check_exact_diffs(artifact: MutationArtifact) -> ValidationCheck:
    if not artifact.diff_hardened_to_mutant.strip():
        return ValidationCheck("exact_diff", False, "empty_hardened_to_mutant_diff")
    if not artifact.diff_mutant_to_twin.strip():
        return ValidationCheck("exact_diff", False, "empty_mutant_to_twin_diff")
    if artifact.mutant_hash == artifact.twin_hash:
        return ValidationCheck("exact_diff", False, "mutant_and_twin_identical")
    if artifact.mutant_hash == artifact.hardened_hash:
        return ValidationCheck("exact_diff", False, "mutant_and_hardened_identical")
    return ValidationCheck("exact_diff", True, "ok")


def validate_mutation_artifact(
    artifact: MutationArtifact,
    schema_path: Path | None = None,
) -> ValidationReport:
    """Run all five independent validators on a MutationArtifact."""
    checks: list[ValidationCheck] = []
    reasons: list[str] = []

    # 1. Safe YAML parser check on all generated variants
    for label, text in (
        ("hardened", artifact.hardened_yaml),
        ("mutant", artifact.mutant_yaml),
        ("twin", artifact.twin_yaml),
    ):
        _, parse_res = parse_safe_yaml(text)
        if not parse_res.passed:
            checks.append(
                ValidationCheck(
                    f"safe_yaml_{label}", False, parse_res.reason, parse_res.errors
                )
            )
            reasons.append(f"safe_yaml_{label}:{parse_res.reason}")
        else:
            checks.append(ValidationCheck(f"safe_yaml_{label}", True, "ok"))

    # 2. Vendored GitHub Workflow JSON Schema validation
    for label, text in (
        ("hardened", artifact.hardened_yaml),
        ("mutant", artifact.mutant_yaml),
        ("twin", artifact.twin_yaml),
    ):
        schema_res = validate_github_workflow_schema(text, schema_path=schema_path)
        if not schema_res.passed:
            checks.append(
                ValidationCheck(
                    f"github_schema_{label}", False, schema_res.reason, schema_res.errors
                )
            )
            reasons.append(f"github_schema_{label}:{schema_res.reason}")
        else:
            checks.append(ValidationCheck(f"github_schema_{label}", True, "ok"))

    # 3. Exact diff & non-identity check
    diff_check = _check_exact_diffs(artifact)
    checks.append(diff_check)
    if not diff_check.passed:
        reasons.append(diff_check.reason)

    # 4 & 5. Semantic predicate & differential mutant=True / twin=False / hardened=False check
    mut_ok, mut_reason = evaluate_semantic_predicate(
        artifact.mutant_yaml, artifact.operator_id, artifact.target_path
    )
    twin_ok, twin_reason = evaluate_semantic_predicate(
        artifact.twin_yaml, artifact.operator_id, artifact.target_path
    )
    hard_ok, hard_reason = evaluate_semantic_predicate(
        artifact.hardened_yaml, artifact.operator_id, artifact.target_path
    )

    checks.append(ValidationCheck("semantic_predicate_mutant", mut_ok, mut_reason))
    checks.append(ValidationCheck("semantic_predicate_twin_absent", not twin_ok, twin_reason))
    checks.append(ValidationCheck("semantic_predicate_hardened_absent", not hard_ok, hard_reason))

    if not mut_ok:
        reasons.append(f"mutant_predicate_failed:{mut_reason}")
    if twin_ok:
        reasons.append(f"twin_still_vulnerable:{twin_reason}")
    if hard_ok:
        reasons.append(f"hardened_still_vulnerable:{hard_reason}")

    # Cross-file bundle check (§25)
    needs_review = False
    bundle_reason = artifact.bundle_check.reason or "ok"
    if not artifact.bundle_check.eligible:
        needs_review = True
        checks.append(ValidationCheck("bundle_dependency_check", False, bundle_reason))
        reasons.append(bundle_reason)
    else:
        checks.append(ValidationCheck("bundle_dependency_check", True, bundle_reason))

    structural_and_semantic_ok = all(
        c.passed for c in checks if c.name != "bundle_dependency_check"
    )
    if not structural_and_semantic_ok:
        review_status = "rejected"
    elif needs_review:
        review_status = "needs_review"
    else:
        review_status = "pending"

    return ValidationReport(
        valid=structural_and_semantic_ok and not needs_review,
        review_status=review_status,
        checks=tuple(checks),
        reasons=tuple(reasons),
    )
