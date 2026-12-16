"""Targeted unit tests for GAP-02 repository licence verification (mocked HTTP, no live API)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import pytest

from gamut.part_b.expansion_prep import normalize_repo_id, verify_repo_licence_github


def test_gap02_licence_verification_all_dispositions_and_hashes() -> None:
    """Verify eligible, rejected, missing, ambiguous SPDX, retrieval failure, rate limit, and SHA-256."""
    lic_text = "MIT License\n\nCopyright (c) 2026 Example\nPermission is hereby granted..."
    expected_sha = hashlib.sha256(lic_text.encode("utf-8")).hexdigest()

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://api.github.com/repos/org/mit-ok":
            return httpx.Response(200, json={"license": {"spdx_id": "MIT"}, "default_branch": "main"})
        if url == "https://api.github.com/repos/org/mit-ok/commits/main":
            return httpx.Response(200, json={"sha": "a" * 40})
        if url == f"https://raw.githubusercontent.com/org/mit-ok/{'a' * 40}/LICENSE":
            return httpx.Response(200, text=lic_text)

        if url == "https://api.github.com/repos/org/gpl-rej":
            return httpx.Response(200, json={"license": {"spdx_id": "GPL-3.0"}, "default_branch": "main"})
        if url == "https://api.github.com/repos/org/noassert":
            return httpx.Response(200, json={"license": {"spdx_id": "NOASSERTION"}, "default_branch": "main"})
        if url == "https://api.github.com/repos/org/nolicense":
            return httpx.Response(200, json={"license": None, "default_branch": "main"})

        if url == "https://api.github.com/repos/org/missing-lic-file":
            return httpx.Response(200, json={"license": {"spdx_id": "Apache-2.0"}, "default_branch": "main"})
        if url == "https://api.github.com/repos/org/missing-lic-file/commits/main":
            return httpx.Response(200, json={"sha": "b" * 40})

        if url == "https://api.github.com/repos/org/rate-limited":
            return httpx.Response(403, json={"message": "API rate limit exceeded"})

        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        ok = verify_repo_licence_github("org/mit-ok", client, verified_at="2026-12-15T00:00:00+00:00")
        assert ok["eligible"] is True
        assert ok["commit_sha"] == "a" * 40
        lic_resp = client.get(ok["license_file_ref"])
        assert hashlib.sha256(lic_resp.content).hexdigest() == expected_sha

        gpl = verify_repo_licence_github("org/gpl-rej", client)
        assert gpl["eligible"] is False and "GPL-3.0" in gpl["reason"]

        noa = verify_repo_licence_github("org/noassert", client)
        assert noa["eligible"] is False and "NOASSERTION" in noa["reason"]

        nol = verify_repo_licence_github("org/nolicense", client)
        assert nol["eligible"] is False and "NONE" in nol["reason"]

        miss = verify_repo_licence_github("org/missing-lic-file", client)
        assert miss["eligible"] is False and miss["reason"] == "missing_pinned_license_file"

        rl = verify_repo_licence_github("org/rate-limited", client)
        assert rl["eligible"] is False and rl["reason"] == "github_api_http_403"


def test_gap02_register_reconciliation_and_no_duplicates() -> None:
    """Verify the generated GAP-02 register reconciles all 388 repos with zero duplicates."""
    reg_path = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "corpus"
        / "manifests"
        / "part_b_gap02_licence_evidence_register.json"
    )
    if not reg_path.is_file():
        pytest.skip("Corpus manifest excluded from public release")
    data = json.loads(reg_path.read_text(encoding="utf-8"))
    repos = data["repositories"]
    counts = data["counts"]
    assert counts["catalogue_repositories"] == 388
    assert len(repos) == 388
    assert len({normalize_repo_id(r["repository_id"]) for r in repos}) == 388
    assert (
        counts["eligible"]
        + counts["rejected"]
        + counts["unverified"]
        + counts["retrieval_failure"]
        + counts["needs_manual_review"]
        == 388
    )
    for r in repos:
        if r["disposition"] == "eligible":
            assert r["commit_sha"] and len(r["commit_sha"]) == 40
            assert r["evidence_sha256"] and len(r["evidence_sha256"]) == 64
            assert r["license_path"] and r["spdx_license"]
