# GAMuT — Phase 5 Recovery and Implementation Audit Report

**Date:** 2026-12-07  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`  
**Repository:** `/home/gjaya/gamut`  

---

## 1. Current Git Baseline and Working-Tree State

- **Branch:** `master`
- **HEAD Commit:** `363d8c0` (`feat: implement GAMuT Phase 3 execution engine`)
- **Alembic Revision:** `85070695e5ac (head)`
- **Pre-existing Phase 0–4 uncommitted changes (preserved):**
  - Modified: `src/gamut/api/app.py`, `src/gamut/cli.py`, `src/gamut/scanners/registry.py`, `src/gamut/validate/predicates.py`, `tests/test_phase2_mutation_engine.py`, `tests/test_phase3_queue_worker_and_api.py`
  - Untracked: `src/gamut/match/`, `src/gamut/metrics/`, `src/gamut/api/evaluation.py`, `docs/phase4_matching_and_metrics.md`, `tests/test_phase4_*.py`
- **Protected resources verified untouched:** `.env`, `truth/`, `scanners.lock`, `gamut_pgdata` volume, Windows PostgreSQL (5432), and SkillSphere resources.

---

## 2. Existing Phase 5 Files and Changes

- **Core Part A & provenance:** `src/gamut/part_a/__init__.py`, `src/gamut/part_a/provenance.py`, `src/gamut/part_a/synthetic.py`, `src/gamut/part_a/selection.py`, `src/gamut/part_a/pipeline.py`, `src/gamut/part_a/benchmark.py`
- **Worker bundle & graceful shutdown (minimal edits):** `src/gamut/worker/runner.py`
- **Runner CLI:** `scripts/run_part_a.py`
- **Human audit tooling (§27.1):** `src/gamut/audit/__init__.py`, `src/gamut/audit/service.py`, `src/gamut/api/audit.py`
- **Documentation & tests:** `docs/phase5_licensing_and_provenance.md`, `docs/reviewer_guide.md`, `tests/test_phase5_part_a_and_audit.py`
- **Generated data:** `data/bases/part_a_manifest.json`, `data/cases/README.md`, 340 case directories under `data/cases/`, and `7,052` raw evidence files under `data/runs/`.

---

## 3. Dataset Reconciliation, Audit, and Integrity Results

### 3.1 Reconciliation Table (`part_a_manifest.json` vs PostgreSQL & `data/cases/`)

- **Authoritative `part_a_manifest.json` SHA-256:** `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`

| Artifact / Metric | `part_a_manifest.json` | PostgreSQL DB | Filesystem (`data/cases/`) | Delta (DB − Manifest) |
|---|---:|---:|---:|---:|
| Total base workflows | **57** | **60** | — | **+3** |
| Real bases (`part='A'`) | 37 | 37 | — | 0 |
| Synthetic bases (`part='synthetic'`) | 20 | 23 | — | **+3** |
| Total cases | **312** | **340** | **340** dirs | **+28** |
| Accepted & validated cases | 312 | 340 (`valid=true`) | 340 | **+28** |
| Orphan variants / duplicate cases / duplicate workflows | — | `0` / `0` / `0` | — | 0 |

### 3.2 Exact Explanation of the +3 Workflows and +28 Cases

1. **Exact 3 additional `workflow` rows in DB (`id` = 44, 45, 46):**
   - `44`: `.github/workflows/syn_docker_container_ci.yml` (`file_hash=2a6720b0f27c...`, `valid=True`)
   - `45`: `.github/workflows/syn_docker_node_container.yml` (`file_hash=af75b06e286f...`, `valid=True`)
   - `46`: `.github/workflows/syn_docker_push_release.yml` (`file_hash=8bb4b20eb66e...`, `valid=True`)
   - **Cause:** The initial `generate` run persisted 16 synthetic workflows where these 3 used nested `container: {image: ...}`. After editing them to string `container: ...` so `U3` matched, the second `generate` run computed new `file_hash` values and inserted `workflow` rows `54`, `55`, `56`, leaving `44`, `45`, `46` in PostgreSQL while overwriting `part_a_manifest.json` with the 57-base / 312-case output.
2. **Exact 28 additional `case` rows in DB:**
   - **15 cases** on `workflow_id IN (44, 45, 46)` (5 cases each).
   - **13 cases** (1 each on `workflow_id` `3, 11, 14, 16, 21, 38, 39, 40, 41, 42, 43, 51, 52`, primarily `secrets_exposure`) created during the first `generate` run under the initial `OPERATOR_PRIORITY` before `I1`/`I3` priority was raised and capped at `max_cases_per_base=6`.
   - **Validation & status:** All **28** additional cases passed all independent Phase 2 validators (`validation->>'valid' = true`) and have `review_status = 'accepted'`.
   - **Non-independence note:** Pairs `(44, 54)`, `(45, 55)`, and `(46, 56)` represent pre-edit and post-edit versions of the same 3 synthetic container workflows. This must be documented in the final Phase 5 report (`part_a_manifest.json` and DB do not currently describe identical sets; DB + `data/cases/` hold the full 60-base / 340-case superset).

### 3.3 Class Breakdown, Variant Integrity, and Evidence Integrity

- **Accepted Cases in DB (`340` total across `60` bases):**
  - `excessive_permissions`: `79` cases across `36` distinct bases
  - `injection`: `65` cases across `36` distinct bases
  - `privileged_triggers`: `31` cases across `31` distinct bases
  - `secrets_exposure`: `88` cases across `47` distinct bases
  - `unpinned_dependencies`: `77` cases across `37` distinct bases
- **Variant & Hash Integrity:** `1,360` total variants (`1,020` distinct `mutant`/`hardened`/`twin` target variants); `0` missing files and `0` SHA-256 mismatches across all `1,360` files.
- **Raw Evidence Integrity:** `0` completed executions with `raw_output_hash IS NULL`; `7,052` raw evidence files stored under `data/runs/`.
- **Cross-file Bundle Forwarding:** `src/gamut/worker/runner.py` loads sibling files from `storage_path.parent / "bundle"` when `variant.bundle_hash` is set and passes `bundle_files` to `prepare_workspace`.

---

## 4. Existing Benchmark Execution State

- **Active Processes / Containers:** `0` `run_part_a.py` processes running; `0` orphaned scanner Docker containers running (`gamut-postgres` healthy on `127.0.0.1:5433`).
- **Experiment:** `1` (`source='benchmark'`)
- **Scanners:** All `8` pinned scanners (`actionlint`, `gitleaks`, `octoscan`, `poutine`, `scharf`, `scorecard`, `semgrep`, `zizmor`) verified against `truth/capability.yaml` (`frozen: true`, `review_status: approved`) and `scanners.lock`.

---

## 5. Root Cause of the `Empty log` Problem

1. `scripts/run_part_a.py` did not enable line-buffered stdout/stderr and emitted output only after all 8,160 jobs finished.
2. `run_worker_loop` (`src/gamut/worker/runner.py`) and `run_part_a_workers` (`src/gamut/part_a/benchmark.py`) produced zero periodic progress logs.
3. Consequently, stdout/stderr stayed at 0 bytes for the entire run, causing Antigravity's task log (`task-1183.log`) to appear empty even though 6 worker threads were actively executing containers at ~180 jobs/min.

---

## 6. Completed, Pending, Failed, and Interrupted Job Counts

Verified from PostgreSQL (`job` and `execution` tables):

| Metric | Count |
|---|---:|
| Total `job` rows (`1,020` target variants × `8` scanners) | **8,160** |
| `completed` jobs (49.0%) | **4,001** |
| `queued` jobs | **4,153** |
| `running` (interrupted) jobs (`part-a-worker-1..6`) | **6** |
| `failed` jobs | **0** |
| `timed_out` executions | **0** |
| Canonical `incomplete` executions (matching the 6 interrupted jobs) | **6** |
| Persisted `finding` rows | **5,993** |

Per-scanner canonical executions completed: `zizmor` (501), `actionlint` (501), `poutine` (501), `gitleaks` (500), `octoscan` (500), `scharf` (500), `scorecard` (500), `semgrep` (498).

---

## 7. Resume, Database Constraints, and Idempotency Evidence

1. **Completed work is skipped without duplication:** `enqueue_missing_part_a_jobs` queries canonical `Execution` rows with `status IN ('completed_with_findings', 'completed_zero_findings', 'unsupported', 'skipped')` and active `Job` rows (`queued`, `running`), skipping all `4,001` completed and `4,159` queued/running pairs (`0` duplicate jobs enqueued on rerun).
2. **PostgreSQL advisory lock prevents concurrent execution:** `run_part_a_benchmark_and_eval` acquires `pg_try_advisory_lock(903505)` on a dedicated connection and raises `RuntimeError` if another benchmark instance holds it.
3. **Safe recovery of the 6 interrupted jobs:** Only while holding the exclusive advisory lock `903505` (proving no active benchmark workers exist), startup calls `recover_stale_jobs(session, stale_after_seconds=0, max_attempts=3)`, resetting the 6 `running` jobs (`attempts=1 < 3`) to `queued`. Normal worker-loop ticks continue using `stale_job_seconds=300`.
4. **PostgreSQL unique indexes prevent duplicate executions, findings, matches, and audit rows:**
   - `execution`: `uq_execution_canonical` (`UNIQUE (experiment_id, scanner_id, variant_id) WHERE is_canonical = true`) and `uq_execution_attempt` (`UNIQUE (experiment_id, scanner_id, variant_id, attempt_number)`). `_claim_or_reuse_execution` retires any `incomplete` execution via `gamut_retry_execution` before creating a new canonical attempt, and `_persist_findings` commits atomically in the same transaction as `gamut_complete_execution` and `complete_job`.
   - `match`: `uq_match_exp_case_scanner_tol` (`UNIQUE (experiment_id, case_id, scanner_id, tolerance_used)`), checked by `run_matching_for_experiment` before insert.
   - `audit`: `uq_audit_case_rev` (`UNIQUE (case_id, reviewer, revision)`).
5. **Graceful `SIGINT`/`SIGTERM` handling:** Signal handlers set `stop_event`, causing `run_worker_loop` to finish its in-flight container run and exit cleanly without leaving orphaned containers or running evaluation on partial data (`status="interrupted"`).
6. **Matcher fix:** `benchmark.py` now calls `run_matching_for_experiment(..., tolerances=ALLOWED_TOLERANCES)` and aggregates `list[MatchDecision]` outcomes directly.

---

## 8. Duplicate Implementation Findings

No duplicate queue, runner, or matcher implementations were created. The existing Phase 3 `Job` queue, `run_worker_loop`, and Phase 4 `run_matching_for_experiment` / `compute_benchmark_metrics` are reused directly.

---

## 9. Human Audit Tooling Verification

- Implemented and verified in `src/gamut/audit/service.py`, `src/gamut/api/audit.py`, and `docs/reviewer_guide.md` (with 2 worked examples per core class).
- **Verified properties:** fixed-seed stratified sampling, per-reviewer randomized order, strict blinding (no scanner findings or other reviewer labels exposed), append-only revisioned `R1`/`R2` submissions, completion-locked Cohen's kappa (`pending_human_review` until all paired cases are completed), and `R3` append-only adjudication moving failed/unsure cases to `needs_review`.
- **Empirical audit status:** `0` `audit` rows in DB (`pending_human_review`); no synthetic R1/R2 labels or kappa values fabricated.

---

## 10. Minimal Required Corrections Applied

1. **`src/gamut/worker/runner.py`:** Added `stop_event: threading.Event | None` to `run_worker_loop` for graceful worker drain on `SIGINT`/`SIGTERM`.
2. **`src/gamut/audit/service.py`:** Updated `adjudicate_audit_case` to append an `Audit` row (`reviewer=adjudicated_by`) rather than `UPDATE` (respecting `gamut_app` append-only privileges on `audit`).
3. **`src/gamut/part_a/benchmark.py` & `scripts/run_part_a.py`:**
   - Added PostgreSQL advisory lock (`903505`) preventing concurrent benchmark runs.
   - Added startup `recover_stale_jobs(..., stale_after_seconds=0)` under the advisory lock.
   - Added line-buffered stdout, persistent timestamped log file (`data/runs/logs/part_a_benchmark_<ts>.log`), and 10s progress monitor (`completed/total`, `queued`, `running`, `failed`, `timed_out`, per-scanner counts).
   - Added `SIGINT`/`SIGTERM` handler draining active workers cleanly and returning `status="interrupted"` without running final evaluation on partial data.
   - Fixed `run_matching_for_experiment(..., tolerances=ALLOWED_TOLERANCES)` return-value handling.

---

## 11. Tests Performed and Actual Results

- `ruff check src tests`: **All checks passed!**
- `git diff --check`: **Passed (exit code 0).**
- `.venv/bin/pytest -v` (full Phase 0–5 regression suite): **117 passed, 0 failed, 0 skipped in 33.63s** (including all 5 focused Phase 5 tests in `tests/test_phase5_part_a_and_audit.py` and all PostgreSQL/worker/matcher/metrics regression tests).
- `.venv/bin/python scripts/run_part_a.py --help`: Verified `--step {generate,benchmark,audit-sample,all}`, `--workers WORKERS`, and `--log-file LOG_FILE` are supported.
- Restored the mid-benchmark PostgreSQL snapshot (`9.7M` dump) after the full test suite and verified exact row counts (`60` workflows, `340` cases, `8,160` jobs, `4,001` completed, `4,153` queued, `6` running, `5,993` findings).

---

## 12. Recommended Exact Command for the Next Benchmark Run

Run in a dedicated foreground WSL2 terminal session (with `PYTHONUNBUFFERED=1`) so live progress streams continuously and logs persist to disk:

```bash
cd /home/gjaya/gamut
PYTHONUNBUFFERED=1 .venv/bin/python -u scripts/run_part_a.py \
  --step benchmark \
  --workers 6 \
  --log-file data/runs/logs/part_a_benchmark_resume.log
```

To monitor from another terminal if needed:

```bash
tail -f /home/gjaya/gamut/data/runs/logs/part_a_benchmark_resume.log
```

---

## 13. Remaining Phase 5 Requirements

1. Resume and complete the remaining `4,159` (`4,153` queued + `6` recovered) scanner jobs using the command above, then allow `run_part_a_benchmark_and_eval` to run Phase 4 matching and export `results/part_a_metrics.json` and `results/part_a_execution_summary.json`.
2. Generate the blinded 60-case human audit sample (`scripts/run_part_a.py --step audit-sample`) against the final accepted Part A cases (leaving empirical Cohen's kappa `pending_human_review` until real R1/R2 reviewers complete it).
3. Run the full regression suite (`pytest -v`, `ruff check src tests`, `git diff --check`) safely against a backed-up/restorable DB state.
4. Write the final Phase 5 Part A acceptance report (`docs/phase5_part_a_implementation_and_acceptance_report.md`).

---

## 14. Final Pre-Authorization Scope Check (`part_a_manifest.json`)

**Authoritative Manifest SHA-256:** `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`

### 14.1 Manifest Scope vs Existing 8,160 Jobs

- **Manifest dataset:** **57** workflows, **312** cases, **936** target variants (`312 × 3`), **0** overlap with the `84` variants of the `28` extra cases.
- **Expected manifest job count:** `312 cases × 3 variants (hardened, mutant, twin) × 8 scanners = 7,488 jobs`. (All 8 scanners run on all 3 variants per case; non-evaluable scanner/class pairs under `truth/capability.yaml` are filtered at matching/metrics time so execution reliability and runtime metrics still cover all 8 scanners.)
- **Actual `experiment.id = 1` job grid (`8,160` jobs):** Generated from all **340** DB cases (`1,020` variants × `8` scanner IDs `[17..24]`), because `run_part_a_benchmark_and_eval` queried `Case.review_status == 'accepted'` without filtering to `part_a_manifest.json`.

| Scope Bucket | Workflows | Cases | Variants | Total Jobs | Completed | Queued | Running (`incomplete`) | Failed / Timed Out |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Eligible Manifest (`part_a_manifest.json`)** | **57** | **312** | **936** | **7,488** | **3,881** | **3,601** | **6** | **0 / 0** |
| **Outside Manifest (Excluded Historical)** | **3** (+13 cases on shared bases) | **28** | **84** | **672** | **120** | **552** | **0** | **0 / 0** |
| **Total in DB (`experiment.id = 1`)** | **60** | **340** | **1,020** | **8,160** | **4,001** | **4,153** | **6** | **0 / 0** |

### 14.2 Primary Metrics Isolation Finding (Action Required Before Benchmark Resume)

- **Current behaviour:** `compute_benchmark_metrics` (`src/gamut/metrics/service.py`) filters by `Experiment.source == 'benchmark'`, `Workflow.part IN ('A', 'synthetic')`, and `Case.review_status == 'accepted'`. Because the `28` extra cases currently have `review_status = 'accepted'` and are in `experiment.id = 1`, **they WOULD enter primary metrics unless excluded prior to matching/metrics export**.
- **Non-destructive remediation (no deletions, no manifest changes, no Phase 4 rewrites):**
  1. Transition the `28` non-manifest `Case` rows to `review_status = 'needs_review'` (via `gamut_owner`), preserving all historical `Workflow`, `Variant`, `Case`, `Job`, `Execution`, and `Finding` rows intact.
  2. Scope `run_part_a_benchmark_and_eval` / worker job draining to the `312` manifest `case_ids` (`7,488` jobs: `3,881` completed + `3,601` queued + `6` recovered = `3,607` remaining eligible jobs) and pass `case_ids=manifest_case_ids` to `run_matching_for_experiment`.
  3. Under this remediation, `0` of the `28` extra cases or `3` superseded synthetic workflows (`44, 45, 46`) can enter `compute_benchmark_metrics`.
