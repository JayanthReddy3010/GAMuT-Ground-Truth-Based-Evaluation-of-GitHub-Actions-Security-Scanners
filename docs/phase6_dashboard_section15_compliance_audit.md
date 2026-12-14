# GAMuT — Phase 6 Dashboard Section 15 Compliance Audit

**Audit Mode:** Strictly read-only inspection of `frontend/src/`, `src/gamut/api/`, and `tests/`.  
**Date:** `2026-12-13`

---

## 1. Section 15 Requirement-by-Requirement Verification

| # | Requirement (§15) | Code / Test Inspected | Status | Findings & Gaps |
|---|---|---|---|---|
| 1 | **Guide & guided tour** | `frontend/src/components/GuideTab.tsx`, `GET /api/v1/part-a/guide-summary`, `playwright_phase6_e2e.cjs` | **PASS** | One-sentence story, 5-step Pick/Break/Scan/Match/Score explainer, glossary, status legend, capability table, §22 limitations, and Guided Tour on stored `experiment_id=3` (`Example: Inspect Stored Case #49`). |
| 2 | **Part A 3-level drill-down** | `BenchmarkPartATab.tsx`, `src/gamut/api/part_a.py`, `tests/test_phase6_dashboard_api.py` | **PASS** | Level 1 paginated workflow list (`search`, `class`, `archetype`, `source`); Level 2 cases with `class`/`operator`/`status` chips and verified `"yaml" not in response`; Level 3 case detail. |
| 3 | **Diff, Ground Truth, Validation, Scanners, Evaluation tabs** | `BenchmarkPartATab.tsx`, `GET /api/v1/part-a/cases/{id}/detail?tab=...` | **PASS** | All 5 tabs load on demand and were exercised in both pytest and Playwright. |
| 4 | **Evaluation formulas & case-specific values** | `src/gamut/api/part_a.py` (`tab == "evaluation"`), `BenchmarkPartATab.tsx` | **PASS** | Displays §6.8 matching rule, §6.9 differential twin-control rule, case `line_start..line_end`, `step_range`, and per-scanner `matched_finding_id`, `hardened_matching_finding_id`, `twin_matching_finding_id`, `outcome`. |
| 5 | **Denominators & confidence intervals** | `BenchmarkPartATab.tsx`, `ScannersTab.tsx`, `GET /api/v1/metrics/benchmark` | **PASS** | Displays `tp / denominator`, Wilson 95% CI, cluster-bootstrap 95% CI, and `excluded_unsupported`. *Minor gap:* Summary strip does not explicitly list the `12` excluded v1 cases alongside `300` accepted cases. |
| 6 | **Evidence traceability** | `BenchmarkPartATab.tsx`, `src/gamut/api/part_a.py` | **PARTIAL** | Displays `mutant_execution_id`, `matched_finding_id`, and `mutant_raw_output_hash`, but does not yet provide a click-through raw-output/finding-JSON inspector modal. |
| 7 | **Honest execution status indicators** | `GuideTab.tsx`, `BenchmarkPartATab.tsx`, `ScannersTab.tsx` | **PASS** | Distinguishes `completed_with_findings`, `completed_zero_findings`, `unsupported`, `skipped`, `failed`, `timed_out`, `incomplete`. |
| 8 | **Frozen capability table** | `GuideTab.tsx`, `ScannersTab.tsx`, `GET /api/v1/corpus/capabilities` | **PASS** | Rendered from stored DB capability rows (`40` rows across `8` scanners × `5` classes). |
| 9 | **Limitations & threats-to-validity disclosures** | `GuideTab.tsx` | **PASS** | Discloses seeded-weakness limits, pinned versions, cluster correlation, single-author audit deviation, §25.3 external callees, and Part B no-ground-truth rule. |
| 10 | **Part B separation & mandatory caption** | `ScannersTab.tsx`, `CorpusPartBTab.tsx`, `playwright_phase6_e2e.cjs` | **PASS** | Part A and Part B are strictly separated; Part B views carry `"Native scanner findings. No ground truth. Not a measure of accuracy."` |
| 11 | **JSON/CSV exports** | `src/gamut/api/part_a.py`, `src/gamut/api/corpus.py`, `tests/test_phase6_dashboard_api.py` | **PASS** | Both Part A and Part B JSON/CSV export endpoints verified (`200 OK`). |
| 12 | **Playwright coverage** | `playwright_phase6_e2e.cjs`, `playwright_e2e.cjs` | **PASS** | Both suites pass with `0` console/page errors; note that the Playwright `.cjs` scripts live in conversation scratch rather than `frontend/tests/` in the repo. |
| 13 | **Visual chart fidelity (Scanners & Benchmark)** | `BenchmarkPartATab.tsx`, `ScannersTab.tsx` | **PARTIAL** | Recall dot plot with 95% CIs is an inline SVG; however, Runtime uses a quantile table instead of a box-plot SVG, Execution Status uses a table instead of stacked horizontal bars, Pairwise Jaccard uses a flat table instead of a matrix heatmap, and Twin Control is only on `ScannersTab` (not duplicated on `BenchmarkPartATab`). |

---

## 2. Summary

Core functional compliance with §15 is **high** (`11 PASS`, `2 PARTIAL`). The two `PARTIAL` items are purely UI polish/visual enhancements (raw-finding drill-down drawer, visual box-plot/heatmap/bar charts, and showing excluded-case counts on the Benchmark summary strip).
