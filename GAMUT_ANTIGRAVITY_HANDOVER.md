# GAMuT — Antigravity Account Handover Document

**Created:** 2026-12-14
**Main Working Repository:** `/home/gjaya/gamut`
**Sole Authoritative Implementation Plan:** `C:\Users\gjaya\OneDrive\Desktop\gamut_documentation\GAMuT_Final_Implementation_Plan_improved.md` (WSL: `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`; referenced in project prompts as `/mnt/data/GAMuT_Final_Implementation_Plan_improved.md`; SHA-256 `67933AA8F828318A718F67E1C2E9EAF14FF94EA4A54A7FAB3A2680BAF7007590`)
*(Note: `/mnt/data/GAMuT_Final_Implementation_Plan_improved.md` was not present on WSL `/mnt/data` in the latest check; the authoritative copy is at `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`.)*

---

## 1. Project Overview & Objectives

**GAMuT** is a GitHub Actions security scanner benchmarking and corpus-analysis platform evaluating **8 pinned static/security scanners** (`actionlint`, `gitleaks`, `octoscan`, `poutine`, `scharf`, `scorecard`, `semgrep`, `zizmor`) across **5 core weakness classes** (`injection`, `excessive_permissions`, `unpinned_dependencies`, `privileged_triggers`, `secrets_exposure`).

- **Part A (Controlled Ground-Truth Evaluation):** Mutated GitHub Actions workflows with deterministic hardened/mutant/safe-twin triplets, independent validation, differential matching (`overlap`, `lines_2`, `lines_5`, `whole_step`), recall with Wilson & cluster-bootstrap CIs, and human/AI-assisted audit workflows.
- **Part B (Real-World Corpus Scan, Comparison & Interactive Section):** Permissive-licensed upstream GitHub Actions workflows scanned natively with no ground truth (measuring finding volume, density, runtime, pairwise Jaccard agreement, and stratified human-labelled finding precision bounds — **never recall or accuracy**).
- **Phase 6–9 Dashboard & Interactive Features:** React + Vite + TypeScript frontend (`http://127.0.0.1:5173`) backed by FastAPI (`http://127.0.0.1:8000`) and PostgreSQL 16 (`127.0.0.1:5433`).

---

## 2. Sole Authoritative Implementation Plan

- **File:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md` (SHA-256 `67933AA8F828318A718F67E1C2E9EAF14FF94EA4A54A7FAB3A2680BAF7007590`).
- **Rules:**
  - Treat this file as the sole source of truth for requirements, architecture, metrics, database schema, API routes, dashboard design, and safety.
  - Do **not** modify the authoritative plan.
  - Do **not** import assumptions from earlier/archived GAMuT implementations.

---

## 3. Mandatory Project Rules & Restrictions

1. **No unauthorized database writes to `gamut`:** Never run tests, Alembic migrations (`alembic upgrade head`), `TRUNCATE`, `DROP`, `DELETE`, or experimental writes against the main `gamut` database.
2. **Test isolation:** All pytest/integration tests must target `gamut_test` using `gamut_app_test` (never `gamut`).
3. **Protected frozen files (must remain unchanged):**
   - `scanners.lock` (`0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81`)
   - `truth/capability.yaml` (`6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d`)
   - `data/bases/part_a_manifest.json` (`9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`)
   - `data/bases/part_a_v2_manifest.json` (`c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b`)
   - `results/part_a_v2_metrics_e2.json` (`a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c`)
   - `data/audit/part_a_audit_sample.json` and `data/audit/part_a_v2_audit_sample.json`
   - Historical Experiment `#3` (Part A) and Experiment `#7` (Part B) records in `gamut`.
4. **No unauthorized scanner/corpus/Git actions:** Do **not** run Docker scanner probes, re-fetch or import the 2,000+ corpus, commit, push, tag, or change Git remotes without explicit owner authorization.
5. **No secret exposure:** Never print passwords, `.env` secrets, or API keys in logs, reports, or commits.

---

## 4. Main Repository vs. Publication Repository Distinction

| Repository | Path | Purpose & Current State | Rules |
|---|---|---|---|
| **Main working repo** | `/home/gjaya/gamut` | Active development, Part A & Part B implementation, remediation, tests, audits, reports (`master` at `97b8857` + uncommitted Part B/docs changes). | **Work ONLY here** for all engineering/testing tasks. |
| **Sanitized publication repo** | `/home/gjaya/gamut_github_publication` | Separate sanitized copy prepared for private GitHub (`master` at `53ecafa`), with restricted files excluded from Git history. | **DO NOT modify** unless explicitly authorized for publication sync. |

---

## 5. Git Preservation Rules & Current Repository Status

- **Branch & HEAD (`/home/gjaya/gamut`):** `master` @ `97b8857`.
- **Current Uncommitted Working-Tree Changes (preserved, do NOT discard or `git reset --hard`):**
  - **Modified tracked files (12):**
    `.gitignore`, `README.md`, `frontend/src/components/CorpusPartBTab.tsx`, `frontend/src/styles.css`, `src/gamut/api/corpus.py`, `src/gamut/part_b/batch.py`, `src/gamut/part_b/corpus.py`, `src/gamut/part_b/metrics.py`, `src/gamut/part_b/sampling.py`, `src/gamut/scanners/normalise.py`, `tests/test_phase3_queue_worker_and_api.py`, `tests/test_phase5_part_b.py`
  - **Untracked files (including docs, setup guides, audits, and reports):**
    `.env.example`, `docs/DATABASE_SETUP.md`, `docs/DEVELOPMENT_WORKFLOW.md`, `docs/ENVIRONMENT_VARIABLES.md`, `docs/SCANNER_SETUP.md`, `docs/SETUP_GUIDE.md`, `phase5_phase6_final_read_only_audit.md`, `reports/final_github_publication_readiness_report.md`, `reports/git_checkpoint_execution_report.md`, `reports/github_repository_readiness_report.md`, `reports/part_b_acceptance_readiness.md`, `reports/part_b_backend_frontend_audit.md`, `reports/part_b_complete_implementation_and_correction_report.md`, `reports/part_b_complete_implementation_audit.md`, `reports/part_b_implementation_gap_register.md`, `reports/part_b_live_dashboard_testing_report.md`, `reports/part_b_scanner_execution_audit.md`, `reports/part_b_test_execution_report.md`, `reports/sanitized_publication_readiness_report.md`, and this handover (`GAMUT_ANTIGRAVITY_HANDOVER.md`).
- **Git Rules:** Never run `git add .`, `git add -A`, `git clean`, `git reset --hard`, or `git checkout --`. Never commit, push, or tag without explicit owner authorization.

---

## 6. WSL, Python, Node, PostgreSQL & Docker Environment Details

- **OS:** Windows 11 + WSL2 Ubuntu (`\\wsl$\Ubuntu\home\gjaya\gamut` / `/home/gjaya/gamut`)
- **Python:** `3.13.18` in `/home/gjaya/gamut/.venv` (`.venv/bin/python`, `.venv/bin/pytest`, `.venv/bin/uvicorn`, `.venv/bin/ruff`)
- **Node.js / npm:** `v22.22.1` / `npm 9.2.0` (frontend in `/home/gjaya/gamut/frontend`)
- **PostgreSQL 16 in Docker:** Container `gamut-postgres` running on **`127.0.0.1:5433`** (`5432` inside container). *(Do NOT touch Windows PostgreSQL on port `5432` or unrelated databases such as SkillSphere.)*
- **Main DB `gamut` Alembic Version:** `b2e4c19a7f01` (Phase 8 migrations are intentionally **not** applied to `gamut`).
- **Service URLs (when started):**
  - Backend FastAPI: `http://127.0.0.1:8000` (`.venv/bin/uvicorn gamut.api.app:create_app --factory --host 127.0.0.1 --port 8000`)
  - Frontend Vite: `http://127.0.0.1:5173` (`cd frontend && npm run dev -- --host 127.0.0.1 --port 5173`)

---

## 7. Database Safety Requirements

- **Role Separation:**
  - Runtime/API uses `gamut_app` (configured via `GAMUT_APP_PASSWORD` in `/home/gjaya/gamut/.env`) connected to `gamut`. `gamut_app` is a restricted role (e.g., cannot directly `UPDATE finding_label` or read `alembic_version`; R3 adjudication uses `SECURITY DEFINER` function `public.gamut_adjudicate_finding_label`).
  - Pytest (`tests/conftest.py`) uses `gamut_app_test` and `gamut` admin **strictly against `gamut_test`**, with fail-closed guards refusing `TRUNCATE` unless `current_database() == 'gamut_test'`.
- **Current `gamut` Row Counts (verified baseline):**
  - `workflow`: `138` (`part='A'`: `37`, `part='B'`: `81`)
  - `case`: `306`
  - `variant`: `1301`
  - `experiment`: `10` (Experiment `#3` = Part A benchmark; Experiment `#7` = Part B benchmark)
  - `execution`: `7926`
  - `finding`: `8789`
  - `match`: `9284`
  - `finding_sample_item`: `180`, `finding_label`: `0`
- **Live `gamut` Trigger State:** `_gamut_normalise_match_path` is `MISSING`, and `_gamut_finding_matches_case` / `trg_fn_match_validate_differential` have `norm=False, skipped=False` (DEF-01 trigger update is applied in `src/gamut/db/sql/triggers.sql` and verified in `gamut_test`, pending separate owner authorization for live `gamut`).

---

## 8. Part A Completion Status & Documented Limitations

- **Status:** **PART A IMPLEMENTATION: ACCEPTED WITH DOCUMENTED LIMITATIONS** (see `reports/part_a_final_acceptance_report.md`).
- **Baseline:** `part_a_v2` dataset (`57` base workflows, `300` accepted cases, `12` excluded cases, `1,200` variants, Experiment `#3` with `7,200` canonical executions).
- **Documented Limitations:**
  1. **Human-review deviation (`§6.10`, `§27.1`):** Single-author human examination + 60-case blinded AI advisory reviews (Antigravity + ChatGPT); no independent human Cohen's kappa.
  2. **Historical `DEF-05` matching sensitivity:** Fixed `_changed_line_span` in `src/gamut/mutate/engine.py` for future mutations, while `25/25` historical Experiment `#3` `T1` cases retain frozen inflated spans (in-memory simulation showed `105` mutant matches / `50` `overlap`, `30` `lines_2`, `25` `lines_5` outcomes affected; historical records preserved unchanged).
  3. **Live `gamut` triggers (`DEF-01`):** Updated in `triggers.sql` and verified on `gamut_test`; not yet deployed to live `gamut`.
  4. **Docker scanner tests:** Excluded (`tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`, `-k 'docker'`).

---

## 9. Part B Implementation Status & Documented Limitations

- **Status:** **COMPLETE WITH DOCUMENTED LIMITATIONS** (see `reports/part_b_complete_implementation_and_correction_report.md`).
- **Implemented & Remediated:**
  - Secret redaction before `finding` DB persistence (`src/gamut/scanners/normalise.py`).
  - Permissive SPDX licence gate (`ALLOWED_SPDX_LICENSES`), provenance details, and idempotent ingestion (`src/gamut/part_b/corpus.py`).
  - Repo-grouped batching, stable `manifest_hash` enqueue idempotency, and cross-experiment execution cache reuse copying `scanner_id`, `confidence`, and `:brh` (`src/gamut/part_b/batch.py`).
  - `corpus_overview` aggregate counts (`src/gamut/part_b/metrics.py`).
  - Duplicate label guard (`409`), `public.gamut_adjudicate_finding_label` R3 adjudication, two-reviewer Cohen's kappa, and `by_class` precision/Wilson CI (`src/gamut/part_b/sampling.py`).
  - `§23.2` API endpoints (`/api/v1/metrics/corpus/{coverage,agreement,runtime,reliability}`, `/api/v1/capability`, `/api/v1/corpus/workflows/{id}/findings`, paginated/reviewer-scoped `/api/v1/finding-labels/queue`, `/api/v1/finding-labels/adjudicate`) (`src/gamut/api/corpus.py`).
  - Full `CorpusPartBTab.tsx` UI + responsive `.card` / table overflow & alignment fixes (`frontend/src/styles.css`).
- **Documented Limitations:**
  1. `373/388` catalog repositories remain unverified without an authorized corpus re-fetch/re-scan.
  2. `0` genuine human finding labels exist in live `gamut` DB (`finding_label` count = `0`).
  3. Docker scanner tests excluded; `src/gamut/api/corpus.py` retains pre-existing Ruff ignores `B008` and `E501`.

---

## 10. Part B Live Dashboard Testing — Formally ACCEPTED

- **Report:** `reports/part_b_live_dashboard_testing_report.md`
- **Status:** **FORMALLY ACCEPTED** (verified via live FastAPI + React/Vite + `gamut` DB read-only audit + Playwright/browser inspection + post-fix re-verification).
- **Verified Checks:**
  - Mandatory disclaimer `"Native scanner findings. No ground truth. Not a measure of accuracy."` visible across Part B views.
  - Zero findings (`gitleaks`, `octoscan`: `78` completed, `0` failed, `0` findings) never conflated with failed executions.
  - Part A (`Experiment ID: 3`) and Part B (`Experiment ID: 7`) metrics remain strictly separated.
  - No fabricated human labels or precision estimates (`"Precision estimates are withheld until genuine human finding labels are submitted."`).
  - 3 UI defects found and fixed (table horizontal overflow via `.card { overflow-x: auto }`, `th, td { vertical-align: top }` + message `minWidth`/`maxWidth`/`maxHeight`, and `, ` delimiter for unresolved local references).
  - Post-final-edit checks passed: `tsc --noEmit && vite build` (`40 modules`, `608ms`), `pytest tests/test_phase5_part_b.py -v` (`10 passed` on `gamut_test`), `0` console errors, `0` HTTP `>= 400` responses across `1440x900`, `768x900`, and `390x844`.

---

## 11. Final Experiment #7 Canonical Execution Reconciliation

Verified directly via read-only SQL queries against `gamut` (`experiment_id = 7`):

- **Workflows:** `81` Part B imported (`78` `valid = True`, `3` `valid = False`).
- **Canonical Executions (`is_canonical = true`):** **`624`** (`78` eligible workflows × `8` scanners):
  - `completed_with_findings`: **`253`** (`actionlint` 20, `poutine` 23, `scharf` 35, `scorecard` 56, `semgrep` 45, `zizmor` 74)
  - `completed_zero_findings`: **`371`** (`actionlint` 58, `gitleaks` 78, `octoscan` 78 [`attempt_number = 2`], `poutine` 55, `scharf` 43, `scorecard` 22, `semgrep` 33, `zizmor` 4)
  - `failed`: **`0`**
  - `timed_out`: **`0`**
  - `unsupported`: **`0`**
- **Noncanonical Attempts (`is_canonical = false`):** **`78`** rows — **all 78** are `octoscan` `attempt_number = 1` CLI usage failures (`"Usage:\n\toctoscan scan [options] --list-rules..."`), and **all 78/78** were superseded on `(experiment_id, variant_id, scanner_id)` by canonical `octoscan` `attempt_number = 2` completions (`completed_zero_findings`).

---

## 12. Dashboard & API Verification Results

- Backend (`metrics.py:88` and `corpus.py:166, 229, 249`) filters strictly on `Execution.is_canonical.is_(True)`.
- Live `GET /api/v1/corpus/overview` confirms `octoscan` reports `attempted: 78`, `completed: 78`, `success_rate: 1.0`, `status_counts.failed: 0`, `finding_count: 0`.
- All tested Part B API endpoints (`/api/v1/corpus/overview`, `/capabilities`, `/workflows`, `/workflows/{id}`, `/metrics/corpus/{coverage,agreement,runtime,reliability}`, `/api/v1/capability`, `/api/v1/finding-labels/queue`, `/summary`, `/exports/json`, `/csv`) returned `200 OK`.

---

## 13. Remaining Documentation Correction in `part_b_live_dashboard_testing_report.md`

- In `reports/part_b_live_dashboard_testing_report.md` Section 2, the raw `exec_B` summary line (`completed_with_findings=253, completed_zero_findings=371, failed=78`) came from an unfiltered `execution` query (without `WHERE is_canonical = true`) and did not explicitly annotate that the `78` `failed` rows are noncanonical `octoscan` attempt-1 rows superseded by attempt-2 retries.
- **Pending minor doc edit (when authorized):** Add a one-line clarification in `reports/part_b_live_dashboard_testing_report.md` Section 2 noting `is_canonical = true` (`624` canonical, `0` failed) vs `is_canonical = false` (`78` superseded `octoscan` attempt-1 failures).

---

## 14. Pending Work & Next Authorized Activities

Pending owner decision/authorization:
1. Optional minor clarification in `reports/part_b_live_dashboard_testing_report.md` (Section 13 above).
2. Optional Git checkpoint/commit of the approved working-tree changes in `/home/gjaya/gamut` (and selective sync to `/home/gjaya/gamut_github_publication` if desired).
3. Optional owner authorization for live `gamut` `DEF-01` trigger deployment or genuine human finding-label review on the 180-item Part B sample.
4. Any future scope (including the 2,000+ workflow corpus integration) **only after explicit owner approval**.

---

## 15. The 2,000+ Workflow Integration: NOT YET AUTHORIZED

- The 2,000+ workflow corpus fetch/import/scan (from the 2,722-entry reference catalog) is **NOT YET AUTHORIZED**.
- Do **not** fetch upstream repositories, import workflows into `gamut`, enqueue corpus jobs, or start scanner executions for the 2,000+ corpus.

---

## 16. Mandatory Approval Checkpoint Before Beginning 2,000+ Workflow Implementation

Before starting any 2,000+ workflow corpus work, the agent **must** stop and obtain explicit owner approval covering:
1. Scope (exact catalog slice, licence verification rules, pinned commit fetching, and storage/runtime budget).
2. Confirmation of whether a new Part B experiment ID (`> 7`) will be created while preserving Experiment `#7` (`624` canonical executions) untouched.
3. Confirmation of whether Docker scanner execution and `gamut` DB writes are authorized.

---

## 17. Instructions for the New Antigravity Account to Resume Safely

1. **Read First:**
   - `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
   - `/home/gjaya/gamut/GAMUT_ANTIGRAVITY_HANDOVER.md` (this file)
   - `reports/part_a_final_acceptance_report.md`, `reports/part_b_complete_implementation_and_correction_report.md`, and `reports/part_b_live_dashboard_testing_report.md`.
2. **Verify Baseline Read-Only Before Any Edit:**
   - `cd /home/gjaya/gamut && git status --short` (confirm working tree matches Section 5).
   - Verify `gamut-postgres` on `127.0.0.1:5433` is healthy and protected SHA-256 hashes (`scanners.lock`, `truth/capability.yaml`, `part_a_manifest.json`, `part_a_v2_manifest.json`, `part_a_v2_metrics_e2.json`) match Section 3.
3. **Run Tests Safely (Isolated to `gamut_test`):**
   - Part B: `.venv/bin/pytest tests/test_phase5_part_b.py -v`
   - Non-Docker suite: `.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k 'not docker' -q`
   - Frontend build: `cd frontend && npx tsc --noEmit && npm run build`
4. **Never** touch `/home/gjaya/gamut_github_publication`, **never** write to `gamut` without explicit authorization, and **wait for explicit owner authorization** before committing or starting the 2,000+ workflow integration.

---

## 18. Verified Updates (2026-12-15: Worker Fix, Steps 1–5, GAP-02/03 & Gemini Provider)

- **Automatic Lab Worker:** `WorkerManager` (`src/gamut/worker/manager.py`) integrated into FastAPI `lifespan` (`src/gamut/api/app.py`) with adaptive polling in `LabTab.tsx`.
- **GAP-03 (`@playwright/test` CLI):** **CLOSED** (`npm run test:e2e` passes in `frontend/`).
- **GAP-02 (388-Repo Licence Catalogue):** **PARTIALLY CLOSED** (`49` eligible with pinned `commit_sha` + `evidence_sha256`, `12` rejected, `7` retrieval failures, `320` unverified without `GITHUB_TOKEN` in `data/corpus/manifests/part_b_gap02_licence_evidence_register.json`).
- **Part B Corpus Expansion & 8-Scanner Execution (Steps 2–4):** `650` eligible Part B workflows (`653` total Part B rows including `3` invalid; `850` short of ~`1,500`), scanned in `Experiment #21` (`5,200` canonical executions, `10,158` findings, `0` failed, `0` duplicates).
- **Native Gemini Provider & Step 5 AI Advisory Review:** Added `GeminiProvider` (`src/gamut/ai/service.py`), `AiAdvisoryAssessment` (`ai_advisory_assessment` via `e5f6a7b8c9d0` branched off `b2e4c19a7f01` on live `gamut`, merged with Phase 8 at `f1a2b3c4d5e6` on `gamut_test`), and executed `180`-finding stratified review (`seed=42`, `Experiments #7, #15, #16`, `gemini-3.5-flash-lite`): `99` completed (`72` `true_positive`, `26` `false_alarm`, `1` `unclear`) and `81` failed (`HTTP 429`/`503`). See `reports/part_b_step5_ai_advisory_review_report.md`.
- **Step 6 & Step 7 Final Part B Verification & Documentation:** Verified and consolidated in `reports/step6_final_part_b_verification_report.md`, `reports/part_b_final_report.md`, `docs/part_b_methodology.md`, and `docs/part_b_results_and_limitations.md` (**ACCEPTED WITH DOCUMENTED LIMITATIONS**).
