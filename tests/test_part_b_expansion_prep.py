"""Targeted unit tests for Part B Step 2 corpus expansion preparation."""

from __future__ import annotations

import httpx

from gamut.part_b.expansion_prep import (
    evaluate_candidate_records,
    normalize_repo_id,
    normalize_workflow_path,
    verify_repo_licence_github,
)

VALID_WF = """\
name: CI
on: [push]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
      - run: echo ok
"""

VALID_WF_LOCAL_REF = """\
name: Local Ref
on: [push]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: ./.github/actions/local
      - run: echo hi
"""

INVALID_YAML = ":\n  - [\n"


def test_verify_repo_licence_github_accepts_mit_and_rejects_noassertion() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://api.github.com/repos/org/good":
            return httpx.Response(200, json={"license": {"spdx_id": "MIT"}, "default_branch": "main"})
        if url == "https://api.github.com/repos/org/good/commits/main":
            return httpx.Response(200, json={"sha": "a" * 40})
        if url == f"https://raw.githubusercontent.com/org/good/{'a' * 40}/LICENSE":
            return httpx.Response(200, text="MIT License\nPermission is hereby granted, free of charge...")
        if url == "https://api.github.com/repos/org/ambiguous":
            return httpx.Response(200, json={"license": {"spdx_id": "NOASSERTION"}, "default_branch": "main"})
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        ok = verify_repo_licence_github("org/good", client, verified_at="2026-12-15T00:00:00+00:00")
        assert ok["eligible"] is True
        assert ok["spdx_license"] == "MIT"
        assert ok["commit_sha"] == "a" * 40
        assert ok["license_file_ref"].endswith("/LICENSE")

        rej = verify_repo_licence_github("org/ambiguous", client, verified_at="2026-12-15T00:00:00+00:00")
        assert rej["eligible"] is False
        assert "NOASSERTION" in rej["reason"]


def test_evaluate_candidate_records_deduplicates_validates_and_reconciles() -> None:
    existing_index = {
        "total_imported": 1,
        "eligible_count": 1,
        "invalid_count": 0,
        "repo_paths": {("existing/repo", ".github/workflows/old.yml"): 10},
        "norm_hashes": {},
        "file_hashes": {},
    }
    raw_candidates = [
        {
            "candidate_id": "c-1",
            "repo": "org1/app",
            "workflow_path": "ci.yml",
            "commit_sha": "b" * 40,
            "licence": "MIT",
            "licence_verification_status": "verified",
            "licence_evidence_ref": "https://raw.githubusercontent.com/org1/app/LICENSE",
            "source_url": "https://raw.githubusercontent.com/org1/app/ci.yml",
            "retrieval_timestamp": "2026-12-15T00:00:00+00:00",
            "yaml_text": VALID_WF,
        },
        {
            # Duplicate of c-1 by normalized YAML hash (different repo/file)
            "candidate_id": "c-2",
            "repo": "org2/app-copy",
            "workflow_path": "ci-copy.yml",
            "commit_sha": "c" * 40,
            "licence": "Apache-2.0",
            "licence_verification_status": "verified",
            "licence_evidence_ref": "https://raw.githubusercontent.com/org2/app-copy/LICENSE",
            "source_url": "https://raw.githubusercontent.com/org2/app-copy/ci-copy.yml",
            "retrieval_timestamp": "2026-12-15T00:00:00+00:00",
            "yaml_text": VALID_WF + "\n# trailing comment ignored by normalization\n",
        },
        {
            # Valid with unresolved local ref
            "candidate_id": "c-3",
            "repo": "org2/local",
            "workflow_path": "local.yml",
            "commit_sha": "d" * 40,
            "licence": "Apache-2.0",
            "licence_verification_status": "verified",
            "licence_evidence_ref": "https://raw.githubusercontent.com/org2/local/LICENSE",
            "source_url": "https://raw.githubusercontent.com/org2/local/local.yml",
            "retrieval_timestamp": "2026-12-15T00:00:00+00:00",
            "yaml_text": VALID_WF_LOCAL_REF,
        },
        {
            # Existing corpus repo/path duplicate
            "candidate_id": "c-4",
            "repo": "Existing/Repo",
            "workflow_path": ".github/workflows/old.yml",
            "commit_sha": "e" * 40,
            "licence": "MIT",
            "licence_verification_status": "verified",
            "yaml_text": VALID_WF,
        },
        {
            # Invalid YAML
            "candidate_id": "c-5",
            "repo": "org3/bad",
            "workflow_path": "bad.yml",
            "commit_sha": "f" * 40,
            "licence": "MIT",
            "licence_verification_status": "verified",
            "yaml_text": INVALID_YAML,
        },
        {
            # Rejected licence
            "candidate_id": "c-6",
            "repo": "org4/noassert",
            "workflow_path": "ci.yml",
            "licence": "NOASSERTION",
            "licence_verification_status": "rejected",
            "exclusion_reason": "non_permissive_or_unverified_spdx:NOASSERTION",
        },
        {
            # Unverified licence
            "candidate_id": "c-7",
            "repo": "org5/unverified",
            "workflow_path": "ci.yml",
            "licence_verification_status": "unverified",
            "exclusion_reason": "unverified_api_budget_limit",
        },
        {
            # Retrieval failed
            "candidate_id": "c-8",
            "repo": "org6/missing",
            "workflow_path": "gone.yml",
            "commit_sha": "1" * 40,
            "licence": "MIT",
            "licence_verification_status": "verified",
            "yaml_text": None,
            "retrieval_error": "http_404",
        },
    ]

    out = evaluate_candidate_records(
        raw_candidates=raw_candidates,
        existing_index=existing_index,
        target_total=1500,
    )
    s = out["summary"]
    assert s["total_evaluated"] == 8
    assert s["import_ready_count"] == 2
    assert s["duplicate_count"] == 2
    assert s["invalid_count"] == 1
    assert s["licence_rejected_count"] == 1
    assert s["licence_unverified_count"] == 1
    assert s["retrieval_failed_count"] == 1
    assert s["existing_eligible_count"] == 1
    assert s["projected_total_eligible"] == 3
    assert s["shortfall_to_target"] == 1497
    assert s["import_ready_unresolved_local_refs"] == 1
    assert out["duplicates"][0]["canonical_candidate_id"] == "c-1"
    assert out["duplicates"][1]["canonical_workflow_id"] == 10
    assert normalize_repo_id(" Org/Repo ") == "org/repo"
    assert normalize_workflow_path("ci.yml") == ".github/workflows/ci.yml"
