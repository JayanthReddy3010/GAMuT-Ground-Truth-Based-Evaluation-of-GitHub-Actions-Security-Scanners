# GAMuT — Part B Step 3: Controlled Corpus Expansion Implementation & Verification Report

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Verdict:** **ACCEPTED WITH DOCUMENTED LIMITATIONS**

---

## 1. Objective

Execute Step 3 of the GAMuT Part B completion sequence: perform controlled, idempotent, resumable batch imports of the verified, provenance-complete, duplicate-free Step 2 candidates into the `gamut` PostgreSQL database toward the ~`1,500` eligible workflow target, without altering Part A, historical Part B experiments/findings, scanner configurations, or `/home/gjaya/gamut_github_publication`.

---

## 2. Documents and Code Inspected

- `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
- `/home/gjaya/gamut/GAMUT_ANTIGRAVITY_HANDOVER.md`
- `docs/part_b_ai_assisted_finding_review_methodology_amendment.md`
- `docs/part_b_ai_review_owner_decisions.md`
- `reports/part_b_step2_corpus_expansion_preparation_report.md`
- `reports/part_b_step2_duplicate_and_validation_report.md`
- `reports/part_b_batch3_independent_audit_and_gap_closure_report.md`
- `data/corpus/manifests/part_b_step2_candidate_manifest.json`
- `data/corpus/manifests/part_b_step2_licence_evidence_register.json`
- `src/gamut/db/models/workflow.py` & `src/gamut/part_b/corpus.py`

---

## 3. Starting Baseline (Pre-Import Snapshot)

Verified directly against `gamut` (`SELECT current_database() == 'gamut'`) and `audit_preservation.py`:
- **Git State:** branch `master`, HEAD `97b8857`, remotes: none; `/home/gjaya/gamut_github_publication` clean.
- **Part B Workflows (`workflow WHERE part = 'B'`):** `411` total (`408` valid/eligible, `3` invalid, `133` `has_unresolved_local_refs`).
- **Overall `gamut` Row Counts:** `workflow=468`, `case=312`, `variant=1649`, `experiment=18`, `execution=10568`, `finding=14962`, `match=9284`.
- **Protected SHA-256 Hashes:** `5/5` `MATCH`.

---

## 4. Candidate Manifest Reconciliation

- Reconciled `data/corpus/manifests/part_b_step2_candidate_manifest.json`: `243` `import_ready` candidates (`140` `Apache-2.0`, `103` `MIT`, `26` `unresolved_local_refs`, `217` `self_contained`, `0` duplicates).
- During Step 3 batch integrity verification, `242/243` passed re-hash and schema re-verification; `1` candidate (`cand-0065`, `Azure/azure-cli`, `.github/workflows/TriggerReferenceDocsCI.yml`) failed hash verification (`original_yaml_hash_mismatch`) and was safely quarantined without corrupting Batch 1.

---

## 5. Additional Repository Discovery

- Checked environment for `GITHUB_TOKEN` / `GH_TOKEN`: **not configured**; `https://api.github.com/rate_limit` showed unauthenticated `limit: 60, remaining: 17` (`used: 43` from Step 2).
- Per Section 5 instructions (do not fabricate licence evidence, do not import unverified candidates, do not repeatedly retry rate-limited unauthenticated endpoints), Step 3 proceeded with the `243` already-verified Step 2 candidates and reports the remaining shortfall transparently.

---

## 6. Licence Verification Methodology

- Every imported workflow was re-checked at import time against `ALLOWED_SPDX_LICENSES` (`{"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause"}`) and `licence_verification_status == "verified"`, referencing `data/corpus/manifests/part_b_step2_licence_evidence_register.json`.
- Zero `NOASSERTION`, rejected, or unverified candidates were imported.

---

## 7. Pinned Commit Verification

- Every imported workflow has a verified `40`-character `commit_sha` persisted in `workflow.commit_sha`, plus `licence_evidence_ref`, `source_url`, `retrieval_timestamp`, `candidate_id`, `batch_id`, and `source_manifest` in `workflow.categories["provenance_details"]`.

---

## 8. Duplicate Prevention Implementation

Implemented in `src/gamut/part_b/step3_import.py` (`import_step3_batch`):
- Acquires `pg_advisory_xact_lock(hashtext('gamut_part_b_ingest'))` per batch.
- Uses per-candidate `SAVEPOINT` (`session.begin_nested()`).
- Checks `(part='B', lower(source_repo), path)` and `normalised_hash` (`part='B' AND valid IS TRUE AND duplicate_of_workflow_id IS NULL`) before inserting `Workflow` + `Variant(kind='original')`.
- **Database Schema Note:** `workflow` does not yet have a DB-level `UNIQUE` index on `(part, source_repo, path)` or `(part, normalised_hash)`; no schema migration was performed in Step 3 (proposable as a separate future migration if desired).

---

## 9. Import Architecture

- `src/gamut/part_b/step3_import.py`: `DEFAULT_BATCH_SIZE = 25`, `10` sequential committed batches (`step3_batch_01`..`step3_batch_10`), writing per-batch JSON logs under `data/corpus/manifests/step3_batches/` and overall manifest `data/corpus/manifests/part_b_step3_ingest_manifest.json`.
- Creates **only** `Workflow(part='B')` and `Variant(kind='original')` rows — never `Experiment`, `Execution`, `Finding`, or `Job` rows.

---

## 10. Batch-by-Batch Results

| Batch ID | Candidates | Imported | Skipped (Already) | Skipped (Dup) | Rejected | Failed | Status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `step3_batch_01` | 25 | 24 | 0 | 0 | 0 | 1 | `partial_with_failures` (`cand-0065` `original_yaml_hash_mismatch`) |
| `step3_batch_02` | 25 | 25 | 0 | 0 | 0 | 0 | `complete` |
| `step3_batch_03` | 25 | 25 | 0 | 0 | 0 | 0 | `complete` |
| `step3_batch_04` | 25 | 25 | 0 | 0 | 0 | 0 | `complete` |
| `step3_batch_05` | 25 | 25 | 0 | 0 | 0 | 0 | `complete` |
| `step3_batch_06` | 25 | 25 | 0 | 0 | 0 | 0 | `complete` |
| `step3_batch_07` | 25 | 25 | 0 | 0 | 0 | 0 | `complete` |
| `step3_batch_08` | 25 | 25 | 0 | 0 | 0 | 0 | `complete` |
| `step3_batch_09` | 25 | 25 | 0 | 0 | 0 | 0 | `complete` |
| `step3_batch_10` | 18 | 18 | 0 | 0 | 0 | 0 | `complete` |
| **Total** | **243** | **242** | **0** | **0** | **0** | **1** | **9 complete, 1 partial (quarantined)** |

---

## 11. Per-Candidate Outcome Reconciliation

- Full per-candidate outcomes (`candidate_id`, `repo`, `workflow_path`, `status`, `reason`, `workflow_id`, `variant_id`) are recorded in `data/corpus/manifests/part_b_step3_ingest_manifest.json` and `data/corpus/manifests/step3_batches/step3_batch_01.json`..`10.json`.
- `242` `imported` + `1` `failed` (`cand-0065`) = `243` Step 2 `import_ready` candidates.
- Across the full `2,722`-row Step 2 catalog: `242` imported + `1` quarantined (`cand-0065`) + `411` duplicates + `15` invalid + `231` licence-rejected + `1,698` licence-unverified + `124` retrieval-failed = `2,722`.

---

## 12. Final Eligible Workflow Count

- **Existing eligible Part B workflows before Step 3:** `408` (`411` total, `3` invalid)
- **Newly imported eligible Part B workflows in Step 3:** `242`
- **Final eligible Part B workflow count (`gamut` DB):** **`650`** (`653` total imported Part B rows, `3` invalid)

---

## 13. Remaining Shortfall to Approximately 1,500

- **Target:** ~`1,500` eligible workflows
- **Current eligible total:** `650`
- **Remaining shortfall:** **`850`** workflows (requires authenticated GitHub API access to verify the `348` remaining unverified catalog repositories or additional repository discovery without relaxing licence/validation rules).

---

## 14. Unresolved Local References

- **Before Step 3:** `133` Part B workflows (`130` eligible + `3` invalid)
- **Newly imported in Step 3 with `has_unresolved_local_refs = true`:** `26`
- **Final Part B `has_unresolved_local_refs = true`:** **`159`** (`156` eligible + `3` invalid)

---

## 15. GAP-02 Status

- **Status:** **OPEN** (`348/388` catalog repositories remain licence-unverified; no unverified repo was imported).

---

## 16. GAP-03 Exact Definition and Status

From `reports/part_b_batch3_independent_audit_and_gap_closure_report.md` (`L91`):
- **Definition:** *"Standalone `@playwright/test` CLI not installed; browser E2E relies on interactive browser subagent"* (`§12, §18`, Severity `Low`, Evidence `frontend/package.json`, Closure Criteria: *"Optional: install `@playwright/test` and commit repeatable `*.spec.ts` suite (`npx playwright test` pass)"*).
- **Status:** **OPEN (NOT IN STEP 3 SCOPE)**.

---

## 17. Targeted Tests (`gamut_test`)

- **Command:** `.venv/bin/pytest tests/test_part_b_step3_import.py -v` (verified `SELECT current_database() == 'gamut_test'`)
- **Result:** **`1 passed, 1 warning in 0.53s`** (covers valid import, local-ref persistence, existing-corpus dedup, intra-batch dedup, licence-unverified rejection, licence-rejected rejection, invalid YAML rejection, missing-file savepoint isolation, provenance/commit persistence, idempotent repeat import, and zero fake `Experiment`/`Execution`/`Finding`/`Job` creation).
- **Ruff Lint:** `.venv/bin/ruff check --ignore E501 src/gamut/part_b/step3_import.py tests/test_part_b_step3_import.py` — **All checks passed!**
- **Checks Marked `NOT REQUIRED`:** Full backend suite, Docker scanner tests, frontend build, worker E2E tests, and Part A evaluation tests (no API, worker, scanner, matching, or frontend code was changed).

---

## 18. Production Verification

- Verified `BEFORE_PART_B` (`total=411, valid=408, invalid=3, unresolved=133`) -> `AFTER_PART_B` (`total=653, valid=650, invalid=3, unresolved=159`).
- All `242` newly imported workflows have `Variant(kind='original')`, `40`-char `commit_sha`, permitted SPDX licence, and `0` scanner executions/findings.

---

## 19. Preservation Verification

Verified via `audit_preservation.py` after production import:
- **Protected SHA-256 Hashes (`5/5` MATCH):** `scanners.lock`, `truth/capability.yaml`, `data/bases/part_a_manifest.json`, `data/bases/part_a_v2_manifest.json`, `results/part_a_v2_metrics_e2.json`.
- **Live `gamut` Row Counts:** `workflow=710` (`468 + 242`), `variant=1891` (`1649 + 242`), `case=312` (unchanged), `experiment=18` (unchanged), `execution=10568` (unchanged), `finding=14962` (unchanged), `match=9284` (unchanged).
- **`/home/gjaya/gamut_github_publication`:** `git status --short` clean (untouched).

---

## 20. Limitations

1. **Shortfall to ~1,500:** `650` eligible Part B workflows leaves an `850`-workflow shortfall because `GITHUB_TOKEN` is not configured and `348/388` catalog repos remain unverified.
2. **Quarantined Candidate (`cand-0065`):** `Azure/azure-cli` `.github/workflows/TriggerReferenceDocsCI.yml` failed `original_yaml_hash_mismatch` and was excluded.
3. **Newly imported workflows are unscanned:** `242` new workflows have `0` scanner executions/findings (Step 4 scanner execution is not started).
4. **DB Unique Constraint:** `workflow` relies on advisory-lock + `SELECT` dedup in `step3_import.py` rather than a DB-level unique index.

---

## 21. Final Verdict

**ACCEPTED WITH DOCUMENTED LIMITATIONS**
