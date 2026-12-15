# GAMuT — Step 6: Final Part B Verification Report

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Verdict:** **ACCEPTED WITH DOCUMENTED LIMITATIONS**

---

## 1. Executive Summary

This report documents the final read-only verification of **Part B** across corpus integrity (Step 3), eight-scanner execution (Step 4, `Experiment #21`), GAP-02/GAP-03 remediation, Step 5 AI advisory review (`ai_advisory_assessment`), API/dashboard endpoints, automated tests, and evidence preservation.

---

## 2. Requirement-by-Requirement Acceptance Matrix

| Area | Requirement | Verified Evidence | Status |
| --- | --- | --- | --- |
| **Part B Corpus Integrity** | Imported, eligible, excluded, unresolved, provenance, dedup | `gamut` DB (`workflow WHERE part='B'`): `653` total, **`650` valid/eligible**, `3` invalid, **`159` `has_unresolved_local_refs`** (`156` eligible + `3` invalid), **`650` unique `normalised_hash`** (`0` duplicates). Quarantined `cand-0065` excluded. | **PASS** |
| **GAP-02 Licence Register** | Evidence-backed dispositions across 388 repos | `part_b_gap02_licence_evidence_register.json`: `388` repos reconciled (`49` eligible with pinned `commit_sha` + `evidence_sha256`, `12` rejected, `7` retrieval failures, `320` unverified without `GITHUB_TOKEN`). | **PARTIAL** (documented) |
| **GAP-03 Playwright CLI** | Reproducible `@playwright/test` CLI execution in WSL | `cd frontend && npm run test:e2e` (`playwright test` `v1.66.0`) passed **`1 passed (2.5s)`**. | **PASS (CLOSED)** |
| **8-Scanner Execution (`Exp #21`)** | All 8 pinned scanners across 650 eligible workflows | `Experiment #21`: `256/256` jobs `completed`; **`5,200` canonical executions** (`3,264` reused + `1,936` new; `2,414` with findings, `2,786` zero findings, `0` failed, `0` timed out, `0` unsupported, `0` duplicates); **`10,158` findings**; `84/84` raw SHA-256 evidence files verified (`0` mismatches). | **PASS** |
| **Step 5 AI Advisory Review** | Separate table, 180 sample, honest status/failure accounting | `gamut.ai_advisory_assessment`: **`180` rows** (`seed=42`, `Experiments #7, #15, #16`, `gemini-3.5-flash-lite`, `PROMPT_VERSION=part_b_ai_advisory_v1`, `PROTOCOL_VERSION=part_b_amendment_2026_12_15`): **`99` completed** (`72` `true_positive`, `26` `false_alarm`, `1` `unclear`) + **`81` failed** (`HTTP 429`/`503`, `review_status='failed'`, not counted as completed judgments). `finding_label = 0`. | **PASS WITH LIMITATIONS** |
| **Metrics & Separation** | No ground-truth/precision overclaiming; Part A/B/Lab isolated | `GET /api/v1/finding-labels/summary` returns `total_human_labels=0, precision=null`; all 9 read-only Part B/Corpus/Health/Exp #21 API endpoints returned `200 OK`; `ai_advisory_assessment` isolated from `finding_label`. | **PASS** |
| **Preservation** | Protected hashes, historical experiments, publication repo | `audit_preservation.py`: **`5/5` protected SHA-256 hashes `MATCH`**; `case=312`, `match=9284`, Exp `#3/#7/#15/#16/#21` unchanged; `/home/gjaya/gamut_github_publication` clean & untouched. | **PASS** |

---

## 3. Automated Tests & Verification Evidence

1. **Part B, Expansion, Step 3, GAP-02, Step 5 & Gemini Pytest Suite (`gamut_test`):**
   - Command: `.venv/bin/pytest tests/test_phase5_part_b.py tests/test_part_b_expansion_prep.py tests/test_part_b_step3_import.py tests/test_gap02_licence_verification.py tests/test_step5_ai_advisory_storage_and_sampling.py tests/test_gemini_provider.py -q`
   - Result: **`29 passed, 2 warnings in 8.39s`**.
2. **Playwright E2E CLI (`frontend/`):**
   - Command: `cd /home/gjaya/gamut/frontend && npm run test:e2e`
   - Result: **`1 passed (2.5s)`**.
3. **Read-Only Live `gamut` API Checks (`verify_step6_readonly.py`):**
   - All 9 endpoints (`/api/v1/health`, `/api/v1/corpus/overview`, `/api/v1/metrics/corpus/{coverage,agreement,runtime,reliability}`, `/api/v1/finding-labels/summary`, `/api/v1/workflows?part=B&limit=5`, `/api/v1/experiments/21/progress`) returned **`200 OK`**.
4. **Preservation (`audit_preservation.py`):**
   - `5/5` protected SHA-256 hashes `MATCH`; `gamut` counts (`workflow=710`, `case=312`, `variant=1891`, `experiment=19`, `execution=16047`, `finding=25429`, `match=9284`); `/home/gjaya/gamut_github_publication` clean.

---

## 4. Documented Limitations

1. **Corpus Shortfall to ~1,500 & GAP-02:** `650` eligible Part B workflows (`850` short of ~`1,500`) because `320/388` catalog repos remain licence-unverified without `GITHUB_TOKEN`, plus `7` retrieval failures (`6` HTTP `301`, `1` missing pinned `LICENSE`).
2. **Step 5 Gemini Rate-Limit Failures (`81/180`):** `99/180` sampled findings have completed Gemini advisory judgments; `81/180` hit `HTTP 429`/`503` and remain `review_status='failed'` until an authorized paced retry.
3. **Zero Human Finding Labels:** `finding_label = 0`; human precision and Cohen's kappa are not established, and all AI outputs remain advisory only.
4. **Zero-Finding Scanners:** `gitleaks` and `octoscan` produced `0` findings across all `650` eligible workflows.
5. **Unresolved Local References:** `156` eligible workflows carry `has_unresolved_local_refs = true`.

---

## 5. Final Verdict

**ACCEPTED WITH DOCUMENTED LIMITATIONS**
