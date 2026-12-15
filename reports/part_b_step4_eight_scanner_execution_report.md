# GAMuT — Part B Step 4: Eight-Scanner Execution Report

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Verdict:** **ACCEPTED WITH DOCUMENTED LIMITATIONS**

---

## 1. Objective

Execute all eight configured security scanners against the expanded Part B corpus (`650` eligible real-world GitHub Actions workflows) in controlled, resumable batches (`Experiment #21`), reusing existing canonical executions for the `408` previously scanned workflows and executing all `8` scanners on the `242` newly imported Step 3 workflows, while preserving all historical Part A and Part B evidence.

---

## 2. Documents and Implementation Inspected

- `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
- `/home/gjaya/gamut/GAMUT_ANTIGRAVITY_HANDOVER.md`
- `docs/part_b_ai_assisted_finding_review_methodology_amendment.md`
- `docs/part_b_ai_review_owner_decisions.md`
- `reports/part_b_step2_corpus_expansion_preparation_report.md`
- `reports/part_b_step3_corpus_expansion_implementation_report.md`
- `reports/part_b_batch3_independent_audit_and_gap_closure_report.md`
- `scanners.lock`, `src/gamut/part_b/batch.py`, `src/gamut/scanners/registry.py`, `src/gamut/scanners/adapters.py`

---

## 3. Verified Starting Database State (`gamut`)

- `workflow`: `710` total (`650` eligible Part B workflows, `3` invalid Part B rows, `159` `has_unresolved_local_refs`)
- `case`: `312`, `variant`: `1891`, `experiment`: `18`, `execution`: `10568`, `finding`: `14962`, `match`: `9284`
- Protected SHA-256 hashes: `5/5` `MATCH`; `/home/gjaya/gamut_github_publication`: clean.

---

## 4. Experiment ID

- **Created Experiment:** **`Experiment #21`** (`source = 'benchmark'`, `name = 'part_b_step4_650_expanded_corpus'`, `batch_size = 25`, `256` `part_b_scan` jobs).

---

## 5. Corpus Manifest and Hash

- **Experiment Manifest Hash:** `857ccc2a150520edee6726fd28626bb746a52eace2d00ed92b0661718c789598`
- **Execution Output Manifest:** `data/corpus/manifests/part_b_step4_exp21_execution_manifest.json` (`5,200` canonical execution entries)
- **Jobs Summary:** `data/corpus/manifests/part_b_step4_exp21_jobs_summary.json`

---

## 6. Scanner Versions and Image Digests (`scanners.lock` & `scanner` Table)

| Scanner | Version | Input Shape | Image Digest / Config Hash (`scanner` DB) |
| --- | --- | --- | --- |
| `zizmor` | `1.33.1` | `file` | `sha256:80e8c4ec...343d3` / `ac32cd9a...14d1` |
| `poutine` | `1.1.6` | `repo` | `sha256:2bb41205...4da47` / `bdeab02d...3218` |
| `actionlint` | `1.7.12` | `file` | `sha256:fb55da7e...7fd863` / `d23079b2...5793` |
| `semgrep` | `1.188.0` | `file` | `sha256:3d783f8a...a668b` / `c107d4ce...eeee` |
| `scharf` | `1.4.2` | `repo` | `sha256:b6c2b98c...95c0a` / `e02b41f7...d156` |
| `gitleaks` | `8.30.1` | `file` | `sha256:01878c67...e226d` / `9e5cc91a...2cc3` |
| `scorecard` | `5.7.0` | `repo` | `sha256:a22cb5df...5d457` / `fad594b0...0599` |
| `octoscan` | `0.1.7` | `file` | `sha256:8b0dea72...7aec0` / `8c5372a6...a88a` |

*(Frizbee `0.1.12` remains retired and replaced by `scharf 1.4.2`.)*

---

## 7. Exact Scanner Configuration References

All scanners executed via `src/gamut/part_b/batch.py` (`run_scanner_on_part_b_items`) using frozen arguments from `scanners.lock`, vendored Semgrep rules (`verify_semgrep_rules_manifest`), offline-by-default network isolation (`network="none"`), and `DEFAULT_TIMEOUTS` (`src/gamut/scanners/registry.py`).

---

## 8. Existing Canonical Execution Reuse

- **`3,264`** historical canonical combinations (`408` previously scanned workflows × `8` scanners from Experiments `#7, #15, #16`) were reused via the cross-experiment `(input_hash, image_digest, config_hash)` cache in `process_part_b_job` without re-running Docker containers (`3,167` in pure-cache jobs + `97` inside mixed jobs).

---

## 9. New Execution Count

- **`1,936`** new workflow-scanner executions (`242` newly imported workflows × `8` scanners) were executed via Docker containers and persisted in `Experiment #21`.
- **Total Canonical Executions in `Experiment #21`:** **`5,200`** (`650 × 8`).

---

## 10. Per-Scanner Execution Totals (`Experiment #21`)

| Scanner | `completed_with_findings` | `completed_zero_findings` | `unsupported` | `failed` | `timed_out` | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `actionlint` | 230 | 420 | 0 | 0 | 0 | **650** |
| `gitleaks` | 0 | 650 | 0 | 0 | 0 | **650** |
| `octoscan` | 0 | 650 | 0 | 0 | 0 | **650** |
| `poutine` | 310 | 340 | 0 | 0 | 0 | **650** |
| `scharf` | 354 | 296 | 0 | 0 | 0 | **650** |
| `scorecard` | 518 | 132 | 0 | 0 | 0 | **650** |
| `semgrep` | 407 | 243 | 0 | 0 | 0 | **650** |
| `zizmor` | 595 | 55 | 0 | 0 | 0 | **650** |
| **Total** | **2,414** | **2,786** | **0** | **0** | **0** | **5,200** |

---

## 11. Per-Scanner Finding Totals (`Experiment #21`, 650 Workflows)

- `actionlint`: `516` (`388` historical + `128` new)
- `gitleaks`: `0` (`0` historical + `0` new)
- `octoscan`: `0` (`0` historical + `0` new)
- `poutine`: `613` (`393` historical + `220` new)
- `scharf`: `1,361` (`967` historical + `394` new)
- `scorecard`: `2,185` (`1,548` historical + `637` new)
- `semgrep`: `1,604` (`1,108` historical + `496` new)
- `zizmor`: `3,879` (`2,641` historical + `1,238` new)
- **Total Canonical Findings in `Experiment #21`:** **`10,158`** (`7,045` historical + `3,113` new).

---

## 12. Zero-Finding Execution Totals

- **`2,786`** canonical executions completed cleanly with zero findings (`gitleaks`: `650`, `octoscan`: `650`, `actionlint`: `420`, `poutine`: `340`, `scharf`: `296`, `semgrep`: `243`, `scorecard`: `132`, `zizmor`: `55`). Zero findings were never misclassified as failures.

---

## 13. Unsupported-Input Totals

- **`0`** `unsupported` executions in `Experiment #21` (all `650` eligible workflows were schema-valid and accepted by all 8 scanner adapters).

---

## 14. Failed and Timed-Out Execution Totals

- **`0`** `failed` canonical executions; **`0`** `timed_out` canonical executions; **`256/256`** `part_b_scan` jobs reached `state = 'completed'`.

---

## 15. Retry Counts

- **`0`** retries required during `Experiment #21` execution.

---

## 16. Raw Evidence Locations and Hash Verification

- Newly executed raw outputs stored under `data/runs/part_b/exp_21/<scanner>/<sha256>.json`.
- **Files verified:** **`84`** raw batch/repo JSON evidence files on disk; **`0`** SHA-256 hash mismatches (`HASH_MISMATCHES: 0`).

---

## 17. Workflow Provenance and Local-Reference Limitations

- All `650` eligible workflows retain full provenance (`source_repo`, `path`, `commit_sha`, `licence`, `file_hash`, `normalised_hash`).
- **`156`** eligible workflows (plus `3` pre-existing invalid rows = `159` total) retain `has_unresolved_local_refs = true`; local referenced files were not fabricated.

---

## 18. Duplicate Execution Checks

- Verified `GROUP BY experiment_id, scanner_id, variant_id HAVING COUNT(*) > 1` for `experiment_id = 21 AND is_canonical = true` returns **`0` rows**.

---

## 19. Targeted Tests (`gamut_test`)

- **Command:** `.venv/bin/pytest tests/test_phase5_part_b.py -k 'batch or cache' -v`
- **Result:** **`2 passed, 11 deselected, 2 warnings in 2.05s`** (`test_part_b_real_zizmor_probe_batch`, `test_part_b_repo_grouped_batching_idempotent_enqueue_and_hash_cache`).
- **Marked `NOT REQUIRED`:** Full backend suite, frontend build, Lab worker E2E tests, and Part A evaluation tests (no application, API, worker, scanner adapter, or frontend code was modified in Step 4).

---

## 20. Preservation Results

Verified via `audit_preservation.py` and SQL checks after `Experiment #21`:
- **Protected SHA-256 Hashes (`5/5` MATCH):** `scanners.lock`, `truth/capability.yaml`, `data/bases/part_a_manifest.json`, `data/bases/part_a_v2_manifest.json`, `results/part_a_v2_metrics_e2.json`.
- **Historical Part B Findings Preserved:** Exp `#7` (`876`), Exp `#15` (`703`), Exp `#16` (`5,466`) unchanged.
- **Database Counts (`gamut`):** `workflow=710`, `case=312` (unchanged), `variant=1891`, `experiment=19` (`18 + Exp #21`), `execution=15768` (`10568 + 5200`), `finding=25120` (`14962 + 10158`), `match=9284` (unchanged).
- **`/home/gjaya/gamut_github_publication`:** Clean and untouched.

---

## 21. GAP-02 Status

- **Status:** **OPEN** (`348/388` catalog repositories remain licence-unverified; out of Step 4 scope).

---

## 22. GAP-03 Status

- **Status:** **OPEN** (standalone `@playwright/test` CLI not installed; out of Step 4 scope).

---

## 23. AI Configuration Status

- `src/gamut/ai/service.py` remains `configured=False` (`NO_OLLAMA`, no `GAMUT_AI_API_KEY`/`GAMUT_AI_MODEL`); `0` AI labels generated and no AI schema migrations run in Step 4.

---

## 24. Remaining Limitations

1. Corpus remains at `650` eligible workflows (`850` short of ~`1,500`) pending authenticated GitHub API licence verification (`GAP-02`).
2. `156` eligible workflows carry `has_unresolved_local_refs = true` (local actions/reusable workflows not fetched).
3. `gitleaks` and `octoscan` produced `0` findings across all `650` eligible workflows.
4. AI advisory finding review (Step 5) has not yet started and requires AI provider provisioning (`Decision 2`).

---

## 25. Final Verdict

**ACCEPTED WITH DOCUMENTED LIMITATIONS**
