# GAMuT — Part B Test Execution Report

**Audit Mode:** Strictly Read-Only (Non-Destructive Tests Only)
**Test Database:** `gamut_test` (verified via `tests/conftest.py` isolation; `gamut` untouched)

---

## 1. Executed Checks & Exact Results

| Check | Command | Passed | Failed | Skipped / Deselected | Warnings | Duration | Target DB |
|---|---|---:|---:|---:|---:|---:|---|
| Part B Pytest Suite | `.venv/bin/pytest tests/test_phase5_part_b.py -v` | 6 | 0 | 0 | 2 | 3.55s | `gamut_test` |
| Frontend TypeScript + Vite Build | `cd frontend && npx tsc --noEmit && npm run build` | Build OK (`40` modules) | 0 | 0 | 0 | 712ms | N/A |
| Live Browser Read-Only Audit (`Corpus (Part B)`) | Live browser verification on `http://127.0.0.1:5173/` (`a5522ba3-...`) | 38 HTTP `200`, `0` console errors | 0 | 0 | 0 | — | `gamut` (read-only) |

### Tests Executed in `tests/test_phase5_part_b.py`
1. `test_part_b_metadata_extraction_and_secret_redaction` — **PASSED**
2. `test_part_b_split_findings_by_workflow` — **PASSED**
3. `test_part_b_end_to_end_corpus_metrics_sampling_and_api` — **PASSED**
4. `test_part_b_real_zizmor_probe_batch` — **PASSED**
5. `test_part_b_licence_verification_and_pinned_fetch` — **PASSED**
6. `test_part_b_scoped_queue_isolation` — **PASSED**

---

## 2. Tests Not Executed & Coverage Gaps

1. **Docker Scanner Suite (`tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`):** Intentionally **not** executed during this read-only audit per scanner-execution restrictions.
2. **Playwright End-to-End Browser Suite:** **Not implemented** (`frontend/tests/` does not exist on disk).
3. **Additional Uncovered Part B Edge Cases in Automated Tests:**
   - `§23.2` `/api/v1/metrics/corpus/*` and `/api/v1/capability` routes (currently `404`).
   - Finding-label inter-rater Cohen's kappa and R3 adjudication (not implemented).
   - Repo-grouped batching (`§25.4`) for `poutine`/`scorecard`/`scharf`.
   - `Finding` DB-row secret redaction in `normalise.py` / `runner.py`.
