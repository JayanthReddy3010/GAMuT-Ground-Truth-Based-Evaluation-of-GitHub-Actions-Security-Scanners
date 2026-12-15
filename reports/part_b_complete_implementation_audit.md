# GAMuT — Part B Complete Implementation, Scanner Execution & Compliance Audit

**Audit Mode:** Strictly Read-Only
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`
**Overall Part B Status:** **PARTIALLY READY — DOCUMENTED GAPS**

---

## 1. Executive Summary
Part B (`Corpus Scan, Comparison and Interactive Section`) is implemented end-to-end for an **81-workflow licence-verified subset** (`part_b_verified_v1`, Experiment `#7`) with `78` valid workflows scanned across all `8` active scanners (`624` canonical executions, `876` native findings, `206/206` SHA-256-verified raw outputs, and `180` stratified finding-label sample items). The live Corpus dashboard loads cleanly (`0` console errors, `0` failed HTTP requests) and enforces the mandatory no-ground-truth caption. However, material gaps remain against the authoritative plan: `373/388` reference repositories remain licence-unverified (`81/2,722` workflows ingested), five `§23.2` API endpoints return `HTTP 404`, `Finding` DB persistence lacks secret redaction, `GET /api/v1/finding-labels/queue` is unpaginated, and the `§27.2` human finding-label workflow lacks submission UI, Cohen's kappa, and R3 adjudication.

---

## 2. Audit Scope & Methodology
Strictly read-only inspection of source code, `scanners.lock`, `truth/`, `data/corpus/`, `data/probes/`, `data/runs/part_b/`, PostgreSQL (`gamut` read-only), live FastAPI (`127.0.0.1:8000`), live Vite React UI (`127.0.0.1:5173`), and non-destructive `gamut_test` tests (`tests/test_phase5_part_b.py`). No source files, DB records, manifests, or experiments were modified.

---

## 3. Current Git & Environment State
- **Directory:** `/home/gjaya/gamut` | **Branch:** `master` | **HEAD:** `97b8857 feat: integrate GAMuT backend and dashboard`
- **4 Local Checkpoint Commits:** `5ab24c0`, `5443a94`, `4198567`, `97b8857`
- **Working Tree:** `M tests/test_phase3_queue_worker_and_api.py` + untracked `data/`, `results/`, `review_upload/`, `*.zip`, `frontend/node_modules/`
- **Runtime:** Python `3.13.18`, Node `v22.22.1`, Docker `29.8.2`, `gamut-postgres` (`127.0.0.1:5433`), Alembic `b2e4c19a7f01`, API `200`, Vite `5173` live during browser audit.

---

## 4. Authoritative Plan Compliance Matrix

| Plan Area | Sections | Classification | Key Evidence / Gap |
|---|---|---|---|
| Corpus ingestion & provenance | `§8.1` | **PARTIALLY IMPLEMENTED** | `81/2,722` workflows ingested (`part_b_verified_v1`); `license_file_ref`/`evidence_url` not persisted to `Workflow` |
| Licensing & export policy | `§9`, `§26.5` | **PARTIALLY IMPLEMENTED** | `15/388` repos checked (`12` eligible, `3` rejected, `373` unverified); aggregate-only exports verified |
| Dedup & workflow validation | `§8.1`, `§25.4` | **IMPLEMENTED AND VERIFIED** | `78` unique valid, `3` invalid YAML, `0` duplicates, `30` `has_unresolved_local_refs` |
| Eight-scanner integration & probes | `§5`, `§24.1–24.3` | **IMPLEMENTED AND VERIFIED** *(with `semgrep` pip caveat)* | `8/8` pinned (`scharf` replaces `frizbee`); `81/81` probe JSONs; `semgrep` `binary_sha256: null` |
| Batch scanning & repo grouping | `§8.2`, `§24.4`, `§25.4` | **PARTIALLY IMPLEMENTED** | File scanners directory-batched; repo scanners use `eff_batch=1` mini-repos; `created_at` breaks enqueue idempotency |
| Execution completeness (Exp `#7`) | `§6.7`, `§8.2` | **IMPLEMENTED AND VERIFIED** *(for `78`-WF subset)* | `254` jobs, `624/624` canonical executions, `206/206` raw evidence SHA-256 matches |
| Finding normalisation & redaction | `§11`, `§13`, `§26.3` | **PARTIALLY IMPLEMENTED** | Disk evidence redacted; `normalise.py`/`runner.py` write unredacted `Finding.message`/`raw` to DB |
| Part B metrics & caption | `§8.3` | **IMPLEMENTED AND VERIFIED** | Coverage, density, Jaccard, runtime, reliability verified; mandatory caption present; no recall/ranking |
| Finding-label sample & precision | `§27.2`, `§27.3` | **PARTIALLY IMPLEMENTED** | `180` sampled (`seed=42`, `0` labels); precision withheld (`null`); missing UI submission, kappa, R3 adjudication |
| Backend APIs (`§23`) | `§23.1–23.4` | **PARTIALLY IMPLEMENTED** | `/api/v1/metrics/corpus/*` & `/capability` return `404`; `/finding-labels/queue` unpaginated |
| Frontend Corpus dashboard | `§15` | **PARTIALLY IMPLEMENTED** | Live UI works (`0` errors); missing status/p95 columns, evidence links, charts, label submission UI |
| Testing & Playwright | `§18` | **PARTIALLY IMPLEMENTED** | `6/6` `test_phase5_part_b.py` pass; `tsc`/Vite pass; live browser audited; no Playwright suite |

---

## 5. Corpus Ingestion Results
- **Reference Dataset:** `https://github.com/sparkrew/github-actions-security` @ `327c162df95c967d01dd34d815c6e01283f5b032` (`2,722` workflows, `388` repos, `13` orgs in `sparkrew_workflow_diversity_features.csv`). Zenodo (`10.5281/zenodo.23129390`) is not relied upon.
- **Reconciliation (`part_b_verified_v1`):**
  - Selected candidates: `100` (`part_b_selected_subset.csv`)
  - Fetched to `data/corpus/workflows/part_b_v1/`: `81` (`19` skipped due to `empty_or_status_404`) across `9` repos and `5` orgs (`Azure`: 14, `Tencent`: 8, `aws`: 20, `google`: 9, `microsoft`: 30)
  - Imported to DB (`part='B'`): `81` total = `78` valid unique + `3` invalid YAML/schema (`IDs 137, 141, 153`) + `0` duplicates; `30` `has_unresolved_local_refs` (`27` scanned, `3` invalid not scanned).

---

## 6. Licensing & Provenance Results
- **Dataset-level licence:** Unverified (`unverified_no_license_file`).
- **Repo-level checks (`15/388` = `3.87%`):** `12` verified permitted (`MIT`/`Apache-2.0`), `3` verified not permitted (`NOASSERTION`: `Tencent/ncnn`, `NVIDIA/cccl`, `NVIDIA/Megatron-LM`), `373/388` (`96.13%`) unverified/missing evidence.
- **Ingested 81 workflows:** `44` `MIT` (`54.3%`), `37` `Apache-2.0` (`45.7%`), `0` missing `commit_sha`/`source_repo`/`path`.
- **Exports:** Aggregate-only JSON/CSV (`§26.2` compliant); raw corpus files are not redistributed.

---

## 7. Deduplication & Workflow Validation
`parse_safe_yaml` enforces `512 KiB`, `64` alias/depth limits, no duplicate keys, and `True -> "on"`. `normalized_yaml_hash` hashes sorted canonical JSON. `3` invalid workflows flagged `invalid_yaml` / `schema_invalid`; `30` flagged `unresolved_local_refs`.

---

## 8. Eight-Scanner Implementation Audit
All `8` active slots (`zizmor 1.33.1`, `poutine 1.1.6`, `actionlint 1.7.12`, `semgrep 1.188.0`, `scharf 1.4.2` replacing `frizbee 0.1.12`, `gitleaks 8.30.1`, `scorecard 5.7.0`, `octoscan 0.1.7`) are pinned in `scanners.lock`, isolated with `--network=none`, `--cap-drop=ALL`, `--cpus=1.0`, `--memory=1g`, `--pids-limit=128`, `:ro` mounts, and 7-status classification (`status.py`). See `reports/part_b_scanner_execution_audit.md`.

---

## 9. Scanner Probe Compliance
All `9` probe inputs × `9` scanners (`81` JSON files) exist under `data/probes/results/`. `frizbee` panic (`SIGSEGV`, exit `2`) is documented.

---

## 10. Batch Execution Audit
File-shaped scanners batch by directory (`batch_size=25`); repo-shaped scanners force `eff_batch = 1` isolated mini-repos (`§25.4` gap). `enqueue_part_b_scan` embeds `created_at` in `manifest_hash` (`§23.4` gap), and execution reuse keys on `experiment_id` rather than `(file_hash, image_digest, config_hash)` (`§8.2` gap).

---

## 11. Actual Scanner Execution Completeness (Experiment `#7`)
`254` completed jobs, `624/624` canonical executions (`78 × 8`), `78` non-canonical `octoscan` failures superseded by retry, `876` native findings (`zizmor`: 393, `scorecard`: 156, `semgrep`: 141, `scharf`: 90, `poutine`: 64, `actionlint`: 32, `gitleaks`: 0, `octoscan`: 0).

---

## 12. Raw Output & Finding Normalisation
`206/206` raw evidence files under `data/runs/part_b/exp_7/<scanner>/<hash>.*` match SHA-256. Normalisation handles missing lines, 0-to-1 line indexing (`zizmor`), multiline spans, and `NULL` `mapped_class` for unknown rules. **Defect:** `normalise.py` / `runner.py` persist unredacted findings to PostgreSQL.

---

## 13. Part B Metrics Verification
`src/gamut/part_b/metrics.py` accurately computes coverage by class (against `truth/capability.yaml`), density per `100` completed workflows, workflow- and class-level Jaccard agreement, runtime quantiles (`min`, `p25`, `median`, `p75`, `p95`, `max`, `mean`), and reliability (`completed / attempted`). No recall or scanner rankings exist.

---

## 14. Human Finding-Label Sample Status
`180` items sampled (`seed=42`, `30` per scanner across `6` scanners with findings; `0` for `gitleaks`/`octoscan`), `815` deduplicated findings before sampling, `0` human labels (`finding_label=0`), `human_labels_present=false`, precision/CIs withheld (`null`). Missing: Cohen's kappa, R3 adjudication, per-class precision, completion lock, and UI submission.

---

## 15. Backend API Audit
`GET /corpus/overview`, `/corpus/workflows`, `/corpus/capabilities`, `/corpus/exports/{json,csv}`, `/finding-labels/summary` return `200`; `GET /metrics/corpus/*` and `/capability` return `404`; `GET /finding-labels/queue` lacks pagination. See `reports/part_b_backend_frontend_audit.md`.

---

## 16. Frontend Corpus Dashboard Audit
Live browser audit (`http://127.0.0.1:5173/`) passed with `0` console errors and `38/38` HTTP `200` responses; mandatory caption, pagination, filters, and context warnings work. Gaps: missing status/p95 columns, raw evidence links, ECharts plots, and finding-label submission/pagination UI.

---

## 17. Database Consistency & Traceability
`gamut` verified (`workflow` `part='B'`: `81`, `experiment=7`, `job=254`, canonical `execution=624`, `finding=876`, `finding_sample_item=180`, `finding_label=0`, `206/206` raw evidence SHA-256 matches).

---

## 18. Security & Ethics Audit
Workflows are treated as inert data; safe YAML limits enforced; containers run `--network=none`, `:ro`, non-privileged, CPU/memory/PID-limited; API binds `127.0.0.1`; aggregate-only exports enforced. **Gap:** DB `Finding` rows lack `redact_secrets` in `normalise.py`/`runner.py`.

---

## 19. Test Execution Results
`tests/test_phase5_part_b.py`: `6 passed, 0 failed` (`3.55s` on `gamut_test`); `tsc --noEmit && vite build`: `40` modules (`712ms`); live browser audit: `0` errors; Docker scanner tests not run; Playwright suite absent. See `reports/part_b_test_execution_report.md`.

---

## 20. Critical & High-Priority Defects
1. **GAP-PB-01 (High):** `373/388` repos unverified; `81/2,722` workflows scanned.
2. **GAP-PB-02 (High):** `§23.2` `/api/v1/metrics/corpus/*` and `/api/v1/capability` return `404`.
3. **GAP-PB-03 (High):** Unredacted `Finding` persistence to PostgreSQL in `normalise.py`/`runner.py`.
4. **GAP-PB-04 (High):** Missing human finding-label submission UI, kappa, R3 adjudication, per-class precision, and completion lock.

---

## 21. Features Not Implemented
- `§23.2` `/api/v1/metrics/corpus/{coverage,agreement,runtime,reliability}` and `/api/v1/capability` routes.
- `§27.2` finding-label kappa, R3 adjudication endpoint, per-class precision, completion lock, and UI submission form.
- `§18` Playwright browser test suite (`frontend/tests/`).

---

## 22. Features Implemented But Not Verified
- Live Docker container execution of `tests/test_phase1_probes.py` and `tests/test_phase3_real_scanners.py` during this read-only audit.

---

## 23. External Blockers & Open Verification Items
- `373/388` upstream GitHub repositories have not been licence-checked (`§9`, `§20.1`).
- Zenodo archive (`10.5281/zenodo.23129390`) licence remains unverified.
- Human reviewers have not labelled the `180`-item finding sample (`finding_label=0`).

---

## 24. Part B Acceptance Readiness
**PARTIALLY READY — DOCUMENTED GAPS** (see `reports/part_b_acceptance_readiness.md`).

---

## 25. Recommended Correction Order
1. Add `redact_secrets` to `normalise.py` / `runner.py` (`GAP-PB-03`).
2. Add `§23.2` API aliases (`/metrics/corpus/*`, `/capability`) and paginate `/finding-labels/queue` (`GAP-PB-02`, `GAP-PB-05`).
3. Implement `§27.2` finding-label submission UI, kappa, R3 adjudication, and per-class precision (`GAP-PB-04`).
4. Fix `batch.py` repo grouping (`§25.4`), `manifest_hash` idempotency (`§23.4`), and cross-experiment caching (`GAP-PB-06`), plus `CorpusPartBTab.tsx` status/`p95`/evidence links (`GAP-PB-07`).
5. Add Playwright tests (`GAP-PB-10`) and expand licence verification/scanning if authorized (`GAP-PB-01`).

---

## 26. Exact Next Steps Requiring User Approval
1. Authorize code corrections for `GAP-PB-02` through `GAP-PB-10`.
2. Decide whether to expand repo-level licence verification beyond the `15` checked repos (`81` workflows).
3. Authorize human finding-label review on the `180`-item sample.
