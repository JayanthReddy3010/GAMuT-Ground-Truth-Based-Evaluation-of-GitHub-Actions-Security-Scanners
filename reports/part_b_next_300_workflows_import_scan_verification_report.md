# GAMuT — Part B Next 300 Workflows Import, Scan & Verification Report

**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Handover:** `GAMUT_ANTIGRAVITY_HANDOVER.md`
**Final Acceptance Verdict:** **PASS WITH DOCUMENTED LIMITATIONS**

---

## 1. Executive Summary

Stages A–I have been completed in exact dependency order:
- **Experiment #15** (`part-b-corpus-batch2`) independently audited and verified (**PASS**).
- **Combined Part B Dashboard** (`Exp #7 + #15`) verified against DB, API, and responsive browser (**PASS**).
- **300 newly imported, eligible, valid, unique Part B workflows** (`IDs 186–485`, `dataset_id='part_b_batch3'`) selected from `10` individually licence-verified permissive (`MIT` / `Apache-2.0`) repositories at pinned commits, deduplicated against all existing Part B workflows and within the batch, and imported into `gamut`.
- **Experiment #16** (`part-b-corpus-batch3-300`, `manifest_hash`: `366006bf776c5b078a0432d4e8cd3befdfadf6bf43a9e445181621fabfa8fe5a`) executed all **`2,400`** canonical scanner jobs (`300 × 8`) with **`0` failures, `0` timeouts, `0` unsupported, `0` duplicates**, producing **`5,466` native findings** and **`69/69` SHA-256-verified raw evidence files**.

---

## 2. Experiment #15 Audit Results (Stage A — PASS)

See `reports/part_b_experiment15_independent_audit.md`:
- `30` workflows (`156–185`, `4` `microsoft/agent-lightning` + `26` `microsoft/react-native-macos`), `240` canonical executions (`112` with findings, `128` zero findings, `0` failed/TO/unsupported/duplicates), `703` native findings (`actionlint 23`, `gitleaks 0`, `octoscan 0`, `poutine 34`, `scharf 94`, `scorecard 122`, `semgrep 119`, `zizmor 311`), `11/11` SHA-256 raw evidence files verified.

---

## 3. Combined Dashboard Verification Before Batch 3 (Stage B — PASS)

See `reports/part_b_combined_dashboard_verification_stage_b.md`:
- Verified `111` imported workflows (`108` eligible, `3` excluded), `11` repositories, `5` organisations, `48` unresolved local refs, `1,579` native findings (`Exp #7 + #15`), mandatory caption visible, `0` console errors, `0` HTTP `>= 400`, `0` horizontal overflow at `1440×900`, `768×900`, `390×844`.

---

## 4. Source Corpus, Licence Verification & Candidate Selection (Stage C)

- **Existing Part B Baseline Inventory:** `111` workflows (`81` Batch 1 + `30` Batch 2).
- **Candidate Pool Examined:** `404` unimported catalog candidates across `10` already-verified permissive (`MIT` / `Apache-2.0`) repositories in `data/corpus/manifests/part_b_licence_decisions.json` (each backed by GitHub API metadata, pinned 40-char commit SHA, and verified `LICENSE` file at that exact commit).
- **Pool Fetch & Validation (`workflows_batch3_pool`):**
  - `333` fetched, `71` excluded (`fetch_failure`, HTTP `404` at pinned commit), `11` excluded (`schema_invalid`), `0` `invalid_yaml`, `0` duplicates → **`322` `new_eligible_unique` workflows**.
- **Final Deterministic 300-Workflow Selection (`data/corpus/manifests/part_b_batch3_300_dry_run_manifest.json`):**
  - **Total selected:** **`300`** (`300` fetched, `300` YAML-valid, `300` schema-valid, `300` `MIT`/`Apache-2.0` licence-eligible, `0` exact duplicates, `0` normalised duplicates, `85` tagged `has_unresolved_local_refs=True` per `§25.4`).
  - **By Repository (`10` repos across `5` orgs):** `microsoft/promptflow` (`94`, MIT), `Azure/Azure-Sentinel` (`33`, MIT), `Tencent/Hippy` (`30`, Apache-2.0), `microsoft/onnxruntime` (`28`, MIT), `aws/aws-cdk` (`24`, Apache-2.0), `google/or-tools` (`24`, Apache-2.0), `microsoft/genaiscript` (`19`, MIT), `aws/karpenter-provider-aws` (`18`, Apache-2.0), `Azure/azure-rest-api-specs` (`17`, MIT), `microsoft/msquic` (`13`, MIT).

---

## 5. Import Results & Database Reconciliation (Stage D)

Verified `SELECT current_database()` → **`gamut`** before import (`data/corpus/manifests/part_b_batch3_ingest_manifest.json`):
- **Newly Imported Workflows:** `300` (`IDs 186–485`, `all_valid=True`, `0` duplicates, `85` `has_unresolved_local_refs=True`).
- **Database Counts:**
  - `workflow`: `168` → **`468`** (`part='B'`: `111` → **`411`**, comprising `408` eligible + `3` invalid).
  - `variant`: `1,337` → **`1,637`** (`+300` `original` variants).
  - `case`: `308` (unchanged by import).

---

## 6. Experiment #16 Scanner Execution & Raw Evidence Reconciliation (Stage E)

- **Experiment ID:** **`16`** (`part-b-corpus-batch3-300`, `manifest_hash`: `366006bf776c5b078a0432d4e8cd3befdfadf6bf43a9e445181621fabfa8fe5a`)
- **Scanner Set:** `8` locked scanners (`scanners.lock`, with `scharf` `1.4.2` as documented fallback for `frizbee`).
- **Jobs:** `92 / 92` `part_b_scan` jobs **`completed`** (`batch_size=30`).
- **Canonical Executions:** **`2,400 / 2,400`** (`1,258` `completed_with_findings`, `1,142` `completed_zero_findings`, `0` `failed`, `0` `timed_out`, `0` `unsupported`, `0` noncanonical retries, `0` duplicate canonical rows).

| Scanner | Version | Canon Execs | With Findings | Zero Findings | Native Findings | Runtime min/avg/max (ms) |
|---|---|---:|---:|---:|---:|---|
| `actionlint` | `1.7.12` | `300` | `156` | `144` | `333` | `370 / 439 / 628` |
| `gitleaks` | `8.30.1` | `300` | `0` | `300` | `0` | `731 / 848 / 1084` |
| `octoscan` | `0.1.7` | `300` | `0` | `300` | `0` | `297 / 380 / 413` |
| `poutine` | `1.1.6` | `300` | `168` | `132` | `295` | `476 / 578 / 654` |
| `scharf` | `1.4.2` | `300` | `185` | `115` | `783` | `350 / 385 / 410` |
| `scorecard` | `5.7.0` | `300` | `255` | `45` | `1,270` | `357 / 470 / 549` |
| `semgrep` | `1.188.0` | `300` | `204` | `96` | `848` | `4039 / 4773 / 5392` |
| `zizmor` | `1.33.1` | `300` | `290` | `10` | `1,937` | `589 / 716 / 837` |
| **Total** | | **2,400** | **1,258** | **1,142** | **5,466** | — |

- **Raw Evidence SHA-256 Verification (`data/runs/exp_16/`):** **`69 / 69`** raw JSON files verified on disk matching all `67` distinct DB hashes (`missing = set()`, `mismatches = []`).

---

## 7. Combined Part B Dashboard (`Exp #7 + #15 + #16`), Tests & Preservation (Stages F–H)

- **Combined Part B Totals (`GET /api/v1/corpus/overview`):**
  - `411` imported workflows (`408` eligible, `3` excluded), `12` repositories, `5` organisations, `133` unresolved local refs.
  - `3,264` total canonical executions (`408 / 408` = `100.0%`, `0` failed across all 8 scanners).
  - **`7,045` total native findings:** `actionlint 388`, `gitleaks 0`, `octoscan 0`, `poutine 393`, `scharf 967`, `scorecard 1,548`, `semgrep 1,108`, `zizmor 2,641`.
- **Backend Tests (`gamut_test`):** `.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k 'not docker' -q` → **`155 passed, 2 deselected, 2 warnings in 47.70s`**.
- **Ruff Lint:** **`All checks passed!`**.
- **Frontend Build:** `cd frontend && npx tsc --noEmit && npm run build` → **`0` errors, `40` modules transformed, built in `760ms`**.
- **Browser Verification (`1440×900`, `768×900`, `390×844`):** `0` console errors, `0` HTTP `>= 400` (`43` requests), `0` horizontal overflow (`hScrolled: false`), mandatory disclaimer visible, Workflow `#392` (`microsoft/promptflow`) verified (`8` executions, `18` findings); latest screenshot: `C:/Users/gjaya/.gemini/antigravity/brain/9035fa29-f676-4d4c-adb0-aa8c7a0dd8cf/browser_evidence/cd04cc54-0c3c-4225-9f24-c379da083a32/final_step_127.png`.
- **Preservation:**
  - `Experiment #3` (`7,200` canonical), `Experiment #7` (`702` total = `624` canonical + `78` noncanonical), `Experiment #15` (`240` canonical) unchanged.
  - `5/5` protected SHA-256 hashes **MATCH**; `gamut` triggers unchanged; `/home/gjaya/gamut_github_publication` untouched.
- **Human Finding-Label Sample (`§27.2`):** `180` sampled items (`finding_sample_item`), **`0` genuine human labels** (`finding_label = 0`), precision and Wilson 95% CIs withheld (`null`).

---

## 8. Limitations & Tests Not Run

1. **Tests not run:** Docker probe/scanner integration tests (`tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`, `-k 'docker'` — `2` deselected) and standalone `@playwright/test` CLI (not installed in WSL; browser subagent used instead).
2. **Human labels pending:** `0` genuine human labels submitted in `gamut`; sample remains at `180` items from Experiment `#7` until human reviewers label findings.
3. **Catalog scope:** `373/388` catalog repositories remain unverified; `133/408` eligible Part B workflows carry `has_unresolved_local_refs=True` (`§25.4`).
4. **Documented scanner substitution:** `scharf` (`1.4.2`) remains the documented fallback for `frizbee`.
