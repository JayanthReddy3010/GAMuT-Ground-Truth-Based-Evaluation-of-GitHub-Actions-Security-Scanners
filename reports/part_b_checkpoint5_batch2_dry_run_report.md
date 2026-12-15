# GAMuT — Checkpoint 5: Batch 2 (62-Workflow) Preparation & Dry-Run Report

**Repository:** `/home/gjaya/gamut`
**Machine-Readable Manifests:**
- Fetch manifest: `data/corpus/manifests/part_b_batch2_fetch_manifest.json`
- Dry-run candidate manifest: `data/corpus/manifests/part_b_batch2_dry_run_manifest.json`
**Status:** **PREPARATION & DRY RUN COMPLETE — WAITING FOR OWNER APPROVAL TO IMPORT & SCAN**

> **Explicit Preservation & Non-Execution Statement:** Zero workflows were imported into PostgreSQL (`proposed_db_writes = 0`), zero scanners were executed, Experiment `#7` (`624` canonical executions) and all Part A / protected artifacts remain untouched.

---

## 1. Batch Identity & Pinned Commits

| Repository | SPDX Licence | Pinned Full Commit SHA | Catalog Candidates | Fetched | Fetch Failure (`404` at pinned SHA) |
|---|---|---|---:|---:|---:|
| `microsoft/agent-lightning` | `MIT` | `6a48944cbf0cc9a466f067d703b525ad66e262cd` | `33` | `4` | `29` |
| `microsoft/react-native-macos` | `MIT` | `08bb337d46844abe24f30178db08b15d12709092` | `29` | `26` | `3` |
| **Total** | | | **62** | **30** | **32** |

---

## 2. Licence Evidence (`data/corpus/manifests/part_b_licence_decisions.json`)

- `microsoft/agent-lightning`: `MIT` (`permissive_spdx_and_license_file_verified`), `evidence_url`: `https://api.github.com/repos/microsoft/agent-lightning`, `license_file_ref`: `https://raw.githubusercontent.com/microsoft/agent-lightning/6a48944cbf0cc9a466f067d703b525ad66e262cd/LICENSE`, verified `2026-12-13T13:16:21.081491+00:00`.
- `microsoft/react-native-macos`: `MIT` (`permissive_spdx_and_license_file_verified`), `evidence_url`: `https://api.github.com/repos/microsoft/react-native-macos`, `license_file_ref`: `https://raw.githubusercontent.com/microsoft/react-native-macos/08bb337d46844abe24f30178db08b15d12709092/LICENSE`, verified `2026-12-13T13:16:38.437595+00:00`.

---

## 3. Candidate-Level Validation, Deduplication & Final Classification

All `62` candidates were evaluated by `preview_corpus_directory_dry_run` (`src/gamut/part_b/corpus.py`) against all existing Part B `Workflow` rows in `gamut` and within the 62-candidate batch:

| Metric / Classification | Count | Notes |
|---|---:|---|
| **Total proposed candidates** | **62** | `33` `agent-lightning` + `29` `react-native-macos` |
| **Successfully fetched** | **30** | Stored inertly in `data/corpus/workflows_batch2/` |
| **Fetch failures (`empty_or_status_404`)** | **32** | `29` in `agent-lightning`, `3` in `react-native-macos` (removed/renamed between Feb 2026 catalog snapshot and pinned commits) |
| **YAML-valid (of fetched)** | **30** | `parse_safe_yaml` passed on `30/30` |
| **Schema-valid (of fetched)** | **30** | `validate_github_workflow_schema` passed on `30/30` |
| **Licence-eligible (of fetched)** | **30** | `MIT` in `ALLOWED_SPDX_LICENSES` |
| **Exact duplicates** | **0** | Checked against existing `81` `gamut` Part B workflows and within batch |
| **Normalised duplicates** | **0** | Checked against existing `81` `gamut` Part B workflows and within batch |
| **Invalid YAML / Schema invalid** | **0 / 0** | — |
| **Excluded / Unverified licences** | **0 / 0** | — |
| **Final `new_eligible_unique` workflows** | **30** | `4` `agent-lightning` + `26` `react-native-macos` |
| **Unresolved local references (warning)** | **18** | All `18` in `microsoft/react-native-macos`; flagged `has_unresolved_local_refs=True` (`§25.4`) |
| **Proposed DB writes during dry run** | **0** | Non-mutating read-only session |

Full candidate-level provenance (source repo, path, commit SHA, source URL, file SHA-256, normalised SHA-256, triggers, job count, local dependencies, classification) is recorded in `data/corpus/manifests/part_b_batch2_dry_run_manifest.json`.

---

## 4. Resource & Scanner Execution Estimates (Batch 2 Import & Scan)

- **Proposed Canonical Executions:** **`30` eligible unique workflows × `8` scanners = `240` canonical executions** (repo-grouped for `poutine`, `scharf`, `scorecard`; directory-batched for `actionlint`, `gitleaks`, `octoscan`, `semgrep`, `zizmor`).
- **Estimated Runtime (based on Experiment `#7` `78`-workflow actuals):**
  - `semgrep` (`4,420 ms` mean, `5,021 ms` max per repo/batch) + 7 fast scanners (`324–686 ms` mean) → ~1–2 minutes total across `2` repositories (`4` files + `26` files).
- **Storage & Reliability:**
  - `953 GiB` free disk; `7.6 GiB` WSL RAM (`6.2 GiB` available).
  - Execution uses `scanners.lock` pinned images, `--network=none` where supported, SHA-256 raw output addressing (`data/runs/`), `(input_hash, image_digest, config_hash)` cache reuse, and retry only on infrastructure failures (`timed_out`, `docker_exec_error:*`, `image_digest_*`).

---

## 5. Tests, Lint & Preservation Results

- **Dry-run & Part B regression tests (`gamut_test`):** `.venv/bin/pytest tests/test_phase5_part_b.py -v` → **`13 passed, 2 warnings in 5.11s`** (includes `test_part_b_dry_run_preview_classification_and_zero_db_writes`).
- **Ruff lint:** `.venv/bin/ruff check --ignore B008,E501 src/gamut/part_b/corpus.py tests/test_phase5_part_b.py` → **`All checks passed!`**.
- **Preservation check (`audit_preservation.py`):**
  - `5/5` protected SHA-256 hashes **MATCH** (`scanners.lock`, `truth/capability.yaml`, `part_a_manifest.json`, `part_a_v2_manifest.json`, `part_a_v2_metrics_e2.json`).
  - Live `gamut` DB counts and triggers unchanged (`workflow=138`, `case=308`, `variant=1307`, `experiment=12`, `execution=7926`, `finding=8789`, `match=9284`; Experiment `#7` untouched).

---

## 6. Known Limitations & Approval Gate

1. `32/62` catalog entries returned `404` at the pinned commits (`29` in `microsoft/agent-lightning`, `3` in `microsoft/react-native-macos`); per plan rules, no alternative commits or repositories were substituted.
2. `18/30` fetched workflows reference local actions/workflows (`has_unresolved_local_refs=True`); these will be tagged and disclosed per `§25.4`.
3. **Approval Gate:** Awaiting explicit owner approval before importing the `30` eligible unique workflows into `gamut` and running the `240` canonical scanner executions in a new Part B experiment.
