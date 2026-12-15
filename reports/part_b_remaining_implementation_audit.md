# GAMuT Part B — Remaining Implementation Audit (Checkpoint 0)

**Repository:** `/home/gjaya/gamut` (branch `master` @ `97b8857`)
**Publication Repo (Untouched):** `/home/gjaya/gamut_github_publication` (`master` @ `53ecafa`)
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md` (SHA-256 `67933AA8F828318A718F67E1C2E9EAF14FF94EA4A54A7FAB3A2680BAF7007590`)
**Handover:** `GAMUT_ANTIGRAVITY_HANDOVER.md`
**Environment:** WSL2 Ubuntu, Python `3.13.18` (`.venv`), Node `v22.22.1`, npm `9.2.0`, PostgreSQL 16 (`gamut-postgres` on `127.0.0.1:5433`), Alembic `b2e4c19a7f01`

---

## 1. Verified Preservation Baseline (Pre-Checkpoint 1)

- **Protected SHA-256 Hashes (`audit_preservation.py`):**
  - `scanners.lock`: `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81` (**MATCH**)
  - `truth/capability.yaml`: `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d` (**MATCH**)
  - `data/bases/part_a_manifest.json`: `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926` (**MATCH**)
  - `data/bases/part_a_v2_manifest.json`: `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b` (**MATCH**)
  - `results/part_a_v2_metrics_e2.json`: `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c` (**MATCH**)
- **Main `gamut` DB Counts & Triggers:**
  - `workflow=138` (`part='A'`: `37`, `part='B'`: `81`), `case=306`, `variant=1301`, `experiment=10`, `execution=7926`, `finding=8789`, `match=9284`, `finding_sample_item=180`, `finding_label=0`.
  - Experiment `#7` canonical executions: `624` (`253` `completed_with_findings`, `371` `completed_zero_findings`, `0` `failed`, `0` `timed_out`, `0` `unsupported`) + `78` noncanonical `octoscan` attempt-1 failures superseded by attempt-2 retries.
  - `gamut` triggers: `_gamut_normalise_match_path` `MISSING`, `_gamut_finding_matches_case` & `trg_fn_match_validate_differential` (`norm=False, skipped=False`).

---

## 2. Requirement-by-Requirement Audit Matrix

| Plan requirement | Existing implementation | Evidence | Status | Required action |
|---|---|---|---|---|
| **§8.1, §9 Corpus ingestion & provenance** (source repo, owner/name, path, commit SHA, file hash, normalised hash, SPDX licence gate, dataset id, import method, collection date, YAML validity, categories, unsupported constructs, unresolved local refs) | `src/gamut/part_b/corpus.py` (`320` lines), `src/gamut/part_b/fetch.py` (`325` lines) | `test_part_b_ingestion_enforces_licence_and_is_idempotent`, `test_part_b_licence_verification_and_pinned_fetch` PASSED; `81` workflows imported in `gamut` | **COMPLETE AND VERIFIED** | Preserve; apply same gate for Checkpoint 4 candidate batch preview. |
| **§8.1, §5.2 Duplicate prevention** (exact file hash, normalised YAML hash, same-source idempotency, cross-repo duplicate provenance preservation, execution cache reuse, concurrent ingestion safety, finding dedup) | `ingest_corpus_directory` checks `(part='B', source_repo, path, file_hash)` and `normalised_hash`; `batch.py` caches `(input_hash, image_digest, config_hash)` | `test_part_b_ingestion_enforces_licence_and_is_idempotent` & `test_part_b_repo_grouped_batching_idempotent_enqueue_and_hash_cache` PASSED | **PARTIALLY IMPLEMENTED** | **Checkpoint 3:** Verify/add DB/advisory-lock concurrency guard for simultaneous ingestion + explicit tests for concurrent ingestion, cross-repo normalised duplicates preserving provenance, and finding dedup. |
| **§8.1, §9 Incremental corpus expansion** (`~2,722` catalog workflows; pinned commit & licence verification before import) | `data/corpus/manifests/` has `sparkrew_workflow_diversity_features.csv` (`757 KB`), `part_b_licence_decisions.json`, `part_b_selected_subset.csv`; `81` imported (`9` repos, `5` orgs) | `373/388` catalog repos unverified/unimported | **PARTIALLY IMPLEMENTED** | **Checkpoint 4:** Build dry-run candidate batch preview (licences, duplicates, invalid, unresolved refs) and batch-size recommendation; **WAIT for owner approval** before Checkpoint 5 import. |
| **§5, §8.2, §24 Scanner execution & reliability** (8 pinned scanners, `scharf` fallback documented, directory batching, repo-grouping, bounded pool, timeouts, infra-only retries, distinct 7 statuses, raw SHA-256 outputs, secret redaction) | `src/gamut/part_b/batch.py` (`670` lines), `src/gamut/scanners/normalise.py`; Exp #7 (`624` canonical executions, `0` canonical failures) | `test_part_b_real_zizmor_probe_batch`, `test_part_b_normalise_redacts_secrets_before_db_persistence`, `test_part_b_scoped_queue_isolation` PASSED | **PARTIALLY IMPLEMENTED** | **Checkpoint 1 / 3:** Add reliability tests for worker crash/interruption resumption on `part_b_scan`, malformed scanner output, timeout handling, and missing raw evidence; modularize `batch.py` if helpful without breaking existing imports. |
| **§8.3, §7 Part B metrics & reporting** (coverage by class, finding counts/density, workflow & class Jaccard, runtime distribution, reliability, per-workflow findings, per-scanner results, mandatory caption, Part A separation, zero-finding != failure) | `src/gamut/part_b/metrics.py` (`239` lines), `src/gamut/api/corpus.py` (`763` lines) | `test_part_b_end_to_end_corpus_metrics_sampling_and_api` PASSED; live `/api/v1/corpus/*` & `/api/v1/metrics/corpus/*` reconciled with `gamut` | **COMPLETE AND VERIFIED** | Preserve; ensure all new UI/API additions maintain strict Part A/B separation and mandatory caption. |
| **§27.2 Human finding-label review** (stratified ~30/scanner, fixed seed, duplicate collapse, blinded queue, R1/R2 labels, R3 adjudication via `gamut_adjudicate_finding_label`, Cohen's kappa, Wilson 95% CI, unclear bounds, no fabricated labels) | `src/gamut/part_b/sampling.py` (`369` lines), `src/gamut/api/corpus.py`, `CorpusPartBTab.tsx` (R1/R2 submission & summary); `finding_sample_item=180`, `finding_label=0` in `gamut` | `test_part_b_section23_endpoints_two_reviewer_kappa_and_queue_pagination` PASSED on `gamut_test`; live UI shows withheld precision | **PARTIALLY IMPLEMENTED** | **Checkpoint 2:** Add R3 adjudication controls (`POST /api/v1/finding-labels/adjudicate`) and clear `§27.2` lock explanation in `CorpusPartBTab.tsx`. |
| **§8.4, §8.5 Interactive Lab & User Uploads** (workflow selection/filters, operator & targets, pure preview, validation, scanner execution, progress/results, AI analysis, save/export, safe YAML upload with size/alias limits & TTL) | `src/gamut/api/lab.py`, `uploads.py`, `experiments.py`, `frontend/src/components/LabTab.tsx`, `tests/test_phase8_lab_and_uploads.py` | Phase 8 accepted with documented limitations; `tests/test_phase8_lab_and_uploads.py` part of `151 passed` non-Docker suite | **IMPLEMENTED BUT NOT VERIFIED** (in current Part B cycle) | **Checkpoint 1 / 2:** Verify §23.2 Lab/Upload contracts (`GET /experiments/{id}/events` SSE, `GET /workflows/{id}/content`, upload safety, Lab caption) and include Lab/Upload in Playwright E2E tests. |
| **§23 API specification** (Pydantic models, status codes, standard error format, pagination `{items, total, limit, offset}`, idempotent `POST`, no unbounded lists, canonical aggregation, JSON/CSV exports) | `src/gamut/api/corpus.py` (`763` lines) + `part_a.py`, `evaluation.py`, `lab.py`, `uploads.py` | `corpus.py` routes tested on `gamut_test` and live `gamut` (`200 OK`) | **PARTIALLY IMPLEMENTED** | **Checkpoint 1:** Audit `api/corpus.py` for standard error envelope consistency (`{"error": {"code", "message", "details"}}`), `limit`/`offset` consistency across `/corpus/workflows`, and `GET /experiments/{id}/events` / `GET /workflows/{id}/content` parity. |
| **§15, §11 Frontend & Playwright E2E** (Guide, Part A, Corpus Part B, Lab, Scanners, AI Insights; ECharts/charts; no overflow; responsive; real Playwright test suite) | `frontend/src/components/CorpusPartBTab.tsx` (`636` lines), `frontend/src/styles.css`, `frontend/package.json` (`react`, `vite`, `typescript`; no `@playwright/test` or ECharts yet) | Live browser audit PASSED (`0` console errors, `0` HTTP >= 400 across `1440px`/`768px`/`390px`), **but zero repeatable Playwright test files exist** | **PARTIALLY IMPLEMENTED** | **Checkpoint 2:** Add R3 adjudication UI & visual Part B charts (coverage/agreement/runtime/reliability) if appropriate without redesign; add repeatable Playwright E2E test suite covering Part B, Lab, Upload, exports, and error/empty states. |
| **§0.4 File modularity (~200 lines/file target)** | `batch.py` (`670`), `api/corpus.py` (`763`), `CorpusPartBTab.tsx` (`636`), `sampling.py` (`369`), `fetch.py` (`325`), `corpus.py` (`320`) | `wc -l` | **PARTIALLY IMPLEMENTED** | Keep new/refactored code modular without breaking existing imports or historical tests. |
| **Report accuracy (`part_b_live_dashboard_testing_report.md`)** | Section 2 prints raw `exec_B` (`failed=78`) without noting `is_canonical=false` supersession | Reconciled in Final Part B Execution Count Reconciliation (`PASS`) | **PARTIALLY IMPLEMENTED** | **Checkpoint 1:** Add one-line clarification in `reports/part_b_live_dashboard_testing_report.md` Section 2. |

---

## 3. Remaining Implementation Plan (Checkpoints 1–7)

1. **Checkpoint 1 — Correctness & Architecture (Next):**
   - Clarify `exec_B` canonical vs. superseded `octoscan` count in `reports/part_b_live_dashboard_testing_report.md`.
   - Audit and fix any remaining `§23` API gaps (e.g., `/corpus/workflows` `limit`/`offset` vs `page`/`page_size` compatibility, standard error structure, Lab/Workflow content/SSE parity if missing).
   - Run backend pytest suite on `gamut_test` + Ruff.
2. **Checkpoint 2 — Frontend Completeness & Repeatable Playwright Suite:**
   - Add R3 adjudication controls and `§27.2` lock explanation in `CorpusPartBTab.tsx`.
   - Add lightweight visual charts for Part B coverage/reliability/runtime/agreement (preserving clean UI and no redesign).
   - Install/configure repeatable Playwright E2E tests covering Part B browsing, filtering, pagination, workflow detail, findings, evidence, finding-label queue, Lab, upload, exports, and responsive viewports.
3. **Checkpoint 3 — Data Integrity & Reliability:**
   - Add concurrency-safe ingestion locking/constraints and explicit tests for: concurrent ingestion, cross-repo normalised duplicates preserving provenance, finding dedup, worker interruption/resumption on `part_b_scan`, malformed scanner output, timeout, and missing raw evidence.
4. **Checkpoint 4 — Corpus Expansion Preparation (APPROVAL GATE):**
   - Inspect `data/corpus/manifests/sparkrew_workflow_diversity_features.csv` and `part_b_licence_decisions.json`, verify candidate licences, pin commits, validate YAML & normalised hashes, produce deduplicated preview + batch-size recommendation, and **STOP for owner approval**.
5. **Checkpoint 5 & 6 — Approved Incremental Batches:**
   - Execute only owner-approved batches, verify hashes/executions/metrics/UI, produce per-batch reports.
6. **Checkpoint 7 — Final Part B Verification & Acceptance Report.**
