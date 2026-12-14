"""Mutation engine orchestrating hardening, mutant, twin, diffs, and hashes."""

from __future__ import annotations

import difflib
import hashlib
import re
from dataclasses import dataclass

from gamut.harden.transforms import harden_workflow
from gamut.mutate.bundle import BundleCheckResult, inspect_local_dependencies
from gamut.mutate.registry import TargetCandidate, discover_targets, get_operator
from gamut.mutate.transforms import build_mutant_and_twin

HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


@dataclass(frozen=True)
class MutationArtifact:
    """Complete deterministic mutation output before persistence."""

    operator_id: str
    weakness_class: str
    target_path: str
    region: str
    expected_file: str
    line_start: int
    line_end: int
    original_value: str
    mutated_value: str
    explanation: str
    original_yaml: str
    hardened_yaml: str
    mutant_yaml: str
    twin_yaml: str
    original_hash: str
    hardened_hash: str
    mutant_hash: str
    twin_hash: str
    diff_original_to_hardened: str
    diff_hardened_to_mutant: str
    diff_mutant_to_twin: str
    bundle_check: BundleCheckResult


def _sha256_text(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def unified_diff_text(a_text: str, b_text: str, a_name: str, b_name: str) -> str:
    """Return deterministic unified diff between two YAML strings."""
    return "".join(
        difflib.unified_diff(
            a_text.splitlines(keepends=True),
            b_text.splitlines(keepends=True),
            fromfile=a_name,
            tofile=b_name,
        )
    )


def _changed_line_span(diff_text: str, fallback_start: int, fallback_end: int) -> tuple[int, int]:
    """Compute tight 1-based [start, end] line span from actual changed lines in unified diff.

    Avoids unified-diff context padding and multi-hunk spanning (e.g. T1 modifying both
    ``on:`` and a distant step) by collecting changed lines per hunk and selecting the
    hunk(s) associated with ``[fallback_start, fallback_end]``.
    """
    hunk_spans: list[tuple[int, int]] = []
    cur_new: int | None = None
    hunk_changed: list[int] = []
    hunk_deleted: list[int] = []

    def _flush_hunk() -> None:
        if hunk_changed:
            hunk_spans.append((min(hunk_changed), max(hunk_changed)))
        elif hunk_deleted:
            pt = max(1, min(hunk_deleted))
            hunk_spans.append((pt, pt))

    for line in diff_text.splitlines():
        m = HUNK_RE.match(line)
        if m:
            if cur_new is not None:
                _flush_hunk()
            cur_new = int(m.group(1))
            hunk_changed = []
            hunk_deleted = []
            continue
        if cur_new is None:
            continue
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            hunk_changed.append(max(1, cur_new))
            cur_new += 1
        elif line.startswith("-"):
            hunk_deleted.append(max(1, cur_new))
        elif line.startswith(" ") or line == "":
            cur_new += 1

    if cur_new is not None:
        _flush_hunk()

    if not hunk_spans:
        return fallback_start, fallback_end
    if len(hunk_spans) == 1:
        return hunk_spans[0]

    overlapping = [
        (s, e) for s, e in hunk_spans if not (e < fallback_start or s > fallback_end)
    ]
    if overlapping:
        return min(s for s, _ in overlapping), max(e for _, e in overlapping)

    # Otherwise pick the hunk closest to [fallback_start, fallback_end]
    return min(
        hunk_spans,
        key=lambda se: (
            max(0, max(se[0] - fallback_end, fallback_start - se[1])),
            se[0],
        ),
    )


def generate_mutation(
    workflow_yaml: str,
    operator_id: str,
    target_path: str,
    expected_file: str = ".github/workflows/ci.yml",
    bundle_files: dict[str, bytes] | None = None,
) -> MutationArtifact:
    """Run hardening, mutant, twin, and diff generation without persisting."""
    op = get_operator(operator_id)
    bundle_check = inspect_local_dependencies(expected_file, workflow_yaml, bundle_files)

    candidates: list[TargetCandidate] = discover_targets(workflow_yaml, operator_id)
    matched = [c for c in candidates if c.target_path == target_path]
    if not matched:
        raise ValueError(f"Target {target_path!r} is not eligible for operator {operator_id}")
    if len(matched) > 1:
        raise ValueError(f"Ambiguous target {target_path!r} for operator {operator_id}")
    target = matched[0]

    hardened_yaml = harden_workflow(workflow_yaml, operator_id, target)
    mutant_yaml, twin_yaml, orig_val, mut_val = build_mutant_and_twin(
        hardened_yaml, operator_id, target
    )

    diff_oh = unified_diff_text(workflow_yaml, hardened_yaml, "original", "hardened")
    diff_hm = unified_diff_text(hardened_yaml, mutant_yaml, "hardened", "mutant")
    diff_mt = unified_diff_text(mutant_yaml, twin_yaml, "mutant", "twin")
    line_start, line_end = _changed_line_span(diff_hm, target.line_start, target.line_end)

    return MutationArtifact(
        operator_id=op.operator_id,
        weakness_class=op.weakness_class,
        target_path=target.target_path,
        region=target.region,
        expected_file=expected_file,
        line_start=line_start,
        line_end=line_end,
        original_value=orig_val,
        mutated_value=mut_val,
        explanation=f"{op.name}: {op.description} Twin: {op.twin_description}",
        original_yaml=workflow_yaml,
        hardened_yaml=hardened_yaml,
        mutant_yaml=mutant_yaml,
        twin_yaml=twin_yaml,
        original_hash=_sha256_text(workflow_yaml),
        hardened_hash=_sha256_text(hardened_yaml),
        mutant_hash=_sha256_text(mutant_yaml),
        twin_hash=_sha256_text(twin_yaml),
        diff_original_to_hardened=diff_oh,
        diff_hardened_to_mutant=diff_hm,
        diff_mutant_to_twin=diff_mt,
        bundle_check=bundle_check,
    )
