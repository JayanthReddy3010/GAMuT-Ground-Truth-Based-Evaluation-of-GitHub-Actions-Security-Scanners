"""Cohen's kappa two-reviewer agreement calculation (§6.9, §6.10, §27.1)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from gamut.metrics.models import KappaQuestionResult

AUDIT_QUESTIONS: tuple[str, ...] = ("realistic", "weakness_present", "twin_clean")


@dataclass(frozen=True)
class AuditSummaryResult:
    """Two-reviewer audit agreement summary with completion lock (§27.1)."""

    status: str  # "completed" | "unavailable_pending_reviews"
    required_cases: int
    completed_paired_cases: int
    questions: dict[str, KappaQuestionResult]


def compute_audit_summary(
    *,
    paired_by_question: dict[str, list[tuple[str, str]]],
    required_cases: int,
) -> AuditSummaryResult:
    """Compute final kappa only when both reviewers completed all required_cases."""
    counts = [len(paired_by_question.get(q, [])) for q in AUDIT_QUESTIONS]
    completed = min(counts) if counts else 0
    if required_cases <= 0 or completed < required_cases:
        return AuditSummaryResult(
            status="unavailable_pending_reviews",
            required_cases=required_cases,
            completed_paired_cases=completed,
            questions={},
        )
    return AuditSummaryResult(
        status="completed",
        required_cases=required_cases,
        completed_paired_cases=completed,
        questions={
            q: compute_cohens_kappa(question=q, pairs=paired_by_question[q])
            for q in AUDIT_QUESTIONS
        },
    )


def _kappa_from_pairs(pairs: list[tuple[str, str]]) -> float | None:
    n = len(pairs)
    if n == 0:
        return None
    p_o = sum(1 for a, b in pairs if a == b) / n
    c_a = Counter(a for a, _ in pairs)
    c_b = Counter(b for _, b in pairs)
    cats = set(c_a.keys()) | set(c_b.keys())
    p_e = sum((c_a[c] / n) * (c_b[c] / n) for c in cats)
    denom = 1.0 - p_e
    if abs(denom) < 1e-12:
        return None
    return (p_o - p_e) / denom


def compute_cohens_kappa(
    *,
    question: str,
    pairs: list[tuple[str, str]],
) -> KappaQuestionResult:
    """Compute Cohen's kappa with 'unsure' included and with 'unsure' removed."""
    n_total = len(pairs)
    disagreements = sum(1 for a, b in pairs if a != b)
    unsure_count = sum(1 for a, b in pairs if a == "unsure" or b == "unsure")
    unsure_share = (unsure_count / n_total) if n_total > 0 else None

    no_unsure = [(a, b) for a, b in pairs if a != "unsure" and b != "unsure"]
    disagreements_no_unsure = sum(1 for a, b in no_unsure if a != b)

    return KappaQuestionResult(
        question=question,
        reviewed_count=n_total,
        disagreements=disagreements,
        kappa_with_unsure=_kappa_from_pairs(pairs),
        unsure_share=unsure_share,
        reviewed_without_unsure=len(no_unsure),
        disagreements_without_unsure=disagreements_no_unsure,
        kappa_without_unsure=_kappa_from_pairs(no_unsure),
    )
