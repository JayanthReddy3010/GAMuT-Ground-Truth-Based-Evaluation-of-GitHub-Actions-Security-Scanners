# GAMuT — Checkpoint 5: Batch 2 Safe Import & Verification Report

**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Supporting Reports & Manifests:**
- Fetch failure investigation (32 HTTP 404s): `reports/part_b_checkpoint5_fetch_failure_investigation.md` + `data/corpus/manifests/part_b_batch2_404_investigation.json`
- Unresolved local references review (18 workflows): `reports/part_b_checkpoint5_local_reference_review.md`
- Fetch manifest: `data/corpus/manifests/part_b_batch2_fetch_manifest.json`
- Dry-run manifest: `data/corpus/manifests/part_b_batch2_dry_run_manifest.json`
- Import manifest: `data/corpus/manifests/part_b_batch2_ingest_manifest.json`

> **Scanner Non-Execution Statement:** **Zero scanners were executed** during this checkpoint. No new scanner experiment was created, Experiment `#7` (`624` canonical executions) remains untouched, and Checkpoint 6 has not started.

---

## 1. Original 62-Candidate Proposal

| Repository | SPDX Licence | Pinned Commit SHA | Proposed Candidates | Fetched | Excluded (`404`) | Imported (`unique`) |
|---|---|---|---:|---:|---:|---:|
| `microsoft/agent-lightning` | `MIT` | `6a48944cbf0cc9a466f067d703b525ad66e262cd` | `33` | `4` | `29` | `4` |
| `microsoft/react-native-macos` | `MIT` | `08bb337d46844abe24f30178db08b15d12709092` | `29` | `26` | `3` | `26` |
| **Total** | | | **62** | **30** | **32** | **30** |

---

## 2. Investigation of All 32 HTTP 404 Failures

All 32 failed paths were verified directly against the GitHub commit and recursive Git tree APIs at the exact pinned commits (`reports/part_b_checkpoint5_fetch_failure_investigation.md`):
- Both pinned commits exist (`commit_http = 200`, `tree_http = 200`).
- `microsoft/agent-lightning` @ `6a48944cbf` (`2026-12-09T03:22:55Z`): `5` `.github/workflows/` files in tree; all `29` failed catalog paths are `absent_from_tree_at_pinned_commit` and returned `HTTP 404` on direct retry.
- `microsoft/react-native-macos` @ `08bb337d46` (`2026-12-12T05:52:08Z`): `32` `.github/workflows/` files in tree; all `3` failed catalog paths are `absent_from_tree_at_pinned_commit` and returned `HTTP 404` on direct retry.
- Zero case-sensitivity mismatches or URL-encoding errors; no commits or repositories were substituted.

---

## 3. Review of All 18 Unresolved Local References

All `18` affected workflows belong to `microsoft/react-native-macos` @ `08bb337d46` (`reports/part_b_checkpoint5_local_reference_review.md`). Each local reference (`./.github/actions/...` or `./.github/workflows/...`) was verified against the upstream pinned Git tree, original YAML contents were preserved unchanged, and **all 18 remain eligible for Part B** under `§25.4` with `has_unresolved_local_refs = true`.

---

## 4. Final Pre-Import Reconciliation & Duplicate Verification

- Revalidated all `30` fetched candidates (`parse_safe_yaml`, `validate_github_workflow_schema`, `ALLOWED_SPDX_LICENSES`, exact `file_hash`, `normalised_hash`) against all existing `gamut` Part B workflows and within-batch candidates:
  - `30` `new_eligible_unique` (`0` exact duplicates, `0` normalised duplicates within Part B, `0` invalid YAML/schema, `0` excluded/unverified licences).
  - Informational cross-part check noted `1` hash match against non-Part-B rows (Part B deduplication is scoped to `Workflow.part == 'B'`).

---

## 5. Safe PostgreSQL Import (`gamut`) — Before & After Counts

Target database verified prior to write: `SELECT current_database()` → **`gamut`**.

| Table / Metric | Before Import | After Import | Delta |
|---|---:|---:|---:|
| `workflow` (all) | `138` | **`168`** | **`+30`** |
| `workflow` (`part='B'`) | `81` | **`111`** | **`+30`** |
| `variant` (`original`) | `1,307` | **`1,337`** | **`+30`** |
| `case` | `308` | `308` | `0` |
| `experiment` | `12` | `12` | `0` |
| `execution` | `7,926` | `7,926` | `0` |
| `finding` | `8,789` | `8,789` | `0` |
| `match` | `9,284` | `9,284` | `0` |

- **Imported Workflow IDs:** `156`–`185` (`dataset_id='part_b_batch2'`, `import_method='pinned_commit_fetch_batch2'`, `4` from `microsoft/agent-lightning` + `26` from `microsoft/react-native-macos`, `18` flagged `has_unresolved_local_refs=true`).

---

## 6. Backend, Frontend & Live Browser Verification

- **Full non-Docker pytest suite (`gamut_test`):** `.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k 'not docker' -q` → **`155 passed, 2 deselected, 2 warnings in 47.21s`**.
- **Ruff lint:** `.venv/bin/ruff check --ignore B008,E501 src/gamut/part_b/ src/gamut/api/corpus.py tests/test_phase5_part_b.py` → **`All checks passed!`**.
- **Frontend TypeScript & Build:** `cd frontend && npx tsc --noEmit && npm run build` → **`0` errors, `40` modules transformed, built in `864ms`**.
- **Live API (`http://127.0.0.1:8000`):**
  - `GET /api/v1/corpus/overview`: `total_workflows=111`, `eligible_workflows=108`, `excluded_workflows=3`, `unique_workflows=108`, `duplicate_workflows=0`, `invalid_yaml_workflows=3`, `unsupported_workflows=48`, `unresolved_local_refs_workflows=48`, `repository_count=11`, `organisation_count=5`.
  - `GET /api/v1/corpus/workflows?dataset_id=part_b_batch2&limit=5&offset=0`: `total=30`, `items=5`.
- **Live Browser (`http://127.0.0.1:5173/`, read-only):**
  - `0` console errors and `0` HTTP `>= 400` requests across `35` requests.
  - Overview KPIs (`111` / `108` / `3` / `11` / `5` / `48`), mandatory caption `"Native scanner findings. No ground truth. Not a measure of accuracy."`, Experiment `#7` unchanged (`78` completed, `0` failed), Workflow Explorer (`111` total, `agent-lightning` `4`, `react-native-macos` `26`), and Workflow Details (`#156` complete context + `0` executions/findings empty states; `#161` incomplete context warning with `unresolved_local_refs`) all verified; latest screenshot: `C:/Users/gjaya/.gemini/antigravity/brain/9035fa29-f676-4d4c-adb0-aa8c7a0dd8cf/browser_evidence/cd04cc54-0c3c-4225-9f24-c379da083a32/final_step_86.png`.

---

## 7. Preservation Audit Results

- **`audit_preservation.py`:** `5/5` protected SHA-256 hashes **MATCH** (`scanners.lock`, `truth/capability.yaml`, `part_a_manifest.json`, `part_a_v2_manifest.json`, `part_a_v2_metrics_e2.json`).
- Live `gamut` triggers and Experiment `#7` (`624` canonical executions) remain unchanged.
- `/home/gjaya/gamut_github_publication` untouched; no Git commits/pushes/tags performed.

---

## 8. Separate Scanner Execution Proposal (Awaiting Approval — NOT EXECUTED)

- **Target Dataset:** `dataset_id = 'part_b_batch2'` (`30` newly imported eligible unique workflows: `4` in `microsoft/agent-lightning`, `26` in `microsoft/react-native-macos`).
- **Expected Canonical Executions:** **`30 × 8 = 240` canonical executions** across the 8 locked scanners (`scanners.lock`, `scharf` fallback) in a **new Part B experiment** (`Experiment #7` untouched).
- **Execution Strategy:** Repo-grouped batching (`poutine`, `scharf`, `scorecard`) + directory batching (`actionlint`, `gitleaks`, `octoscan`, `semgrep`, `zizmor`), `--network=none` where supported, SHA-256 raw output storage (`data/runs/`), `(input_hash, image_digest, config_hash)` cache reuse, and retry only on infrastructure errors (`timed_out`, `docker_exec_error:*`, `image_digest_*`).
- **Estimated Runtime:** ~1–2 minutes total based on Experiment `#7` runtimes (`semgrep` ~`4.4s` avg, other 7 scanners `324–686 ms`).

---

## 9. Remaining Limitations
1. Scanners have **not** yet been executed on the `30` newly imported Batch 2 workflows (awaiting separate explicit approval).
2. `32/62` Batch 2 catalog candidates were `404` at their pinned commits and remain excluded (`fetch_failure`).
3. `18/30` Batch 2 workflows have `has_unresolved_local_refs=true` (`§25.4`).
4. `373/388` catalog repositories remain unverified; `0` genuine human finding labels exist in `gamut`; Docker scanner tests remain excluded.
