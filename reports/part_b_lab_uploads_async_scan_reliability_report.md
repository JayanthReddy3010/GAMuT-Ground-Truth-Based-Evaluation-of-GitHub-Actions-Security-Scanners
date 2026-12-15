# GAMuT — Checkpoint 4.1: Lab/Uploads Async Scan Reliability Report

**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Status:** **FIXED & VERIFIED** (Checkpoint 5 remains **NOT STARTED**, awaiting separate owner approval)

---

## 1. Original Failure & Reproduction

- **Reported Symptom:** Selecting cases/workflows in Lab/Uploads and triggering **Run Async Scan (`POST /api/v1/experiments`)** did not complete or report clear status/errors.
- **Live Database Evidence (`gamut`, read-only):**
  - Inspecting `experiment` and `job` tables showed interactive Experiments `#5, #6, #8, #9, #10, #11, #12, #13` stuck with all jobs in `state = 'queued'` (e.g., Experiment `#13`, `Case #307`, `24` `scan_variant` jobs in `queued` state, `Execution Statuses: {}`).
  - `ps aux | grep -E 'gamut|worker'` confirmed only `uvicorn` (`127.0.0.1:8000`) and `vite` (`127.0.0.1:5173`) were running; **no background `gamut worker` process was active**.
- **Code Inspection & Isolated Reproduction Findings:**
  1. **Invisible worker-absence stall & infinite polling (`LabTab.tsx`, `experiments.py`):** `GET /api/v1/experiments/{id}/progress` returned only `{total_jobs, job_states, execution_statuses}` without `queued_without_worker`, `all_terminal`, or `job_errors`. `LabTab.tsx` polled indefinitely every `1500ms`, silently swallowed polling errors (`catch { // ignore transient poll errors }`), and gave no indication when jobs were queued with no worker claiming them or when jobs failed with `job.error`.
  2. **Multi-case / multi-workflow silent fallback (`src/gamut/api/experiments.py`):**
     - `case_spec.case_ids` (selecting one or multiple existing cases) was not handled.
     - Passing `operator_id` + `target` with `len(workflow_ids) > 1` silently fell through `elif op_id and op_target and len(wf_ids) == 1:` into `else:` (scanning `original` variants instead of failing fast or honoring `case_ids`).
     - `explicit_variant_ids` silently ignored missing variant IDs instead of returning `404`.
  3. **Unsafe `res.json()` parsing (`LabTab.tsx`):** `handleUploadFile`, `runExperiment`, `runPreview`, `runCustomValidate`, and `promoteExperiment` called `await res.json()` unconditionally, risking a `SyntaxError` on non-JSON error responses.

---

## 2. Root Cause Summary

1. **Operational / UI Feedback Gap:** `POST /api/v1/experiments` only enqueues `scan_variant` jobs in PostgreSQL (`202 Accepted`); without a running worker (`python -m gamut worker`), jobs stay `queued` indefinitely while the frontend neither stopped polling on terminal states nor informed the user that no worker had claimed the queued jobs.
2. **Backend Multi-Case / Validation Gap:** `src/gamut/api/experiments.py` lacked `case_ids` support, silently ignored `operator_id`/`target` when `len(workflow_ids) != 1`, and did not expose `job_errors`, `all_terminal`, or `queued_without_worker` in `/progress`.

---

## 3. Files Changed & Before/After Behavior

| File | Change | Before → After |
|---|---|---|
| `src/gamut/api/experiments.py` | Added `case_spec.case_ids` support (single/multiple cases, `422` invalid, `404` missing, `409` workflow mismatch), explicit `422` when `operator_id`/`target` is used with `len(wf_ids) != 1`, `404` on missing `explicit_variant_ids`, and `job_errors` / `all_terminal` / `queued_without_worker` on `GET /experiments/{id}/progress`. | Before: silent fallback to `original` variants on multi-workflow operator calls; no `case_ids`; no worker/error hints in `/progress`. After: strict validation + multi-case support + structured progress/error signals. |
| `frontend/src/components/LabTab.tsx` | Added `parseJsonSafe`, `submittingRun` disable state, error surfacing on poll failures, automatic polling stop on `all_terminal` **and** after 3 consecutive `queued_without_worker` polls (~4.5s) with `(auto-polling paused)` + `.venv/bin/gamut worker --experiment-id <ID> --once` guidance, and red `lab-job-errors` list when `job_errors` exist. | Before: swallowed poll errors, polled forever, showed `{"queued": 24}` with no explanation. After: stops polling on completion or worker-unavailable stall, surfaces errors, and explains how to start the worker. |
| `tests/test_phase8_lab_and_uploads.py` | Added `test_phase8_lab_async_scan_single_multi_cases_errors_and_worker_lifecycle`. | Covers empty selection, invalid/missing `case_ids`, operator with >1 workflow, single & multiple `case_ids`, idempotent replay, `queued_without_worker`, worker execution (`completed_zero_findings`, `timed_out`, `failed`), stale-job crash/restart recovery (`6/6` canonical executions, `0` duplicates), `job_errors`, `all_terminal`, and `/results` retrieval on `gamut_test`. |

---

## 4. Operational Worker Verification & Test Results

### A. Documented Worker Startup & WSL Verification
- **Documented Mechanism (`docs/SETUP_GUIDE.md`, `README.md`):** The worker is invoked via the console entry point `.venv/bin/gamut worker --once` or `.venv/bin/gamut worker --experiment-id <ID>` (note: `python -m gamut` is not supported because `src/gamut/__main__.py` does not exist).
- **CLI Help & Startup Verified:**
  - `.venv/bin/gamut worker --help` → exit `0` (`--worker-id`, `--once`, `--experiment-id`).
  - `POSTGRES_DB=gamut_test .venv/bin/gamut worker --once --worker-id w-op-verify` → exit `0`, output `processed=0` (cleanly connected to `gamut_test`, leaving `gamut` untouched).

### B. Automated Backend & Lint Checks (`gamut_test` only)
- **Phase 8 Checkpoint 4.1 suite (including single-case, multi-case, and stale-job restart/recovery):** `.venv/bin/pytest tests/test_phase8_lab_and_uploads.py -v` → **`7 passed, 2 warnings in 3.17s`**.
- **Ruff lint:** `.venv/bin/ruff check --ignore B008,E501 src/gamut/api/experiments.py tests/test_phase8_lab_and_uploads.py` → **`All checks passed!`**.
- **Full non-Docker suite (prior to final `LabTab.tsx` / recovery-test append):** `.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k 'not docker' -q` → **`154 passed, 2 deselected, 2 warnings in 44.18s`**.

### C. Live API & Frontend Build / Browser Verification
- **Frontend build (post-final edit):** `cd frontend && npx tsc --noEmit && npm run build` → **`0` errors, `40` modules transformed, built in `643ms`**.
- **Live `/progress` API against `gamut`:**
  - `GET /api/v1/experiments/13/progress` → `200 OK`: `total_jobs=24`, `job_states={'queued': 24}`, `all_terminal=False`, `queued_without_worker=True`.
  - `GET /api/v1/experiments/4/progress` → `200 OK`: `total_jobs=24`, `job_states={'completed': 24}`, `execution_statuses={'completed_with_findings': 15, 'completed_zero_findings': 9}`, `all_terminal=True`, `queued_without_worker=False`.
- **Live Browser Verification (`http://127.0.0.1:5173/`, read-only on `gamut`):**
  - *Method:* Built-in browser subagent (standalone `@playwright/test` / `ms-playwright` is not installed in WSL, so no Playwright test suite is claimed).
  - *Checks:* `0` console errors, `0` HTTP `>= 400` requests across `33` requests; missing-selection validation banners verified (`"Select workflow, operator, and target first."` and `"Upload a valid workflow YAML first."`, `0` `POST /api/v1/experiments` calls); pure live preview + 11 independent validation checks verified on Workflow `#18` (`P1`).
  - *Evidence:* `C:/Users/gjaya/.gemini/antigravity/brain/9035fa29-f676-4d4c-adb0-aa8c7a0dd8cf/browser_evidence/cd04cc54-0c3c-4225-9f24-c379da083a32/final_step_74.png`.

### C. Preservation & Scope Confirmation
- **Protected SHA-256 Hashes (`audit_preservation.py`):** `5/5` **MATCH** (`scanners.lock`, `truth/capability.yaml`, `part_a_manifest.json`, `part_a_v2_manifest.json`, `part_a_v2_metrics_e2.json`).
- **Live `gamut` Database:** No test data written to `gamut`; Experiment `#7` (`624` canonical executions) and live `gamut` triggers remain untouched (`workflow=138`, `case=307`, `variant=1304`, `experiment=11`, `execution=7926`, `finding=8789`, `match=9284`).
- **Corpus Expansion Statement:** **No new corpus workflows were fetched, imported, or scanned.** Checkpoint 5 has **not** started and remains gated on explicit owner approval.

---

## 5. Remaining Limitations
1. Async Lab/Upload execution still requires a running background worker (`python -m gamut worker`) to transition `queued` jobs to `completed`/`failed`; the UI now surfaces this clearly (`lab-worker-hint`) instead of hanging silently.
2. Standalone Playwright (`@playwright/test`) is not installed in WSL; browser verification used the interactive browser subagent.
3. Docker scanner tests (`test_phase1_probes.py`, `test_phase3_real_scanners.py`, `-k 'docker'`) were excluded per scope rules.
