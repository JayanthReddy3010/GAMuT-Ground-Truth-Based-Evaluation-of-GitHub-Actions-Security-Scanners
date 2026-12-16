"""Stratified base-workflow selection and normalised-YAML deduplication (§6.1)."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from gamut.mutate.bundle import inspect_local_dependencies
from gamut.part_a.provenance import (
    SPARKREW_COMMIT_SHA,
    SourceProvenance,
    evaluate_repository_license,
    normalized_yaml_hash,
    raw_yaml_hash,
)
from gamut.part_a.synthetic import SYNTHETIC_WORKFLOWS
from gamut.validate.schema import parse_safe_yaml, validate_github_workflow_schema

DEFAULT_SELECTION_SEED = 42
TARGET_MIN_BASES = 50
TARGET_MAX_BASES = 60


@dataclass(frozen=True)
class SelectedBase:
    """An eligible, deduplicated base workflow ready for mutation."""

    provenance: SourceProvenance
    yaml_content: str


@dataclass(frozen=True)
class SelectionResult:
    """Complete Part A base selection outcome with exclusions and dedup stats."""

    seed: int
    selected: tuple[SelectedBase, ...]
    excluded: tuple[SourceProvenance, ...]
    duplicate_count: int
    archetype_counts: dict[str, int] = field(default_factory=dict)
    license_counts: dict[str, int] = field(default_factory=dict)


def select_part_a_bases(
    real_candidates: list[dict[str, Any]],
    *,
    include_synthetic: bool = True,
    seed: int = DEFAULT_SELECTION_SEED,
    max_bases: int = TARGET_MAX_BASES,
) -> SelectionResult:
    """Filter by licence, schema, local deps, and normalised-YAML hash, then stratify."""
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    seen_norm_hashes: dict[str, str] = {}
    eligible_real: list[SelectedBase] = []
    eligible_syn: list[SelectedBase] = []
    excluded: list[SourceProvenance] = []
    duplicate_count = 0

    for item in real_candidates:
        repo = str(item["repo"])
        wf_path = str(item["workflow_file"])
        content = str(item["content"])
        spdx = item.get("spdx_license")
        sha = str(item.get("commit_sha") or "")
        archetype = str(item.get("archetype") or "other")
        orig_h = raw_yaml_hash(content)
        norm_h = normalized_yaml_hash(content)

        lic = evaluate_repository_license(repo, spdx)
        if not lic.eligible:
            excluded.append(
                SourceProvenance(
                    source_repo=repo,
                    repo_url=f"https://github.com/{repo}",
                    workflow_path=wf_path,
                    commit_sha=sha,
                    original_hash=orig_h,
                    normalised_hash=norm_h,
                    spdx_license=str(spdx or "NONE"),
                    license_evidence=lic.evidence_url,
                    dataset_id=f"sparkrew:{SPARKREW_COMMIT_SHA[:12]}",
                    import_method="github_api_license_verified_raw_fetch",
                    collection_date=today,
                    archetype=archetype,
                    part="A",
                    eligible=False,
                    exclusion_reason=lic.reason,
                )
            )
            continue

        if norm_h in seen_norm_hashes:
            duplicate_count += 1
            excluded.append(
                SourceProvenance(
                    source_repo=repo,
                    repo_url=f"https://github.com/{repo}",
                    workflow_path=wf_path,
                    commit_sha=sha,
                    original_hash=orig_h,
                    normalised_hash=norm_h,
                    spdx_license=str(spdx),
                    license_evidence=lic.evidence_url,
                    dataset_id=f"sparkrew:{SPARKREW_COMMIT_SHA[:12]}",
                    import_method="github_api_license_verified_raw_fetch",
                    collection_date=today,
                    archetype=archetype,
                    part="A",
                    eligible=False,
                    exclusion_reason="duplicate_normalised_yaml",
                    duplicate_group=seen_norm_hashes[norm_h],
                )
            )
            continue

        _, parse_res = parse_safe_yaml(content)
        if not parse_res.passed:
            excluded.append(
                SourceProvenance(
                    source_repo=repo,
                    repo_url=f"https://github.com/{repo}",
                    workflow_path=wf_path,
                    commit_sha=sha,
                    original_hash=orig_h,
                    normalised_hash=norm_h,
                    spdx_license=str(spdx),
                    license_evidence=lic.evidence_url,
                    dataset_id=f"sparkrew:{SPARKREW_COMMIT_SHA[:12]}",
                    import_method="github_api_license_verified_raw_fetch",
                    collection_date=today,
                    archetype=archetype,
                    part="A",
                    eligible=False,
                    exclusion_reason=f"invalid_yaml:{parse_res.reason}",
                )
            )
            continue

        schema_res = validate_github_workflow_schema(content)
        if not schema_res.passed:
            excluded.append(
                SourceProvenance(
                    source_repo=repo,
                    repo_url=f"https://github.com/{repo}",
                    workflow_path=wf_path,
                    commit_sha=sha,
                    original_hash=orig_h,
                    normalised_hash=norm_h,
                    spdx_license=str(spdx),
                    license_evidence=lic.evidence_url,
                    dataset_id=f"sparkrew:{SPARKREW_COMMIT_SHA[:12]}",
                    import_method="github_api_license_verified_raw_fetch",
                    collection_date=today,
                    archetype=archetype,
                    part="A",
                    eligible=False,
                    exclusion_reason=f"invalid_schema:{schema_res.reason}",
                )
            )
            continue

        bundle_res = inspect_local_dependencies(wf_path, content, None)
        if not bundle_res.eligible:
            excluded.append(
                SourceProvenance(
                    source_repo=repo,
                    repo_url=f"https://github.com/{repo}",
                    workflow_path=wf_path,
                    commit_sha=sha,
                    original_hash=orig_h,
                    normalised_hash=norm_h,
                    spdx_license=str(spdx),
                    license_evidence=lic.evidence_url,
                    dataset_id=f"sparkrew:{SPARKREW_COMMIT_SHA[:12]}",
                    import_method="github_api_license_verified_raw_fetch",
                    collection_date=today,
                    archetype=archetype,
                    part="A",
                    eligible=False,
                    exclusion_reason=bundle_res.reason or "ineligible_unresolved_dependency",
                )
            )
            continue

        seen_norm_hashes[norm_h] = f"{repo}:{wf_path}"
        eligible_real.append(
            SelectedBase(
                provenance=SourceProvenance(
                    source_repo=repo,
                    repo_url=f"https://github.com/{repo}",
                    workflow_path=wf_path,
                    commit_sha=sha,
                    original_hash=orig_h,
                    normalised_hash=norm_h,
                    spdx_license=str(spdx),
                    license_evidence=lic.evidence_url,
                    dataset_id=f"sparkrew:{SPARKREW_COMMIT_SHA[:12]}",
                    import_method="github_api_license_verified_raw_fetch",
                    collection_date=today,
                    archetype=archetype,
                    part="A",
                    eligible=True,
                ),
                yaml_content=content,
            )
        )

    if include_synthetic:
        for spec in SYNTHETIC_WORKFLOWS:
            orig_h = raw_yaml_hash(spec.yaml_content)
            norm_h = normalized_yaml_hash(spec.yaml_content)
            if norm_h in seen_norm_hashes:
                duplicate_count += 1
                continue
            seen_norm_hashes[norm_h] = f"gamut/synthetic:{spec.workflow_path}"
            eligible_syn.append(
                SelectedBase(
                    provenance=SourceProvenance(
                        source_repo="gamut/synthetic",
                        repo_url="local://gamut/synthetic",
                        workflow_path=spec.workflow_path,
                        commit_sha="synthetic-v1",
                        original_hash=orig_h,
                        normalised_hash=norm_h,
                        spdx_license="MIT",
                        license_evidence="author_written_synthetic",
                        dataset_id="gamut-synthetic-v1",
                        import_method="hand_written_synthetic",
                        collection_date=today,
                        archetype=spec.archetype,
                        part="synthetic",
                        eligible=True,
                    ),
                    yaml_content=spec.yaml_content,
                )
            )

    rng = random.Random(seed)
    # Keep all synthetic bases (authored for gaps) and stratify real bases up to max_bases
    real_budget = max(0, max_bases - len(eligible_syn))
    if len(eligible_real) > real_budget:
        by_arch: dict[str, list[SelectedBase]] = {}
        for sb in eligible_real:
            by_arch.setdefault(sb.provenance.archetype, []).append(sb)
        for lst in by_arch.values():
            rng.shuffle(lst)
        chosen_real: list[SelectedBase] = []
        while len(chosen_real) < real_budget and any(by_arch.values()):
            for arch in sorted(by_arch):
                if by_arch[arch] and len(chosen_real) < real_budget:
                    chosen_real.append(by_arch[arch].pop(0))
        eligible_real = chosen_real

    selected = tuple(eligible_real + eligible_syn)
    archetype_counts: dict[str, int] = {}
    license_counts: dict[str, int] = {}
    for sb in selected:
        archetype_counts[sb.provenance.archetype] = (
            archetype_counts.get(sb.provenance.archetype, 0) + 1
        )
        license_counts[sb.provenance.spdx_license] = (
            license_counts.get(sb.provenance.spdx_license, 0) + 1
        )

    return SelectionResult(
        seed=seed,
        selected=selected,
        excluded=tuple(excluded),
        duplicate_count=duplicate_count,
        archetype_counts=archetype_counts,
        license_counts=license_counts,
    )
