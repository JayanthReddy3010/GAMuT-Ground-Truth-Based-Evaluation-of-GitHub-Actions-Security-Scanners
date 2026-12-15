# GAMuT — Checkpoint 5: Batch 2 Canonical Scanner Execution Report

**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Experiment ID:** **`15`** (`part-b-corpus-batch2`, `manifest_hash`: `53a547de6d89d2e4035c0d573c1aef3537ae57b62bf0217364f5b1b5b56e74ef`)
**Status:** **COMPLETE — STOPPED BEFORE CHECKPOINT 6**

---

## 1. Scope, Authorization & Pre-Flight Verification

- **Target DB Verified:** `SELECT current_database()` → **`gamut`**.
- **Workflows (`dataset_id='part_b_batch2'`):** `30` eligible unique workflows (`IDs 156–185`, `all_valid=True`):
  - `microsoft/agent-lightning`: `4` workflows (`IDs 156–159`, MIT, SHA `6a48944cbf0cc9a466f067d703b525ad66e262cd`)
  - `microsoft/react-native-macos`: `26` workflows (`IDs 160–185`, MIT, SHA `08bb337d46844abe24f30178db08b15d12709092`; `18` tagged `has_unresolved_local_refs=True`)
- **Locked Scanners Verified (`scanners.lock` + `gamut` `scanner` table + local Docker images):**
  - `actionlint` `1.7.12`, `gitleaks` `8.30.1`, `octoscan` `0.1.7`, `poutine` `1.1.6`, `scharf` `1.4.2`, `scorecard` `5.7.0`, `semgrep` `1.188.0`, `zizmor` `1.33.1`.
- **Job Grouping (`enqueue_part_b_scan`, `batch_size=30`):** `11` `part_b_scan` jobs (`IDs 7663–7673`):
  - Repo-grouped (`4` + `26`): `poutine`, `scharf`, `scorecard` (6 jobs)
  - Directory-batched (`30`): `actionlint`, `gitleaks`, `octoscan`, `semgrep`, `zizmor` (5 jobs)

---

## 2. Execution Reconciliation & Per-Scanner Results (Experiment #15)

- **Jobs:** `11 / 11` **`completed`** (`0` queued, `0` failed).
- **Canonical Executions (`is_canonical = true`):** **`240 / 240`** (`30 × 8`), `0` noncanonical retries, `0` duplicate `(variant_id, scanner_id)` pairs:
  - `completed_with_findings`: **`112`**
  - `completed_zero_findings`: **`128`**
  - `failed`: **`0`**, `timed_out`: **`0`**, `unsupported`: **`0`**
- **Total Native Findings Persisted (Experiment #15):** **`703`**

| Scanner | Version | Canonical Execs | With Findings | Zero Findings | Failed / TO / Unsup | Native Findings | Runtime min / avg / max (ms) |
|---|---|---:|---:|---:|---:|---:|---|
| `actionlint` | `1.7.12` | `30` | `8` | `22` | `0 / 0 / 0` | `23` | `461 / 461 / 461` |
| `gitleaks` | `8.30.1` | `30` | `0` | `30` | `0 / 0 / 0` | `0` | `881 / 881 / 881` |
| `octoscan` | `0.1.7` | `30` | `0` | `30` | `0 / 0 / 0` | `0` | `468 / 468 / 468` |
| `poutine` | `1.1.6` | `30` | `10` | `20` | `0 / 0 / 0` | `34` | `604 / 611 / 660` |
| `scharf` | `1.4.2` | `30` | `19` | `11` | `0 / 0 / 0` | `94` | `412 / 490 / 502` |
| `scorecard` | `5.7.0` | `30` | `26` | `4` | `0 / 0 / 0` | `122` | `504 / 513 / 570` |
| `semgrep` | `1.188.0` | `30` | `20` | `10` | `0 / 0 / 0` | `119` | `6610 / 6610 / 6610` |
| `zizmor` | `1.33.1` | `30` | `29` | `1` | `0 / 0 / 0` | `311` | `736 / 736 / 736` |
| **Total** | | **240** | **112** | **128** | **0 / 0 / 0** | **703** | — |

---

## 3. Raw Output SHA-256 Evidence Verification

- All **`11 / 11`** raw JSON output files under `data/runs/exp_15/<scanner>/<sha256>.json` were verified on disk (`sha256_match = True`, `0` missing, `0` mismatches), covering all `10` distinct DB `coalesce(batch_raw_output_hash, raw_output_hash)` values (`gitleaks` and `octoscan` both produced empty `[]` SHA-256 `37517e5f...`).

---

## 4. API, Live Dashboard, Tests & Preservation Verification

- **Combined Part B Live API (`GET /api/v1/corpus/overview`):**
  - `total_workflows=111`, `eligible_workflows=108` (`78` Batch 1 + `30` Batch 2), `excluded_workflows=3`, `repository_count=11`, `organisation_count=5`.
  - Combined canonical executions across all 8 scanners: `108 / 108` (`100.0%`, `0` failed, `864` total canonical executions = `624` Exp #7 + `240` Exp #15).
  - Combined native findings: `1,579` (`876` Exp #7 + `703` Exp #15): `actionlint` `55`, `gitleaks` `0`, `octoscan` `0`, `poutine` `98`, `scharf` `184`, `scorecard` `278`, `semgrep` `260`, `zizmor` `704`.
- **Live Browser (`http://127.0.0.1:5173/`, read-only):**
  - `0` console errors, `0` HTTP `>= 400` requests across `35` requests.
  - Mandatory disclaimer `"Native scanner findings. No ground truth. Not a measure of accuracy."` visible.
  - Workflow `#156` (`agent-lightning/docs.yml`): `8` executions, `5` findings with Evidence Ref hashes.
  - Workflow `#161` (`react-native-macos/bump-podfile-lock.yml`): `Incomplete Repository Context (Scanned: 8 scanner executions)`, `8` executions, `10` findings.
  - Latest screenshot: `C:/Users/gjaya/.gemini/antigravity/brain/9035fa29-f676-4d4c-adb0-aa8c7a0dd8cf/browser_evidence/cd04cc54-0c3c-4225-9f24-c379da083a32/final_step_101.png`.
- **Automated Tests & Build:**
  - `.venv/bin/pytest tests/test_phase5_part_b.py -v` (`gamut_test`) → **`13 passed, 2 warnings in 5.01s`**.
  - `.venv/bin/ruff check --ignore B008,E501 src/gamut/part_b/ src/gamut/api/corpus.py tests/test_phase5_part_b.py` → **`All checks passed!`**.
  - `cd frontend && npx tsc --noEmit && npm run build` → **`0` errors, `40` modules transformed, built in `907ms`**.
- **Preservation (`audit_preservation.py`):**
  - `5/5` protected SHA-256 hashes **MATCH**.
  - **Experiment `#7` untouched:** `(702 total, 624 canonical, 78 noncanonical)`.
  - `gamut` DB triggers unchanged; `/home/gjaya/gamut_github_publication` untouched; no Git commits/pushes/tags.

---

## 5. Limitations & Next Recommended Action

1. `0` genuine human finding labels exist in `gamut` (`finding_label = 0`); precision estimates remain withheld until human labelling occurs (and `finding_sample_item` currently reflects the 180-item Exp #7 sample).
2. `373/388` catalog repositories remain unverified/unimported; `18/30` Batch 2 workflows carry `has_unresolved_local_refs=True` (`§25.4`).
3. **Next Recommended Action:** Review Experiment `#15` results and explicitly authorize **Checkpoint 6** (next incremental corpus expansion batch from the remaining `372` already-verified permissive workflows, or expanding the stratified finding-label sample) before any further imports or scans.
