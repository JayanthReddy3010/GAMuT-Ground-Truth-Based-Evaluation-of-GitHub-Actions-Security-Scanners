# GAMuT — Dashboard Enhancement Readiness Assessment

**Audit Mode:** Strictly read-only feasibility assessment. No enhancements implemented yet.  
**Date:** `2026-12-13`

---

## 1. Enhancement Feasibility Matrix

| Proposed Enhancement | Feasibility | Existing Reusable Assets | Missing Backend / Frontend Work |
|---|---|---|---|
| **1. Audit & Data Quality Tab** | **High (Ready)** | `results/phase5_v2_validation_report.json` (`300/300`, `14` categories), `results/phase5_v2_ai_review_summary.json` (`60` cases, `7` disagreements), `docs/phase5_v2_ai_review_reconciliation.md`, `results/phase5_single_author_review_decisions.json` (`60/60` owner decisions + mandatory deviation disclosure), `data/bases/part_a_v2_manifest.json` (`12` excluded v1 cases). | **Backend:** Add read-only `GET /api/v1/part-a/audit-quality` serving validation summary, AI advisory reconciliation register, single-author decision counts, mandatory deviation disclosure, and excluded-case reasons. **Frontend:** Add `Audit & Quality` tab displaying these read-only artifacts without fabricating `R1`/`R2`/`R3` or Cohen's kappa. |
| **2. v1 vs v2 Comparison** | **High (Ready)** | `results/part_a_metrics.json`, `results/part_a_metrics_corrected.json`, `results/part_a_execution_summary*.json`, `results/part_a_v2_metrics.json`, `results/part_a_v2_metrics_e2.json`, `data/bases/part_a_manifest.json` (`312` cases), `data/bases/part_a_v2_manifest.json` (`300` cases, `12` excluded). | **Backend:** Add read-only `GET /api/v1/part-a/v1-vs-v2` computing delta tables from the preserved JSON files on disk (since v1 DB rows were lost). **Frontend:** Render side-by-side v1 baseline, v1 path-corrected, v2 E, and v2 E.2 recall/twin-control/scope deltas with explicit disclosure of v1 DB loss. |
| **3. Reproduction Manifest & Export** | **High (Ready)** | `scanners.lock`, `truth/capability.yaml`, `data/bases/part_a_v2_manifest.json`, `Experiment.manifest` (`id=3`), `alembic_version`, `pyproject.toml` / `uv.lock`. | **Backend:** Add `GET /api/v1/part-a/reproducibility-manifest` returning pinned scanner digests, capability hash, manifest SHA-256, Alembic head, and CLI rebuild commands + downloadable JSON bundle. **Frontend:** Add Reproducibility card/export button on Benchmark / Guide. |
| **4. Scanner-Disagreement Explorer** | **High (Ready)** | `gamut` DB `match` table (`9,284` rows across `8` scanners, `300` cases, `4` tolerances) + `finding` table (`7,877` rows) + `get_case_evaluation()`. | **Backend:** Add paginated `GET /api/v1/part-a/disagreements?tolerance=...&class=...&scanner_a=...&scanner_b=...` querying cases where `scanner_a` has `correct_detection` and `scanner_b` has `missed` / `wrong_location` (both `evaluable=True`). **Frontend:** Filterable disagreement table linking directly into Level 3 Case Detail. |

---

## 2. Recommended Next Implementation Task

Before or alongside building the 4 enhancements above:
1. **Protocol Addendum (`docs/phase5_protocol_addendum_v1.md`):** Formally record the single-author + advisory-AI deviation from §6.10/§27.1 in a separate versioned addendum (leaving `GAMuT_Final_Implementation_Plan_improved.md` untouched).
2. **Dashboard Enhancements & Section 15 Polish:** Implement the 4 assessed enhancements (`Audit & Data Quality` tab, `v1 vs v2` comparison, `Reproducibility Manifest` export, `Scanner-Disagreement Explorer`) plus the two `PARTIAL` Section 15 visual/traceability items (raw-finding modal + box-plot/heatmap/status-bar visuals), and commit Playwright tests into `frontend/tests/` (after owner authorization).
