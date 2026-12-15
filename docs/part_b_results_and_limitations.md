# GAMuT — Part B Results and Limitations

**Date:** 2026-12-15
**Source Evidence:** `reports/step6_final_part_b_verification_report.md`, `reports/part_b_step4_eight_scanner_execution_report.md`, `reports/part_b_step5_ai_advisory_review_report.md`, `reports/gap02_repository_licence_verification_closure_report.md`

---

## 1. Key Results & Denominators

- **Corpus (`workflow WHERE part='B'`):** `653` imported rows = **`650` valid/eligible** + `3` invalid (`159` `has_unresolved_local_refs` = `156` eligible + `3` invalid; `650` unique `normalised_hash`; `0` duplicates).
- **Execution (`Experiment #21`):** **`5,200` canonical executions** (`650` eligible workflows × `8` scanners; `3,264` reused + `1,936` new; `256/256` jobs `completed`; `0` failed, `0` timed out, `0` unsupported, `0` duplicates).
- **Per-Scanner Findings (`10,158` total across `650` workflows):**
  - `zizmor`: `3,879` findings (`595/650` with findings, `55/650` zero findings)
  - `scorecard`: `2,185` findings (`518/650` with findings, `132/650` zero findings)
  - `semgrep`: `1,604` findings (`407/650` with findings, `243/650` zero findings)
  - `scharf`: `1,361` findings (`354/650` with findings, `296/650` zero findings)
  - `poutine`: `613` findings (`310/650` with findings, `340/650` zero findings)
  - `actionlint`: `516` findings (`230/650` with findings, `420/650` zero findings)
  - `gitleaks`: `0` findings (`0/650` with findings, `650/650` zero findings)
  - `octoscan`: `0` findings (`0/650` with findings, `650/650` zero findings)
- **Step 5 AI Advisory Review (`180` sampled from `Experiments #7, #15, #16`, `seed = 42`, `gemini-3.5-flash-lite`):**
  - **`99/180` completed:** `72` `true_positive`, `26` `false_alarm`, `1` `unclear`.
  - **`81/180` failed API calls (`HTTP 429`/`503`):** stored with `review_status = 'failed'`, `advisory_label = 'unclear'` (excluded from completed advisory judgment counts).
  - **`finding_label`:** `0` rows (`total_human_labels = 0`, `precision = null`).

---

## 2. Documented Limitations

1. **850-Workflow Shortfall to ~1,500:** `650` eligible workflows vs. ~`1,500` target.
2. **GAP-02 Partially Closed:** `320/388` catalog repositories remain unverified due to unauthenticated GitHub API rate limits (`60/hr`, no `GITHUB_TOKEN`), plus `7` retrieval failures (`6` HTTP `301`, `1` missing pinned `LICENSE`).
3. **81/180 AI Advisory API Failures:** Gemini `HTTP 429`/`503` rate-limit/transient errors prevented completion on `81` sampled findings.
4. **Zero Human Finding Labels:** `finding_label = 0`; human precision and Cohen's kappa are not estimable.
5. **Zero-Finding Scanners:** `gitleaks` and `octoscan` emitted `0` findings across the entire Part B population.
6. **Unresolved Local References:** `156/650` eligible workflows carry `has_unresolved_local_refs = true`.

---

## 3. Supported vs. Unsupported Claims

- **Supported:** Native finding volumes, zero-finding vs. failure separation, execution reliability (`5,200/5,200` canonical completions on `Exp #21`), provenance completeness, and advisory AI triage counts (`99` completed, `81` failed).
- **Not Supported:** Claiming Part B measures scanner recall, accuracy, human-validated precision, human Cohen's kappa, confirmed vulnerabilities, or a single combined scanner ranking.
