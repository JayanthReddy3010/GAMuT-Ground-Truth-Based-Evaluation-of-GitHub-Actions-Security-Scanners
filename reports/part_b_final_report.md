# GAMuT — Part B Final Report: Real-World Corpus Evaluation & AI Advisory Review

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md` (unmodified)
**Verdict:** **ACCEPTED WITH DOCUMENTED LIMITATIONS**

---

## 1. Executive Summary

Part B of GAMuT evaluates **8 pinned GitHub Actions security scanners** (`actionlint`, `gitleaks`, `octoscan`, `poutine`, `scharf`, `scorecard`, `semgrep`, `zizmor`) on permissive-licensed real-world GitHub Actions workflows **without ground truth** (`"Native scanner findings. No ground truth. Not a measure of accuracy."`).

Across Steps 1–6 and GAP-02/GAP-03 remediation:
- **Corpus:** Expanded to **`653` imported Part B workflow rows** (`650` valid/eligible unique workflows, `3` pre-existing invalid rows, `159` flagged with `has_unresolved_local_refs` [`156` eligible + `3` invalid], `650` unique `normalised_hash`, `0` duplicates; quarantined `cand-0065` excluded).
- **Scanner Execution (`Experiment #21`):** `256/256` `part_b_scan` jobs completed; **`5,200` canonical executions** (`650 × 8`: `3,264` reused from `#7, #15, #16` + `1,936` new; `2,414` with findings, `2,786` zero findings, `0` failed, `0` timed out, `0` unsupported, `0` duplicates); **`10,158` native findings**; `84/84` raw JSON evidence SHA-256 hashes verified (`0` mismatches).
- **Step 5 AI Advisory Review (`gemini-3.5-flash-lite`):** Evaluated `180` deduplicated findings (`seed = 42` across `Experiments #7, #15, #16`) in dedicated table `ai_advisory_assessment`: **`99` completed** (`72` `true_positive`, `26` `false_alarm`, `1` `unclear`) and **`81` failed** (`HTTP 429`/`503`, `review_status = 'failed'`, never counted as completed judgments); human `finding_label = 0`.

---

## 2. Corpus Selection, Provenance, Licensing & Deduplication

- **Source Catalog:** `sparkrew_workflow_diversity_features.csv` (`2,722` rows across `388` repositories).
- **Licence Verification (`GAP-02`, `data/corpus/manifests/part_b_gap02_licence_evidence_register.json`):**
  - Permitted SPDX licences (`ALLOWED_SPDX_LICENSES`): `MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`.
  - `388` catalog repos reconciled: **`49` eligible** (every one with `40`-char pinned `commit_sha`, `license_path`, and `evidence_sha256`), **`12` rejected**, **`7` retrieval failures** (`6` HTTP `301` redirects + `1` `missing_pinned_license_file`), **`320` unverified** (`unverified_api_budget_limit` without `GITHUB_TOKEN`).
- **Workflow Ingestion & Deduplication:**
  - Historical baseline (`Experiments #7, #15, #16`): `411` rows (`408` eligible, `3` invalid).
  - Step 3 controlled batch import (`10` batches, `batch_size = 25`): `242` newly imported eligible workflows (`1` candidate `cand-0065` `Azure/azure-cli/.github/workflows/TriggerReferenceDocsCI.yml` quarantined for `original_yaml_hash_mismatch`).
  - Final Part B corpus: **`650` eligible** (`653` total rows), `650` unique `normalised_hash`, `0` duplicates.

---

## 3. Eight-Scanner Configuration & `Experiment #21` Execution Results

All 8 scanners ran offline (`network = "none"`) using pinned versions/digests from `scanners.lock` (`frizbee 0.1.12` remains retired and replaced by `scharf 1.4.2`):

| Scanner | Version | Executions (`650`) | With Findings | Zero Findings | Findings | Failed / Timed Out / Unsupported |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `zizmor` | `1.33.1` | 650 | 595 | 55 | 3,879 | 0 / 0 / 0 |
| `scorecard` | `5.7.0` | 650 | 518 | 132 | 2,185 | 0 / 0 / 0 |
| `semgrep` | `1.188.0` | 650 | 407 | 243 | 1,604 | 0 / 0 / 0 |
| `scharf` | `1.4.2` | 650 | 354 | 296 | 1,361 | 0 / 0 / 0 |
| `poutine` | `1.1.6` | 650 | 310 | 340 | 613 | 0 / 0 / 0 |
| `actionlint` | `1.7.12` | 650 | 230 | 420 | 516 | 0 / 0 / 0 |
| `gitleaks` | `8.30.1` | 650 | 0 | 650 | 0 | 0 / 0 / 0 |
| `octoscan` | `0.1.7` | 650 | 0 | 650 | 0 | 0 / 0 / 0 |
| **Total (`Exp #21`)** | — | **5,200** | **2,414** | **2,786** | **10,158** | **0 / 0 / 0** |

- **Cache Reuse:** `3,264` canonical combinations (`408 × 8` from `#7, #15, #16`) reused; `1,936` (`242 × 8`) newly executed.
- **Raw Evidence:** `84/84` new JSON evidence files under `data/runs/part_b/exp_21/` verified with `0` SHA-256 mismatches.

---

## 4. Findings, Metrics & Separation Boundaries

- Part B native findings (`10,158` in `Exp #21`) are **never** treated as confirmed vulnerabilities, recall, accuracy, or precision.
- `finding_label` = `0`; `GET /api/v1/finding-labels/summary` reports `total_human_labels = 0`, `precision = null`.
- Part A (`case = 312`, `match = 9,284`, `Exp #3`), Part B (`Exp #7, #15, #16, #21`), and interactive Lab experiments remain strictly isolated.

---

## 5. AI-Assisted Advisory Review (Step 5)

Under the owner-approved methodology amendment (`docs/part_b_ai_assisted_finding_review_methodology_amendment.md`, `docs/part_b_ai_review_owner_decisions.md`):
- **Population & Sample:** `Experiments #7, #15, #16` (`6,860` deduplicated findings) -> `180` sampled (`seed = 42`, `30` per contributing scanner; `gitleaks = 0`, `octoscan = 0`).
- **Model & Protocol:** `gemini` / `gemini-3.5-flash-lite`, `PROMPT_VERSION = part_b_ai_advisory_v1`, `PROTOCOL_VERSION = part_b_amendment_2026_12_15`, stored in dedicated table `ai_advisory_assessment` (Option A Alembic revision `e5f6a7b8c9d0` on live `gamut`, separate from `finding_label`).
- **Outcomes (`180` rows):** **`99` completed** (`72` `true_positive`, `26` `false_alarm`, `1` `unclear`) and **`81` failed** (`HTTP 429`/`503`, `review_status = 'failed'`, **not** counted as completed judgments).

> **Mandatory Disclosure:** AI assessments are **advisory only** — never human ground truth, human precision, Cohen's kappa, or scanner accuracy.

---

## 6. Dashboard, API & Test Verification

- **Read-Only APIs (`verify_step6_readonly.py`):** All 9 Part B/Corpus/Health/Exp `#21` endpoints returned `200 OK`.
- **Automated Pytest (`gamut_test`):** `29 passed, 2 warnings in 8.39s` (`test_phase5_part_b.py`, `test_part_b_expansion_prep.py`, `test_part_b_step3_import.py`, `test_gap02_licence_verification.py`, `test_step5_ai_advisory_storage_and_sampling.py`, `test_gemini_provider.py`).
- **Playwright E2E CLI (`GAP-03` CLOSED):** `cd frontend && npm run test:e2e` -> `1 passed (2.5s)`.

---

## 7. Limitations, Threats to Validity & Preservation

- **Limitations:** `850`-workflow shortfall to ~`1,500` (`GAP-02`: `320/388` unverified repos without `GITHUB_TOKEN`, `7` retrieval failures); `81/180` AI assessments failed (`HTTP 429`/`503`); `finding_label = 0`; `gitleaks`/`octoscan` had `0` findings; `156` eligible workflows have `has_unresolved_local_refs = true`.
- **Preservation:** `audit_preservation.py` confirmed `5/5` protected SHA-256 hashes `MATCH`; historical Experiments `#3, #7, #15, #16, #21` untouched; `case = 312`, `match = 9284`; `/home/gjaya/gamut_github_publication` clean and untouched.

---

## 8. Final Acceptance Statement

Part B is **ACCEPTED WITH DOCUMENTED LIMITATIONS** per Step 6 verification (`reports/step6_final_part_b_verification_report.md`).
