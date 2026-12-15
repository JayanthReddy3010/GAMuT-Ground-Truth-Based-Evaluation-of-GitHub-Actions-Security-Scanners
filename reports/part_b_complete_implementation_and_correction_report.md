# GAMuT Part B — Complete Implementation, Defect Correction & Verification Report

**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (§§3, 8, 9, 13, 15, 16, 20–27)
**Final Verdict:** **COMPLETE WITH DOCUMENTED LIMITATIONS**

---

## 1. Executive Summary

Part B (Real-World Corpus Scan, Comparison & Interactive Section) has been audited, remediated, and verified against `GAMuT_Final_Implementation_Plan_improved.md` within the authorized repository (`/home/gjaya/gamut`) and test database (`gamut_test`), without modifying the live `gamut` database, protected Part A artifacts, `scanners.lock`, `truth/`, or `/home/gjaya/gamut_github_publication`.

All non-Docker automated tests (`151 passed, 2 deselected`), all Part B unit/integration/API tests (`10 passed`), Ruff lint checks on all modified Part B modules, and the TypeScript/Vite frontend production build (`tsc --noEmit && vite build`) pass after the final edit.

---

## 2. Scope & Strict Preservation Boundaries

- **Authorized repository:** `/home/gjaya/gamut` only (`/home/gjaya/gamut_github_publication` untouched).
- **No Git mutations:** No commits, pushes, tags, or remote changes performed.
- **No live `gamut` DB writes:** All DB-writing tests ran strictly against `gamut_test` (`gamut_app_test` isolated).
- **No Docker scanner tests or full corpus scans:** Avoided re-running Docker scanner probes or scanning the 2,722-entry reference catalog.

---

## 3. Baseline & Protected Artifact Verification

Verified via `audit_preservation.py` against the frozen SHA-256 hashes and live `gamut` database state:

| Artifact / Check | Expected / Baseline | Status |
|---|---|---|
| `scanners.lock` | `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81` | **MATCH** |
| `truth/capability.yaml` | `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d` | **MATCH** |
| `data/bases/part_a_manifest.json` | `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926` | **MATCH** |
| `data/bases/part_a_v2_manifest.json` | `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b` | **MATCH** |
| `results/part_a_v2_metrics_e2.json` | `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c` | **MATCH** |
| `gamut` DB triggers & functions | `_gamut_finding_matches_case`, `trg_fn_match_validate_differential` (`norm=False, skipped=False`) | **UNCHANGED** |
| `gamut` DB row counts | `workflow=138, case=306, variant=1301, experiment=10, execution=7926, finding=8789, match=9284` | **UNCHANGED** |

---

## 4. Defect Audit & Remediation Summary

### 4.1 Secret Redaction Before Finding Persistence (`src/gamut/scanners/normalise.py`)
- **Defect:** `normalise_scanner_output` returned `NormalisedFinding` with unredacted `message` and `raw_json` payloads, risking secret leakage into PostgreSQL `finding` rows.
- **Fix:** Imported `redact_secrets` from `gamut.runs.evidence`, added `_redact_obj`, and redacted both `message` and `raw_json` inside `normalise_scanner_output` before constructing `NormalisedFinding`.
- **Verification:** `test_part_b_normalise_redacts_secrets_before_db_persistence` PASSED.

### 4.2 Permissive SPDX Licence Gate & Idempotent Ingestion (`src/gamut/part_b/corpus.py`)
- **Defect:** `ingest_corpus_directory` did not enforce `ALLOWED_SPDX_LICENSES`, omitted provenance details (`license_file_ref`, `licence_verified_at`, `evidence_url`, `source_url`), and was not idempotent on re-ingestion.
- **Fix:** Enforced `ALLOWED_SPDX_LICENSES` check (non-permissive/unknown licences flagged `valid=False`, `dedup_status="ineligible_license"`), persisted `provenance_details`, and made ingestion idempotent on `(part='B', source_repo, path, file_hash)`.
- **Verification:** `test_part_b_ingestion_enforces_licence_and_is_idempotent` PASSED.

### 4.3 Repo-Grouped Batching, Idempotent Enqueue & Execution Cache Reuse (`src/gamut/part_b/batch.py`)
- **Defect:**
  1. Dead `elif spec.name == "scharf"` branch remained in `batch.py`.
  2. `manifest_hash` included volatile `created_at`, preventing idempotent enqueue.
  3. `input_shape == "repo"` batches were not grouped by `source_repo`.
  4. Cross-experiment execution cache reuse (`(input_hash, image_digest, config_hash)`) was missing `scanner_id` and `confidence` when copying `Finding` rows and needed `:brh` (`batch_raw_output_hash`) passed to `public.gamut_complete_execution`.
- **Fix:** Removed dead `scharf` branch; stabilized `manifest_hash` and checked `existing_jobs` in `enqueue_part_b_scan`; grouped `input_shape == "repo"` items by `source_repo`; implemented cache reuse in `process_part_b_job` passing `:brh` and copying `scanner_id` and `confidence` onto cached `Finding` rows.
- **Verification:** `test_part_b_repo_grouped_batching_idempotent_enqueue_and_hash_cache` PASSED.

### 4.4 Corpus Overview & Finding-Label Sampling / Adjudication (`src/gamut/part_b/metrics.py`, `src/gamut/part_b/sampling.py`)
- **Defect:**
  1. `corpus_overview` lacked `eligible_workflows`, `excluded_workflows`, `repository_count`, and `organisation_count`.
  2. `sampling.py` lacked duplicate identical submission rejection, R3 adjudication, two-reviewer completion tracking, Cohen's kappa (`agreement_kappa_all`, `agreement_kappa_excluding_unclear`), and `by_class` precision/Wilson CI breakdown.
  3. Direct ORM `UPDATE` on `finding_label` fails under `gamut_app` / `gamut_app_test` due to `trg_fn_finding_label_immutability` and table permissions (`Direct finding_label UPDATE is prohibited; use gamut_adjudicate_finding_label`).
- **Fix:**
  - Added the four aggregate fields to `corpus_overview` in `metrics.py`.
  - Added `duplicate_reviewer_submission` guard in `submit_finding_label`, `adjudicate_finding_label` delegating to `SELECT public.gamut_adjudicate_finding_label(:fid, :adj, :lbl)` (with `adjudicated_by == "R3"` enforcement and `session.refresh(row)`), `r1_completed`/`r2_completed`/`two_reviewer_complete`, `by_class` precision/Wilson CI breakdown, and `compute_cohens_kappa(question="finding_label", ...)` mapping `"unclear"` to `"unsure"` for both `agreement_kappa_all` and `agreement_kappa_excluding_unclear`.
- **Verification:** `test_part_b_section23_endpoints_two_reviewer_kappa_and_queue_pagination` PASSED.

### 4.5 §23.2 API Routes & Pagination (`src/gamut/api/corpus.py`)
- **Fix:** Added `§23.2` endpoints:
  - `GET /api/v1/metrics/corpus/coverage`
  - `GET /api/v1/metrics/corpus/agreement`
  - `GET /api/v1/metrics/corpus/runtime`
  - `GET /api/v1/metrics/corpus/reliability`
  - `GET /api/v1/capability`
  - `GET /api/v1/corpus/workflows/{workflow_id}/findings` (including `raw_output_hash`)
  - Paginated and reviewer-scoped `GET /api/v1/finding-labels/queue` (`limit`, `offset`, `reviewer`)
  - `409 Conflict` on duplicate identical label submission
  - `POST /api/v1/finding-labels/adjudicate`
- **Verification:** `test_part_b_section23_endpoints_two_reviewer_kappa_and_queue_pagination` PASSED.

### 4.6 Frontend Corpus Dashboard (`frontend/src/components/CorpusPartBTab.tsx`)
- **Fix:**
  - Added `Eligible`, `Excluded`, `Repositories`, `Organisations` KPIs and `Failed`, `Timed Out`, `Unsupported`, `Skipped`, `p95 (ms)` columns in Overview.
  - Added `Normalised SHA-256`, `Scanner Executions & Raw Evidence References` table, and `Evidence Ref` column in Workflow Detail.
  - Added `Runtime Distribution (ms)` and `Human-Labelled Finding Precision Estimates` tables in Scanner Comparison.
  - Added `R1`/`R2` reviewer selector, false-alarm reason selector, `TP`/`FA`/`Unclear` submission buttons, `Cohen's Kappa` and `R1`/`R2` completion stats, and pagination (`limit=20`, `Previous`/`Next`) in Finding-Label Sample.
- **Verification:** `cd frontend && npx tsc --noEmit && npm run build` PASSED (`40 modules transformed`, built in `798ms`).

---

## 5. Verification & Test Results (Post-Final-Edit)

| Check | Command | Result |
|---|---|---|
| Part B test suite (`gamut_test`) | `.venv/bin/pytest tests/test_phase5_part_b.py -v` | **10 passed, 2 warnings in 3.95s** |
| Full non-Docker suite (`gamut_test`) | `.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k 'not docker' -q` | **151 passed, 2 deselected, 2 warnings in 49.33s** |
| Ruff lint on modified modules | `.venv/bin/ruff check --ignore B008,E501 src/gamut/part_b/ src/gamut/api/corpus.py src/gamut/scanners/normalise.py tests/test_phase5_part_b.py` | **All checks passed!** |
| Frontend typecheck & production build | `cd frontend && npx tsc --noEmit && npm run build` | **0 errors, 40 modules, built in 798ms** |
| Preservation & DB integrity check | `.venv/bin/python .../audit_preservation.py` | **5/5 SHA-256 MATCH; `gamut` DB unchanged** |

---

## 6. Documented Limitations

1. **Unverified upstream catalog entries:** `373/388` catalog repositories remain unverified in the absence of an authorized full corpus re-fetch/re-scan.
2. **No genuine human finding labels in live `gamut` DB:** `0` genuine human finding-label submissions exist in the live `gamut` database; two-reviewer Cohen's kappa and precision bounds are verified in `gamut_test` and ready for human labelling.
3. **Docker scanner tests excluded:** `tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`, and `-k 'docker'` tests were excluded per scope constraints.
4. **Pre-existing Ruff ignores (`B008`, `E501`):** `src/gamut/api/corpus.py` retains pre-existing FastAPI `Depends(get_db)` (`B008`) and long lines (`E501`) outside this remediation.
