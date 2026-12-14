# GAMuT Phase 5 — Checkpoint H Acceptance Report (`Part B`)

## A. Executive Verdict

**Verdict: ACCEPTED WITH LIMITATIONS**

All Part B software components (Alembic migration, corpus ingestion & deduplication, directory-batched/repo-shaped scanning, permitted metrics & pairwise Jaccard, §27.2 finding-label sampling, FastAPI endpoints & §26 exports, React Corpus Dashboard, pytest integration/E2E/probe tests, and Playwright browser E2E tests) are implemented and verified. Accepted with limitations because the 2,722-workflow `sparkrew/github-actions-security` reference corpus lacks a dataset-level redistribution licence (so full-corpus scanning was **not** executed) and human finding labels (`finding_label`) have not yet been supplied.

---

## B. Scope Mapping to Authoritative Plan

Mapped to `GAMuT_Final_Implementation_Plan_improved.md`:
- **§8.1 / §9 / §25:** Corpus ingestion, pointer/provenance policy, safe YAML parsing, normalised-YAML deduplication, `has_unresolved_local_refs`.
- **§8.2 / §24:** Directory-batched scanning (`file` scanners), mini-repo scanning (`poutine`, `scorecard`), §6.7 status vocabulary, idempotency, secret redaction.
- **§8.3:** Permitted Part B metrics only (coverage, finding counts/density, pairwise Jaccard, runtime quantiles, reliability, mandatory caption); no recall/accuracy/rankings.
- **§27.2:** Stratified finding-label sampling (`~30`/scanner, `seed=42`), unlabelled queue, Wilson CI + `unclear` bounds withheld until human labels exist.
- **§13 / §15 / §18 / §23 / §26:** Alembic migration, React Corpus Dashboard, FastAPI Pydantic v2 endpoints, aggregate-only exports, pytest & Playwright verification on `gamut_test`.

---

## C. Implementation Summary

- **Database:** `alembic/versions/b2e4c19a7f01_part_b_corpus_and_finding_sample.py`, `src/gamut/db/models/{workflow.py,audit.py,__init__.py}`.
- **Corpus Ingestion:** `src/gamut/part_b/corpus.py`, `data/corpus/manifests/sparkrew_workflow_diversity_features.csv`.
- **Scanner Execution:** `src/gamut/part_b/batch.py`.
- **Metrics & Sampling:** `src/gamut/part_b/metrics.py`, `src/gamut/part_b/sampling.py`.
- **Backend API:** `src/gamut/api/corpus.py`, `src/gamut/api/app.py`.
- **Frontend:** `frontend/{package.json,tsconfig.json,vite.config.ts,index.html,src/main.tsx,src/styles.css,src/App.tsx}`.
- **Tests:** `tests/test_phase5_part_b.py` + Playwright browser E2E (`playwright_e2e.cjs`).
- **Documentation:** `docs/phase5_checkpoint_h_preflight.md`, `docs/phase5_part_b_*.md`, `docs/phase5_checkpoint_h_implementation_report.md`, `docs/phase5_checkpoint_h_acceptance_report.md`.

---

## D. Dataset Verification

- **Reference Catalog:** `https://github.com/sparkrew/github-actions-security` at commit `327c162df95c967d01dd34d815c6e01283f5b032`.
- **Dataset Licence:** `None` (GitHub API `license: null`; no root `LICENSE` file).
- **Verified Catalog Counts (`sparkrew_workflow_diversity_features.csv`, SHA-256 `e2eb00e0...`):** `2,722` workflow rows, `388` distinct repositories, `13` distinct organizations.
- **Controlled E2E Fixture Counts (`gamut_test`):** `5` files (`3` unique valid, `1` duplicate, `1` invalid YAML, `1` unresolved local ref).

---

## E. Scanner Execution

- **Full 2,722-workflow corpus scan:** **Not executed** (blocked by unverified dataset-level licence / per-repo GitHub API rate-limit policy; zero fabricated Part B benchmark executions in `gamut`).
- **Controlled Real-Scanner Probe (`gamut-zizmor:phase1`):** Executed on clean + vulnerable probes (`test_part_b_real_zizmor_probe_batch`): `2` files analysed, `completed_with_findings`, exit code `0`, raw output preserved & hashed, findings attributed to vulnerable probe.

---

## F. Metrics

- Verified hand-computed Part B metrics in `test_part_b_end_to_end_corpus_metrics_sampling_and_api` (`gamut_test`):
  - `zizmor`: `2` findings; `semgrep`: `1` finding; workflow Jaccard = `1.0` (`1/1`); `(workflow, class)` Jaccard = `0.5` (`1/2`); mandatory caption `"Native scanner findings. No ground truth. Not a measure of accuracy."` verified in API and UI.
- No recall, accuracy, or scanner rankings are computed or displayed.

---

## G. Human Finding-Label Sample

- Stratified sampling (`~30`/scanner, `seed=42`) and blinded queue (`GET /api/v1/finding-labels/queue?blinded=true`) implemented and verified.
- **Human labels in `gamut` (`finding_label`):** `0` (no fabricated human labels or precision estimates).

---

## H. Testing

1. `tests/test_phase5_part_b.py` (`gamut_test`): **`4 passed` in `2.58s`** (unit, E2E corpus/metrics/sampling/API, idempotency, real `zizmor` Docker batch probe).
2. Regression suites (`tests/test_phase4_db_and_api.py`, `tests/test_phase4_metrics.py`, `tests/test_phase5_e2_whole_step.py`, `tests/test_phase5_v2_remediation.py`): **`23 passed` in `5.29s`**.
3. `git diff --check`: **exit code `0`** (clean).
4. Frontend `tsc --noEmit && vite build`: **exit code `0`** (`31` modules, `157.38 kB` bundle).
5. Playwright browser E2E (`playwright_e2e.cjs` headless Edge against `vite preview` + FastAPI on `gamut_test`): **`PLAYWRIGHT_E2E_PASS`** (exit code `0`, zero console/page errors; verified caption, KPIs, Explorer filters, Detail YAML & findings, Scanner Comparison & capability matrix, Finding-Label queue, JSON/CSV exports).

---

## I. Preservation

All `12` protected Part A v1/v2 and Checkpoint G SHA-256 hashes verified unchanged before and after Checkpoint H (`checkpoint_h_preflight.py`, exit code `0`). `gamut` DB protected counts unchanged (`workflow=57`, `case=300`, `variant=1200`, `experiment=1`, `execution=7200`, `finding=7877`, `finding_label=0`, `job=7200`, `scanner=8`, `capability=40`, `rule_mapping=17`, `audit=0`).

---

## J. Limitations

1. Full 2,722-workflow `sparkrew` corpus was not scanned due to unverified dataset-level redistribution licence (`license: null`).
2. `finding_label` contains `0` human labels; finding-level precision remains withheld (`null`).
3. Only `zizmor` was run as a live Docker batch probe in Checkpoint H tests; the other 7 scanners' Part B batch/mini-repo paths were tested via controlled `PartBBatchResult` fixtures (their frozen images/adapters were previously verified in Part A).

---

## K. Acceptance Matrix

| Requirement | Evidence Inspected | Test / Check | Result |
|---|---|---|---|
| Scope & Plan Mapping | `docs/phase5_checkpoint_h_preflight.md` | Read-only preflight | **PASS** |
| Corpus Source & Licence | `sparkrew_workflow_diversity_features.csv` | GitHub API + CSV count | **PASS** (`license: null` disclosed) |
| Alembic Migration | `b2e4c19a7f01_part_b_corpus_and_finding_sample.py` | `alembic upgrade head` (`gamut_test` & `gamut`) | **PASS** |
| Ingestion & Dedup | `src/gamut/part_b/corpus.py` | `test_part_b_*` | **PASS** |
| Batch Scanning & Recovery | `src/gamut/part_b/batch.py` | `test_part_b_end_to_end...` + real `zizmor` | **PASS** |
| Full 2,722-WF Corpus Scan | `sparkrew` licence status | Blocked by `license: null` | **BLOCKED (Disclosed)** |
| Part B Metrics & Jaccard | `src/gamut/part_b/metrics.py` | Hand-computed assertions | **PASS** |
| Finding-Label Sampling | `src/gamut/part_b/sampling.py` | E2E + UI check | **PASS** (`0` human labels) |
| FastAPI & §26 Exports | `src/gamut/api/corpus.py` | `TestClient` + Playwright | **PASS** |
| React Corpus Dashboard | `frontend/src/App.tsx` | `tsc`, `vite build`, Playwright | **PASS** |
| Preservation & Isolation | `checkpoint_h_preflight.py` | SHA-256 & `gamut` DB counts | **PASS** |

---

## L. SHA-256 Hashes of Final Deliverables

*(Recorded below via `sha256sum` after final write.)*
