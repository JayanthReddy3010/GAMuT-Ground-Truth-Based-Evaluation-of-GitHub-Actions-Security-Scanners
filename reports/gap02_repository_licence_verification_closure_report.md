# GAMuT — GAP-02 Repository Licence Verification Closure Report

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Canonical Evidence Register:** `data/corpus/manifests/part_b_gap02_licence_evidence_register.json`
**GAP-02 Status:** **GAP-02 PARTIALLY CLOSED — REMAINING UNVERIFIED REPOSITORIES**

---

## 1. Initial Catalogue Reconciliation

Starting from `data/corpus/manifests/part_b_step2_licence_evidence_register.json`:

| Category | Before GAP-02 Remediation | After GAP-02 Remediation |
| --- | ---: | ---: |
| Catalogue repositories | 388 | **388** |
| Verified eligible | 30 | **49** |
| Verified rejected | 10 | **12** |
| Unverified | 348 | **320** |
| Retrieval failures | 0 | **7** |
| Needs manual review | 0 | **0** |

All `388` repositories reconcile exactly (`49 + 12 + 320 + 7 + 0 = 388`), with zero omitted or duplicate repository records.

---

## 2. Licence Policy & Pinned-Commit Evidence

- **Permitted SPDX Licences (`src/gamut/part_a/provenance.py`):** `MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`.
- **Pinned-Commit Verification:**
  - Every `eligible` repository (`49/49`) has:
    - Verified `40`-character `commit_sha`.
    - Exact `license_path` (`LICENSE`, `LICENSE.md`, `LICENSE.txt`, or `COPYING`) retrieved at that pinned `commit_sha` via `raw.githubusercontent.com`.
    - Exact `evidence_sha256` (`64`-char SHA-256 of the retrieved licence file).
    - `spdx_license`, `verified_at` timestamp, and `verification_method = "github_api_and_pinned_raw_license"`.
  - All `30` previously verified eligible repositories from Step 2 were backfilled with pinned-commit `license_path` and `evidence_sha256` (zero core API quota used), plus `19` newly verified eligible repositories.

---

## 3. Rejected, Retrieval Failure & Unverified Breakdown

- **Verified Rejected (`12`):** Repositories whose GitHub API SPDX metadata was `NOASSERTION`, `NONE`, or non-permissive (`GPL-3.0`, etc.).
- **Retrieval Failures (`7`):**
  - `6` GitHub API `HTTP 301` redirects (`facebook/docusaurus`, `facebook/lexical`, `facebook/pyrefly`, `facebook/sapling`, `microsoft/LightGBM`, `microsoft/Microsoft365DSC`) — recorded honestly rather than blindly following unverified redirects.
  - `1` `missing_pinned_license_file` (`microsoft/windows-rs`, `commit_sha = a89bc9ba603ef460e490bbb06fbc56f12f29cd24`).
- **Remaining Unverified (`320`):** `unverified_api_budget_limit` — `GITHUB_TOKEN` / `GH_TOKEN` is not configured in `.env` or environment, limiting GitHub API access to `60` unauthenticated calls/hour.

---

## 4. Targeted Tests & Preservation

- **Tests (`tests/test_gap02_licence_verification.py`):** `.venv/bin/pytest tests/test_gap02_licence_verification.py -v` — **`2 passed, 1 warning in 0.61s`** (mocked `httpx` tests covering `MIT`, `GPL-3.0`, `NOASSERTION`, missing licence, missing pinned `LICENSE` file, `403` rate limit, SHA-256 verification, and 388-repo register reconciliation).
- **Ruff Check:** `All checks passed!`.
- **Preservation:** `5/5` protected SHA-256 hashes `MATCH`; `650` eligible Part B corpus, `Experiment #21`, historical Experiments `#3, #7, #15, #16`, and `/home/gjaya/gamut_github_publication` remain completely unchanged.

---

## 5. Closure Verdict

**GAP-02 PARTIALLY CLOSED — REMAINING UNVERIFIED REPOSITORIES** (`49` eligible, `12` rejected, `7` retrieval failures, `320` unverified pending `GITHUB_TOKEN` / authenticated API budget).
