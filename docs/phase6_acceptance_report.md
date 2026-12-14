# GAMuT — Phase 6: Acceptance Report (`Dashboard Core`)

## 1. Final Verdict: **ACCEPTED**

All Phase 6 deliverables (Guide, Part A 3-level master-detail Benchmark dashboard, Scanners comparison, backend APIs, TypeScript/Vite build, pytest integration tests on `gamut_test`, Playwright browser E2E tests against stored Experiment 3, and preservation checks) are implemented, verified, and passing.

---

## 2. Requirement-by-Requirement Plan Compliance

| Requirement (§15, §21, §23) | Evidence Inspected | Result |
|---|---|---|
| **Guide tab** (1-sentence story, Pick/Break/Scan/Match/Score, glossary, status legend, capability table, limitations, guided tour on stored experiment) | `frontend/src/components/GuideTab.tsx`, `/api/v1/part-a/guide-summary`, `phase6_guide.png` | **PASS** |
| **Part A Level 1** (paginated workflow list, search, filter by class/archetype/source) | `src/gamut/api/part_a.py`, `BenchmarkPartATab.tsx` | **PASS** |
| **Part A Level 2** (selected workflow cases with class/operator/status chips, no YAML) | `GET /api/v1/part-a/workflows/{id}/cases`, `test_phase6_dashboard_api.py` (`"yaml" not in text`) | **PASS** |
| **Part A Level 3** (on-demand `Diff`, `Ground truth`, `Validation`, `Scanners`, `How it was evaluated` tabs) | `GET /api/v1/part-a/cases/{id}/detail?tab=...`, Playwright loop over all 5 tabs | **PASS** |
| **Part A Summary & Exports** (recall + Wilson & cluster-bootstrap CIs, twin control, JSON/CSV exports) | `BenchmarkPartATab.tsx`, `/api/v1/part-a/exports/{json,csv}` | **PASS** |
| **Scanners Comparison** (capability heatmap, recall dot plot with CIs, twin control, Jaccard overlap, runtime & status, separated Part B with mandatory caption; no ranking/score) | `ScannersTab.tsx`, `phase6_scanners.png` | **PASS** |
| **Part B Preservation** (Corpus tab intact) | `CorpusPartBTab.tsx`, Playwright regression check | **PASS** |

---

## 3. Files Created and Modified

- Created: `src/gamut/api/part_a.py`, `frontend/src/components/{GuideTab,BenchmarkPartATab,ScannersTab,CorpusPartBTab}.tsx`, `tests/test_phase6_dashboard_api.py`, `docs/phase6_{preflight,implementation,acceptance}_report.md`.
- Modified: `src/gamut/api/app.py`, `frontend/src/App.tsx`, `frontend/src/styles.css`.

---

## 4. Test Commands & Exact Results

1. `timeout 30s .venv/bin/pytest tests/test_phase6_dashboard_api.py tests/test_phase5_part_b.py -v` (`gamut_test`) → **`5 passed` in `2.59s`** (exit code `0`).
2. `git diff --check` → **exit code `0`**.
3. `npm run build` (`tsc --noEmit && vite build`) → **exit code `0`** (`35` modules, `188.91 kB`).

---

## 5. Playwright Results

- `playwright_phase6_e2e.cjs` (headless Edge against `vite preview` + read-only FastAPI on `gamut` Experiment 3): **`PHASE6_PLAYWRIGHT_PASS`** (exit code `0`, `0` console/page errors).
- Verified Guide story & Guided Tour click (`Example: Inspect Stored Case #49`), Experiment ID `3` / `300` accepted cases, Level 1 → Level 2 → Level 3 all 5 tabs, Scanners capability heatmap & SVG recall dot plot with 95% CIs, separated Part B section with mandatory caption, and Corpus (Part B) tab regression.

---

## 6. Database Identity & Preservation Checks

- `tests/test_phase6_dashboard_api.py` verified `SELECT current_database() == 'gamut_test'`.
- Live `gamut` DB (`checkpoint_h_preflight.py`, exit code `0`): `workflow=57`, `case=300`, `variant=1200`, `experiment=1 (id=3)`, `execution=7200`, `finding=7877`, `finding_label=0`, `job=7200`, `scanner=8`, `capability=40`, `rule_mapping=17`, `audit=0`.

---

## 7. Protected Artifact SHA-256 Checks (Unchanged)

- `data/bases/part_a_manifest.json`: `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`
- `data/audit/part_a_audit_sample.json`: `1624f3ab545c497f4975ec4e0e338fb5a95d85f89f19e4daae273d6912a4f7bc`
- `data/bases/part_a_v2_manifest.json`: `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b`
- `data/audit/part_a_v2_audit_sample.json`: `8098e480bd05bdb4a8ee5deeb43bd88a2e4f962bae9c238d89f13b022fce13ad`
- `results/part_a_v2_metrics.json`: `ad0c372c04a71191a67618a490b13bca4b26f733d9ac77196d74fb8b9ea870d6`
- `results/part_a_v2_metrics_e2.json`: `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c`
- `results/part_a_v2_execution_summary.json`: `25878d06b8b4a70ca3de454eae3d533878373d821d2c918de2b9970b3bae2855`
- `scanners.lock`: `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81`
- `truth/capability.yaml`: `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d`
- `results/phase5_single_author_review_decisions.json`: `e3227c107c8b3749cff0089ac7ad5cb85a2fa0d068e404458121e804eb14f4d4`
- `docs/phase5_single_author_review_report.md`: `ecebdbe7c37cb816bdfa06b788eb46c6ade72f6afe3faa9866fd31fd31226437`
- `docs/phase5_checkpoint_g_acceptance_report.md`: `2e6a0e2220cc6733863f3e84b5f03a757ced384e54b717040c98698e5603745c`

---

## 8. Known Limitations

1. Phase 8 (Lab & uploads) and Phase 9 (AI Insights) are intentionally not started per Phase 6 scope.
2. Part B corpus data in `gamut` remains unpopulated (`0` corpus scans) per Checkpoint H's documented licence limitation.
