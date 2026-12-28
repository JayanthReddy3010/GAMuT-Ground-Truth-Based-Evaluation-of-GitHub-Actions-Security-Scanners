"""Verified UI feature and methodology registry for Stage C deterministic help."""

from __future__ import annotations

from dataclasses import dataclass

from gamut.ai.chat_schemas import ChatCitation, DashboardId


@dataclass(frozen=True)
class DashboardFeatureSpec:
    dashboard_id: DashboardId
    route: str
    title: str
    summary: str
    controls: tuple[str, ...]
    methodology_notes: tuple[str, ...]


FEATURE_REGISTRY: dict[DashboardId, DashboardFeatureSpec] = {
    "guide": DashboardFeatureSpec(
        dashboard_id="guide",
        route="/",
        title="Overview",
        summary=(
            "Introduces GAMuT's two-part evaluation: Part A (Controlled Benchmark with "
            "deterministic mutations and ground truth) and Part B (Real-World Corpus "
            "native scanner findings without ground truth), plus the 8 pinned scanners."
        ),
        controls=("Case walkthrough links", "Theme toggle", "Navigation sidebar"),
        methodology_notes=(
            "Part A measures differential detection rate (recall) against seeded "
            "mutations and safe twins.",
            "Part B reports native finding volume, pairwise Jaccard agreement, and "
            "execution reliability without claiming recall.",
        ),
    ),
    "benchmark": DashboardFeatureSpec(
        dashboard_id="benchmark",
        route="/benchmark",
        title="Controlled Benchmark",
        summary=(
            "Displays Part A ground-truth benchmark metrics, server-paginated workflows, "
            "cases, hardened/mutant/twin diffs, scanner outcomes, and FindingModal details."
        ),
        controls=(
            "Tolerance selector (exact, lines_2, overlap)",
            "Workflow filters (search, class, archetype, source)",
            "Case inspection tabs (Diff, Ground Truth, Validation, Scanners, Evaluation)",
            "JSON/CSV export links",
        ),
        methodology_notes=(
            "Each case pairs a hardened baseline, a mutated vulnerable variant, "
            "and a non-vulnerable safe twin.",
            "Tolerance controls line-matching strictness: exact (exact line match), "
            "lines_2 (+/- 2 lines), overlap (span overlap).",
        ),
    ),
    "scanners": DashboardFeatureSpec(
        dashboard_id="scanners",
        route="/scanners",
        title="Scanner Comparison",
        summary=(
            "Compares all 8 pinned scanners across capability support, differential detection "
            "rate with 95% Wilson and cluster-bootstrap intervals, execution reliability, "
            "and scanner disagreements."
        ),
        controls=(
            "Tolerance selector",
            "Weakness class chips",
            "Scanner Disagreement Explorer (Scanner A vs Scanner B)",
            "FindingModal inspection",
        ),
        methodology_notes=(
            "Evaluable recall is computed only on weakness classes supported by a "
            "scanner's capability matrix.",
            "Failed or timed-out executions are tracked separately from missed detections.",
        ),
    ),
    "dataset_quality": DashboardFeatureSpec(
        dashboard_id="dataset_quality",
        route="/dataset-quality",
        title="Dataset & Quality",
        summary=(
            "Consolidates dataset overview, V1 vs V2 comparison, ground-truth validation, "
            "human audit/review quality, and reproducibility manifest checksums."
        ),
        controls=("Tolerance selector", "Dataset & audit summary tables"),
        methodology_notes=(
            "Tracks manifest hashes, pinned container digests, and Alembic migration "
            "state for reproducibility.",
        ),
    ),
    "corpus": DashboardFeatureSpec(
        dashboard_id="corpus",
        route="/corpus",
        title="Real-World Corpus",
        summary=(
            "Explores permissive open-source GitHub Actions workflows, native scanner "
            "findings, pairwise Jaccard agreement, and human finding-label precision sampling."
        ),
        controls=(
            "Sub-tabs (Overview, Explorer, Workflow Detail, Comparison, Finding Sampling)",
            "Explorer filters (search, org, trigger, class, licence, dedup)",
        ),
        methodology_notes=(
            "Native scanner findings on Part B workflows have no exhaustive ground "
            "truth and are not a measure of recall.",
        ),
    ),
    "lab_operator": DashboardFeatureSpec(
        dashboard_id="lab_operator",
        route="/lab/operator",
        title="Operator Mutation Lab",
        summary=(
            "Lets you apply deterministic GAMuT mutation operators to a workflow, inspect "
            "live diffs, validate expectations, and enqueue isolated Docker scanner runs."
        ),
        controls=("Operator selector", "YAML diff viewer", "Isolated scan trigger"),
        methodology_notes=(
            "Lab runs execute asynchronously via the PostgreSQL job queue and worker.",
        ),
    ),
    "lab_custom": DashboardFeatureSpec(
        dashboard_id="lab_custom",
        route="/lab/custom-edit",
        title="Custom Free Edit",
        summary=(
            "Supports free-form YAML editing with custom expectations and isolated scanner runs "
            "without mutating benchmark ground-truth tables."
        ),
        controls=("YAML editor", "Isolated scan trigger"),
        methodology_notes=(
            "Custom edits are isolated from official Part A benchmark experiments.",
        ),
    ),
    "lab_upload": DashboardFeatureSpec(
        dashboard_id="lab_upload",
        route="/lab/upload",
        title="Upload Workflow YAML",
        summary=(
            "Provides a sandboxed workflow YAML upload and native scanner execution interface "
            "strictly separated from official benchmark data."
        ),
        controls=("YAML file upload form", "Isolated native scan trigger"),
        methodology_notes=(
            "Uploaded workflows carry upload provenance and are blocked from AI "
            "benchmark endpoints.",
        ),
    ),
    "ai": DashboardFeatureSpec(
        dashboard_id="ai",
        route="/ai",
        title="AI Analysis",
        summary=(
            "Houses legacy Part C advisory tools: result narrative with number verification, "
            "why-missed hypotheses, structured workflow filter drafting, and finding clustering."
        ),
        controls=("Scope/tolerance selectors", "Advisory action buttons"),
        methodology_notes=(
            "All AI outputs are advisory explanations, never ground truth or scanner results.",
        ),
    ),
    "about": DashboardFeatureSpec(
        dashboard_id="about",
        route="/about",
        title="About this Project",
        summary=(
            "Documents GAMuT's research objectives, the 8 pinned scanners, mutation operators, "
            "and known methodological limitations."
        ),
        controls=("Reference tables", "Limitations summary"),
        methodology_notes=(
            "Covers pinned scanner versions and deferred scope boundaries.",
        ),
    ),
}


def build_dashboard_summary_answer(dashboard_id: DashboardId) -> tuple[str, list[ChatCitation]]:
    spec = FEATURE_REGISTRY[dashboard_id]
    controls_text = "; ".join(spec.controls)
    notes_text = " ".join(spec.methodology_notes)
    answer = (
        f"{spec.title} ({spec.route}): {spec.summary} "
        f"Key controls: {controls_text}. {notes_text}"
    )
    cit = ChatCitation(
        id=f"feature-{dashboard_id}",
        kind="app_feature",
        label=f"{spec.title} ({spec.route})",
        source_ref=f"app:{dashboard_id}",
        route=spec.route,
    )
    return answer, [cit]


def build_feature_help_answer(
    dashboard_id: DashboardId, question: str
) -> tuple[str, list[ChatCitation]]:
    q = question.lower()
    spec = FEATURE_REGISTRY[dashboard_id]
    parts: list[str] = []

    if "part a" in q and "part b" in q:
        parts.append(
            "Part A (Controlled Benchmark) evaluates scanners against deterministic, ground-truth "
            "mutations paired with hardened baselines and safe twins, allowing differential "
            "detection rate (recall) calculation. Part B (Real-World Corpus) scans open-source "
            "workflows without exhaustive ground truth, reporting native findings, pairwise "
            "Jaccard agreement, and reliability."
        )
    elif "tolerance" in q or "exact" in q or "lines_2" in q or "overlap" in q:
        parts.append(
            "The tolerance selector controls how a reported finding's line span is matched against "
            "a case's ground-truth span: 'exact' requires exact line bounds, 'lines_2' allows "
            "+/- 2 lines, and 'overlap' accepts any overlapping line range."
        )
    elif "precision" in q or "recall" in q or "jaccard" in q or "wilson" in q:
        parts.append(
            "In Part A, differential detection rate (recall) is TP / evaluable denominator for "
            "classes where a scanner has declared capability, with 95% Wilson and "
            "cluster-bootstrap intervals. In Part B, precision is estimated only on the "
            "human-labelled finding sample, and pairwise Jaccard measures workflow-level "
            "agreement between two scanners."
        )
    else:
        return build_dashboard_summary_answer(dashboard_id)

    cit = ChatCitation(
        id=f"help-{dashboard_id}",
        kind="app_feature",
        label=f"{spec.title} ({spec.route})",
        source_ref=f"app:{dashboard_id}",
        route=spec.route,
    )
    return " ".join(parts), [cit]
