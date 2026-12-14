# GAMuT — Phase 6 Section 15 Compliance Remediation Report

**Status:** `PASS`  
**Remediated Gaps:** Raw-finding modal drill-down (`PARTIAL` -> `PASS`) and Visual Chart Completion (`PARTIAL` -> `PASS`).

---

## 1. Stage 2.1 — Raw-Finding Modal Drill-Down

- **Backend (`src/gamut/api/part_a.py`):**
  - Added `GET /api/v1/part-a/findings/{finding_id}` (`get_part_a_finding_detail`).
  - Returns stored `Finding` record (`id`, `execution_id`, `scanner_id`, `scanner_name`, `scanner_version`, `rule_id`, `mapped_class`, `file`, `line_start`, `line_end`, `severity`, `message`, `raw`) and parent `Execution` provenance (`id`, `experiment_id`, `status`, `exit_code`, `runtime_ms`, `input_hash`, `config_hash`, `raw_output_hash`).
  - Returns HTTP `404` (`finding_not_found`) for nonexistent IDs.
- **Frontend (`frontend/src/components/FindingModal.tsx`, `BenchmarkPartATab.tsx`, `ScannersTab.tsx`):**
  - Created `FindingModal` (`data-testid="finding-evidence-modal"`) displaying stored finding metadata, execution SHA-256 provenance, and raw normalized JSON.
  - Wired clickable `#finding_id` buttons in **Benchmark (Part A)** Level 3 `Scanners` subtab and in **Scanners** `Disagreement Explorer`.

---

## 2. Stage 2.2 — Visual Chart Completion

- **Backend (`src/gamut/api/part_a.py`):**
  - Added `GET /api/v1/part-a/scanner-execution-stats` (`get_part_a_scanner_execution_stats`) computing per-scanner `runtime_ms` quantiles (`min`, `p25`, `median`, `p75`, `p95`, `max`), `total_executions`, and status counts (`completed_with_findings`, `completed_zero_findings`, `unsupported`, `skipped`, `failed`, `timed_out`, `incomplete`) directly from canonical `Execution` rows of the stored benchmark experiment (`id = 3`).
- **Frontend (`frontend/src/components/ScannersTab.tsx`):**
  - **Capability Heatmap (`data-testid="capability-heatmap"`):** Pre-registered support matrix across all 8 scanners × 5 weakness classes.
  - **Runtime Box Plot SVG (`data-testid="runtime-boxplot"`):** Renders per-scanner whisker (`min`–`p95`), IQR box (`p25`–`p75`), and `median` line from live `/api/v1/part-a/scanner-execution-stats`.
  - **Execution Status Stacked Bars SVG (`data-testid="status-bars"`):** Renders proportional `completed_with_findings` / `completed_zero_findings` / `failed + timed_out` stacked horizontal bars scaled by `total_executions` (`900` per scanner in Experiment 3).

---

## 3. Verification Evidence

- Backend pytest (`tests/test_phase6_dashboard_api.py` + `tests/test_phase5_part_b.py` on `gamut_test`): `5 passed` (including `FindingModal` provenance endpoint `200`/`404` and `scanner-execution-stats` `8` scanners).
- Frontend build (`tsc --noEmit && vite build`): `0` errors (`dist/` built in `925ms`).
- Playwright E2E (`PHASE6_PLAYWRIGHT_PASS`): verified `runtime-boxplot svg`, `status-bars`, and `finding-evidence-modal` open/close with `0` console/page errors.
