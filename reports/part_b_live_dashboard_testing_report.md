# GAMuT Part B — Live Dashboard Integration Testing Report

**Repository:** `/home/gjaya/gamut`
**Frontend URL:** `http://127.0.0.1:5173/`
**Backend API URL:** `http://127.0.0.1:8000`
**Connected Database:** `gamut` (`127.0.0.1:5433`, read-only inspection; all DB-writing tests isolated to `gamut_test`)

---

## 1. Environment & Preservation Verification

- **Database Identity Verified:** `SELECT current_database()` returned `gamut`.
- **Main DB & Protected Artifacts Unchanged (`audit_preservation.py`):**
  - `scanners.lock`, `truth/capability.yaml`, `data/bases/part_a_manifest.json`, `data/bases/part_a_v2_manifest.json`, `results/part_a_v2_metrics_e2.json`: **5/5 SHA-256 MATCH**.
  - `gamut` DB counts unchanged: `workflow=138` (`part='A'`: 37, `part='B'`: 81), `case=306`, `variant=1301`, `experiment=10`, `execution=7926`, `finding=8789`, `match=9284`.
  - No human labels were fabricated (`finding_label` count in `gamut` remains `0`); no Docker scanner tests, corpus imports, or corpus re-fetches were executed; no Git commits/pushes/tags or changes to `/home/gjaya/gamut_github_publication` were made.

---

## 2. API Integration Results (Reconciled with `gamut` DB)

| Endpoint | HTTP Status | Observed Response vs `gamut` DB |
|---|---|---|
| `GET /api/v1/corpus/overview` | `200` | Matches `gamut` Part B canonical counts (`wf_B=81` [`78` valid, `3` invalid], `exp_B=[(7, 'benchmark')]`, `624` canonical executions: `completed_with_findings=253`, `completed_zero_findings=371`, `failed=0`, `find_B=876`; `78` noncanonical `failed` rows are superseded `octoscan` attempt-1 retries excluded by `is_canonical=true`). |
| `GET /api/v1/corpus/capabilities` | `200` | Returns 8 scanners x 5 weakness classes (`2941` bytes). |
| `GET /api/v1/corpus/workflows?page=1&page_size=5` | `200` | `total: 81`, returned `5` items. |
| `GET /api/v1/corpus/workflows/75` | `200` | Returns `Azure/Azure-Sentinel` workflow detail, `8` scanner executions, `10` findings, `unresolved_local_refs` context warning. |
| `GET /api/v1/corpus/workflows/137` | `200` | Returns `microsoft/msquic` invalid workflow detail (`0` executions, `0` findings, `schema_invalid, unresolved_local_refs`). |
| `GET /api/v1/metrics/corpus/coverage` | `200` | Coverage metrics payload. |
| `GET /api/v1/metrics/corpus/agreement` | `200` | Pairwise scanner agreement payload. |
| `GET /api/v1/metrics/corpus/runtime` | `200` | Runtime distribution payload. |
| `GET /api/v1/metrics/corpus/reliability` | `200` | Scanner execution reliability payload. |
| `GET /api/v1/capability` | `200` | Frozen scanner capability matrix. |
| `GET /api/v1/finding-labels/queue?limit=5&offset=0&reviewer=R1` | `200` | `total: 180`, `limit: 5`, `offset: 0`, `reviewer: "R1"`, `5` items. |
| `GET /api/v1/finding-labels/summary` | `200` | `total_sampled_items: 180`, `total_human_labels: 0`, `human_labels_present: false`, `r1_completed: 0`, `r2_completed: 0`, `agreement_kappa_all: null`. |
| `GET /api/v1/corpus/exports/json` & `/csv` | `200` | `15635` bytes (JSON), `1531` bytes (CSV). |
| `GET /api/v1/metrics/benchmark?tolerance=overlap&replicates=200` | `200` | Part A `experiment_id: 3` (cleanly separated from Part B Experiment `7`). |

---

## 3. Live Browser Pages & Features Tested

All checks performed strictly read-only at `http://127.0.0.1:5173/` across `1440x900`, `768x900`, and `390x844` viewports:

1. **Mandatory Disclaimer:** Verified `"Native scanner findings. No ground truth. Not a measure of accuracy."` visible in the Part B header banner across all Part B sub-tabs.
2. **Corpus Overview:**
   - KPI Cards: `Imported Workflows: 81`, `Eligible Workflows: 78`, `Excluded Workflows: 3`, `Repositories: 9`, `Organisations: 5`, `Unique Valid: 78`, `Duplicates: 0`, `Invalid YAML: 3`, `Unsupported: 30`, `Unresolved Local Refs: 30`.
   - `Scanner Execution Reliability & Native Findings` table: all 8 scanners show `Attempted: 78`, `Completed: 78`, `Failed: 0`, `Timed Out: 0`, `Unsupported: 0`, `Skipped: 0`, `Success Rate: 100.0% (78/78)`, `Median (ms)`, `p95 (ms)`. Zero-finding scanners (`gitleaks`, `octoscan`) show `Completed: 78`, `Failed: 0`, `Native Findings: 0` (never conflated with failed executions).
3. **Workflow Explorer & Detail:**
   - Server-side pagination (`Total: 81 (Page 1)` -> `Page 2` -> `Page 1`) and filters (`All Statuses = invalid` -> `3`, `Search = ScanSecrets` -> `1`, `Weakness Class = injection` -> `59`).
   - Detail `#75` (`Azure/Azure-Sentinel`): `Normalised SHA-256`, `Incomplete Repository Context (Scanned: 8 scanner executions)`, `Scanner Executions & Raw Evidence References` (`6` `completed_zero_findings`, `2` `completed_with_findings` for `semgrep` and `zizmor`), and `Native Findings` (`10` rows with `Evidence Ref` hashes and scanner filter dropdown).
   - Detail `#137` (`microsoft/msquic`): red `Invalid Workflow (Not Scanned)` banner, `No scanner executions recorded`, `No native findings recorded`, `Original YAML`.
4. **Scanner Comparison:**
   - `Pairwise Scanner Jaccard Agreement`: 28 scanner pairs (`gitleaks`/`octoscan` shows `0 / 0`, `—`, `—`).
   - `Runtime Distribution (ms)`: Min/p25/Median/p75/p95/Max across all 8 scanners.
   - `Human-Labelled Finding Precision Estimates`: displays `"Precision estimates are withheld until genuine human finding labels are submitted."` (no fabricated estimates).
   - `Frozen Scanner Capability Matrix`: 8 scanners x 5 weakness classes.
5. **Finding-Label Sample:**
   - Header warning `"Sample-based estimate of finding precision, not recall."`, stats `Sampled Items: 180 | R1 Completed: 0 | R2 Completed: 0 | Cohen's Kappa (All): N/A | Human Labels Present: false`.
   - Reviewer selector (`R1`/`R2`) toggles queue header (`Blinded Sample Queue (R2)` / `R2 Label`); false-alarm reason dropdown and `TP`/`FA`/`Unclear` buttons render cleanly (not clicked to preserve `gamut` DB); pagination (`Total: 180 (Page 1)` -> `Page 2` at Rank `21`).
6. **Part A Separation:**
   - `Benchmark (Part A — Controlled Ground Truth)` loads `Experiment ID: 3`, `Base Workflows: 57`, `Accepted Cases: 300`, `Canonical Executions: 7200`, `Tolerance: overlap`, `22` evaluable `(scanner, class)` rows.
7. **Console & Network Errors:**
   - `0` browser console errors and `0` HTTP `>= 400` responses across all tested Part B views. (On switching to Part A, 3 initial in-flight requests were aborted/superseded with `status: 0` before the settled `200 OK` requests populated the tab.)

---

## 4. UI Defects Discovered & Corrections Made

| # | Defect Discovered | Correction Applied | File(s) Modified |
|---|---|---|---|
| 1 | **Horizontal table overflow:** Wide tables (`Finding-Label Sample` `1260.6px` at `1440px`, plus `Corpus Overview`, `Workflow Explorer`, and `Capability Matrix` at `768px` and `390px`) broke out of `.card` borders and caused page-level horizontal scroll. | Added `overflow-x: auto;` to `.card` so wide tables scroll cleanly inside their card container. | `frontend/src/styles.css` |
| 2 | **Table row vertical alignment & tall message wrapping:** Long `Message` / YAML snippets in `Finding-Label Sample` stretched rows vertically while cells defaulted to `vertical-align: middle`; on `768px`/`390px` the `Message` column compressed to ~70px. | Added `vertical-align: top;` to `th, td` in `styles.css`; added `minWidth: "280px"`, `maxWidth: "420px"`, `wordBreak: "break-word"`, and `maxHeight: "140px"; overflowY: "auto"` on `<pre>` context snippets in `CorpusPartBTab.tsx`. | `frontend/src/styles.css`, `frontend/src/components/CorpusPartBTab.tsx` |
| 3 | **Unresolved local references concatenation:** Multiple `localDeps` items in Workflow Detail `#75` rendered adjacent without a visible text separator. | Added `, ` separator between `<code>` elements for `localDeps` in both invalid and incomplete-context banners. | `frontend/src/components/CorpusPartBTab.tsx` |

---

## 5. Browser Evidence & Post-Correction Verification

- **Live Browser Re-Verification (`http://127.0.0.1:5173/`):**
  - Confirmed `0` console errors, `0` HTTP `>= 400` requests across `39` requests.
  - Confirmed `#75` renders `Unresolved local references: ./.github/workflows/getSolutionName.yaml, ./.github/workflows/neworexistingsolution.yaml`.
  - Confirmed `0` page-level horizontal overflow across `1440x900` (`html`/`body` `1425px`, `.card` `1280px`), `768x900` (`753px` / `.card` `705px`), and `390x844` (`375px` / `.card` `327px`), and top-aligned row cells in `Finding-Label Sample`.
  - Captured screenshots under `C:\Users\gjaya\.gemini\antigravity\brain\cd04cc54-0c3c-4225-9f24-c379da083a32\browser_sandbox\screenshots\` (including `step_4_shot_1.png`, `step_6_shot_1.png`, `step_10_shot_1.png`, `step_14_shot_1.png`, `step_16_shot_1.png`, `step_32_shot_1.png`, `step_34_shot_1.png`, `step_34_shot_2.png`, `step_36_shot_1.png`, `step_36_shot_2.png`) and host-observed final screenshot `C:/Users/gjaya/.gemini/antigravity/brain/9035fa29-f676-4d4c-adb0-aa8c7a0dd8cf/browser_evidence/cd04cc54-0c3c-4225-9f24-c379da083a32/final_step_36.png`.
- **Tests & Build Rerun After Final Edit (`minWidth: "280px"`):**
  - `cd frontend && npx tsc --noEmit && npm run build`: **0 errors, 40 modules transformed, built in 608ms**.
  - `.venv/bin/pytest tests/test_phase5_part_b.py -v` (against `gamut_test`): **10 passed, 2 warnings in 4.27s**.
  - `audit_preservation.py`: **5/5 protected SHA-256 MATCH; `gamut` DB unchanged**.

---

## 6. Remaining Issues / Limitations

1. **Write-path UI actions (`TP`/`FA`/`Unclear` label submission & R3 adjudication) not clicked in live `gamut` browser session:** Preserved `gamut` DB read-only; write paths are verified via `tests/test_phase5_part_b.py` against `gamut_test`.
2. **2,000+ workflow corpus not imported/scanned:** Excluded per instructions; `78` eligible (`81` total) Part B workflows and `0` genuine human labels remain in `gamut`.
3. **Part A initial tab-switch aborted requests:** Switching to Part A logged 3 transient `status: 0` aborted duplicate fetches before settled `200 OK` responses (non-blocking; Part A rendered cleanly).
