# GAMuT — Lab Automatic Background Worker Fix & Verification Report

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Verdict:** **ACCEPTED WITH DOCUMENTED LIMITATIONS**

---

## 1. Root Cause Analysis (with Code References)

1. **No background worker started by the application lifecycle (`src/gamut/api/app.py`):**
   - `create_app()` created `FastAPI(title="GAMuT API", version="0.4.0")` with **no `lifespan` handler**, so starting the supported backend (`uvicorn gamut.api.app:create_app --factory` or `uvicorn gamut.api.app:app`) only served HTTP endpoints.
   - `POST /api/v1/experiments` (`src/gamut/api/experiments.py`) persisted the `Experiment` and enqueued `scan_variant` jobs in PostgreSQL (`state = 'queued'`) via `enqueue_scan_jobs()` (`src/gamut/jobs/queue.py`), returning `202 Accepted`, leaving jobs unclaimed unless `.venv/bin/gamut worker` (`src/gamut/cli.py`) was manually invoked in WSL.
   - Live `gamut` DB inspection confirmed `13` interactive experiments (`#5, #6, #8, #9, #10, #11, #12, #13, #14, #17, #18, #19, #20`) had accumulated `274` `queued` `scan_variant` jobs (`#18` and `#19` each had `1` completed from `--once` and `23` still `queued`).
2. **Permanent polling pause in the Lab UI (`frontend/src/components/LabTab.tsx`):**
   - After `3` consecutive `queued_without_worker` responses (`~4.5s`), `LabTab.tsx` permanently cleared its `setInterval`, set `pollingPaused = true`, and instructed the user to manually run `.venv/bin/gamut worker --experiment-id <ID> --once` and click **Refresh**.
3. **FIFO queue head-of-line delay on backlog:**
   - `claim_next_job()` (`src/gamut/jobs/queue.py`) orders globally by `(created_at ASC, id ASC)`, meaning a newly submitted Lab experiment in an environment with older queued jobs would wait behind all earlier queued jobs unless prioritized on submission.

---

## 2. Existing Architecture & Chosen Solution

- **Chosen Solution:** Integrated a single, bounded, supervised background worker thread (`WorkerManager` in `src/gamut/worker/manager.py`) directly into FastAPI's `lifespan` context manager (`src/gamut/api/app.py`), paired with immediate interactive experiment wakeup (`notify_experiment`) and adaptive frontend polling (`LabTab.tsx`).
- **Why this fits GAMuT:**
  - Reuses the existing PostgreSQL `FOR UPDATE SKIP LOCKED` job queue (`src/gamut/jobs/queue.py`), `process_one_job` (`src/gamut/worker/runner.py`), pinned Docker scanner adapters, raw output storage, and idempotency primitives (`gamut_claim_execution` / `gamut_retry_execution`).
  - Avoids spawning per-experiment fire-and-forget subprocesses or adding extra container/broker dependencies (`max_workers = 1`, zero extra Python interpreter RAM overhead in WSL2).
  - Supports disabling in-process worker execution via `GAMUT_AUTO_WORKER=0` when running a dedicated external `.venv/bin/gamut worker` process.

---

## 3. Files Changed

| File | Change |
| --- | --- |
| `src/gamut/worker/manager.py` *(new)* | `WorkerManager` supervising 1 daemon thread: idempotent `start()`, graceful `stop(timeout=5.0)`, `notify_experiment(exp_id)` priority wakeup queue, transient-error catch + exponential backoff (`2s`–`15s`), and `status()` snapshot. |
| `src/gamut/api/app.py` | Added `_lifespan(application)` to initialize/reuse `app.state.db_engine`, start `WorkerManager` on startup, and stop it gracefully on shutdown. |
| `src/gamut/api/experiments.py` | Added `worker_manager.notify_experiment(exp.id)` in `create_experiment` (new & queued-replay), `GET /api/v1/worker/status`, and `"worker_status"` in `GET /api/v1/experiments/{id}/progress`. |
| `frontend/src/components/LabTab.tsx` | Replaced permanent `setInterval` pause with adaptive `setTimeout` polling (`1500ms` active, `5000ms` backoff when `queued_without_worker` persists; stops only on `all_terminal`), and updated `lab-worker-hint` / `lab-worker-error` to display live `worker_status` without requiring manual WSL worker commands. |
| `docs/SETUP_GUIDE.md` | Documented automatic worker startup (`GAMUT_AUTO_WORKER=1` default) and external worker mode (`GAMUT_AUTO_WORKER=0` + `.venv/bin/gamut worker`). |
| `.env.example` | Documented `GAMUT_AUTO_WORKER=1`. |
| `tests/test_phase8_lab_and_uploads.py` | Added `test_phase8_auto_worker_lifecycle_and_e2e_execution` and `test_phase8_auto_worker_error_recovery_and_disabled_mode` (isolated to `gamut_test`). |

---

## 4. Worker Lifecycle Design

1. **Startup:** `_lifespan` starts `WorkerManager` once (`threading.Lock` prevents duplicate threads). `GAMUT_AUTO_WORKER=0|false|no|off` disables it cleanly.
2. **Wakeup & Prioritization:** `POST /api/v1/experiments` calls `worker_manager.notify_experiment(exp.id)` and sets `_wake_event`. `WorkerManager` drains the notified `experiment_id` first (so new Lab scans start immediately even if older queued jobs exist) and then falls back to global FIFO (`experiment_id=None`).
3. **Concurrency Safety:** `claim_next_job()` uses `SELECT ... FOR UPDATE SKIP LOCKED`, and `_claim_or_reuse_execution()` enforces one canonical execution per `(experiment_id, scanner_id, variant_id)`.
4. **Error Recovery:** Unexpected exceptions in `process_one_job` are caught, logged, exposed via `status()["last_error"]`, and retried after `min(2.0 * consecutive_errors, 15.0)s` backoff.
5. **Shutdown:** `_lifespan` calls `manager.stop(timeout=5.0)` to signal `_stop_event` and join the worker thread before disposing the engine (if owned).

---

## 5. Startup Instructions

- **Local Development (Automatic Worker):**
  1. `docker compose up -d` (PostgreSQL 16 on `127.0.0.1:5433`)
  2. `.venv/bin/uvicorn gamut.api.app:create_app --factory --host 127.0.0.1 --port 8000` (starts API + supervised worker automatically)
  3. `cd frontend && npm run dev -- --host 127.0.0.1 --port 5173`
- **Dedicated External Worker Deployment:**
  - Set `GAMUT_AUTO_WORKER=0` on the API server and run `.venv/bin/gamut worker` (or `--experiment-id <ID>`) in a separate supervised process/container.

---

## 6. Tests Executed & Exact Results

All automated DB-writing tests verified `SELECT current_database() == 'gamut_test'`:

1. **Phase 8 Lab, Upload & Auto-Worker Suite (`gamut_test`):**
   - Command: `.venv/bin/pytest tests/test_phase8_lab_and_uploads.py -v`
   - Result: **`9 passed, 2 warnings in 5.86s`** (covers single/multi-case queueing, idempotent replay, `WorkerManager` lifecycle & idempotent `start()`, automatic claiming & execution without manual CLI, graceful shutdown, `GAMUT_AUTO_WORKER=0` mode, and transient error recovery).
2. **Full Non-Docker Pytest Suite (`gamut_test`):**
   - Command: `.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k 'not docker' -q`
   - Result: **`157 passed, 2 deselected, 2 warnings in 44.05s`**.
3. **Ruff Lint:**
   - Command: `.venv/bin/ruff check --ignore B008,E501 src/gamut/worker/manager.py src/gamut/api/app.py src/gamut/api/experiments.py tests/test_phase8_lab_and_uploads.py`
   - Result: **`All checks passed!`**
4. **Frontend TypeScript & Production Build:**
   - Command: `cd frontend && npx tsc --noEmit && npm run build`
   - Result: **PASS** (`41 modules transformed`, built in `553ms`).

---

## 7. End-to-End Live UI & Real Docker Scanner Evidence (`gamut_test`)

Verified live via browser subagent (`78ba7f91-8cf0-47e7-a662-0ec473569e22`) against `http://127.0.0.1:5173/` and an isolated `gamut_test` FastAPI backend (`127.0.0.1:8000`, `SEEDED_WF_ID=1` `owner/e2e-live-test`):

1. Selected `owner/e2e-live-test`, Operator `P1 (excessive_permissions)`, Target `permissions (L1..L1)`, and scanner `actionlint (1.7.12)`.
2. Clicked **Run Async Scan (POST /api/v1/experiments)** (`HTTP 202`).
3. **Without clicking Refresh and without running any manual CLI command:**
   - `8–10. Experiment #1 Progress & Results` appeared immediately.
   - No `(auto-polling paused)` or manual `.venv/bin/gamut worker` notice appeared.
   - Automatic polling (`GET /api/v1/experiments/1/progress` and `/results`) transitioned `Total Jobs: 3` -> `Job States: {"completed":3}`, `Execution Statuses: {"completed_zero_findings":3}`.
   - Real Docker `actionlint (1.7.12)` execution rows populated automatically (`#1 hardened 442 ms`, `#2 mutant 333 ms`, `#3 twin 346 ms`, with `Raw / Logs` evidence buttons).
   - **Browser console errors:** `0`; **HTTP `>= 400` responses:** `0`.
   - **Host-verified screenshot:** `C:/Users/gjaya/.gemini/antigravity/brain/9035fa29-f676-4d4c-adb0-aa8c7a0dd8cf/browser_evidence/78ba7f91-8cf0-47e7-a662-0ec473569e22/final_step_18.png`.

---

## 8. Before-and-After Behaviour

| Aspect | Before | After |
| --- | --- | --- |
| Backend startup | Only HTTP API started; no worker running | FastAPI `lifespan` starts supervised `WorkerManager` (`GAMUT_AUTO_WORKER=1`) |
| Clicking **Run Async Scan** | Jobs stayed `queued` indefinitely until manual `.venv/bin/gamut worker --experiment-id <ID> --once` | `WorkerManager` wakes immediately, prioritizes the experiment, executes scanners, and persists results |
| Lab UI polling | Permanently stopped after 3 `queued_without_worker` polls (`auto-polling paused`) | Adaptive polling (`1.5s` active, `5s` backoff while queued) with live `worker_status` diagnostics; updates automatically until `all_terminal` |

---

## 9. Database & Protected Artifact Preservation Verification

Verified via `audit_preservation.py` **after** all tests and live E2E verification:
- **Protected SHA-256 Hashes (`5/5` MATCH):**
  - `scanners.lock`: `MATCH`
  - `truth/capability.yaml`: `MATCH`
  - `data/bases/part_a_manifest.json`: `MATCH`
  - `data/bases/part_a_v2_manifest.json`: `MATCH`
  - `results/part_a_v2_metrics_e2.json`: `MATCH`
- **Live `gamut` DB Row Counts (unchanged):**
  - `workflow=468`, `case=312`, `variant=1649`, `experiment=18`, `execution=10568`, `finding=14962`, `match=9284`.
- **`/home/gjaya/gamut_github_publication`:** Untouched.

---

## 10. Known Limitations & Outstanding Issues

1. **Docker-tagged unit test files (`tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`, `-k 'not docker'`)** were excluded from the batch `pytest` run; real Docker execution was verified directly via the live `actionlint` E2E run on `gamut_test` and `tests/test_phase8_lab_and_uploads.py`.
2. **Existing queued backlog in live `gamut`:** When the live `gamut` backend is started with `GAMUT_AUTO_WORKER=1`, newly submitted Lab experiments are prioritized immediately via `notify_experiment`, while the `274` pre-existing `queued` interactive jobs (`#5`–`#20`) will begin draining in FIFO order whenever the worker is idle.
3. **Standalone `@playwright/test` CLI** is not installed in WSL; browser E2E verification was performed via the built-in browser subagent.

---

## 11. Final Verdict

**ACCEPTED WITH DOCUMENTED LIMITATIONS**
