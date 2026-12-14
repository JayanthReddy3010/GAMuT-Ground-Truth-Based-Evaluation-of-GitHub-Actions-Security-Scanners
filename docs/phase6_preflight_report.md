# GAMuT Phase 6 — Read-Only Pre-Flight Report (`Dashboard Core`)

## 1. Scope & Authority

- **Sole Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (§6, §15, §18, §21, §22, §23).
- **Phase 6 Scope:** Dashboard Core only:
  1. **Guide** tab (one-sentence story, Pick/Break/Scan/Match/Score, glossary tooltips, execution status legend, frozen scanner capability table, limitations/threats to validity, guided tour on stored `experiment_id = 3`).
  2. **Benchmark (Part A)** tab (summary strip, per-class/per-scanner recall with intervals, twin control, JSON/CSV exports, and 3-level master-detail: Workflow list → Selected workflow cases [no YAML] → Selected case on-demand tabs `Diff | Ground truth | Validation | Scanners | How it was evaluated`).
  3. **Scanners** comparison tab (frozen capability heatmap, Part A recall dot plot with CIs, twin control, pairwise Jaccard overlap heatmap, runtime plot, execution status bars, and Part B corpus agreement — strictly separated, no ranking/combined score).
  4. **Playwright** end-to-end tests.
- **Preserved Scope:** Checkpoint H (Part B Corpus dashboard & API) preserved intact; Phase 8 (Lab/uploads) and Phase 9 (AI Insights) are excluded.

---

## 2. Existing Implementation Inventory

| Component | Status | Notes |
|---|---|---|
| `GET /api/v1/metrics/benchmark` | **Exists** | `src/gamut/api/evaluation.py` — returns `recall`, `twin_control`, `jaccard_overlap`, `sensitivity`, `execution` for `experiment_id = 3`. |
| `GET /api/v1/cases/{case_id}/evaluation` | **Exists** | `src/gamut/api/evaluation.py` — returns per-scanner `Match` + execution statuses for one case. |
| `GET /api/v1/experiments/{id}`, `/scanners` | **Exists** | `src/gamut/api/experiments.py`. |
| `GET /api/v1/corpus/*`, `/finding-labels/*` | **Exists** | `src/gamut/api/corpus.py` (Checkpoint H). |
| Part A Master-Detail API (`/api/v1/part-a/*`) | **Missing** | Needed for Level 1 paginated workflow list, Level 2 workflow cases (no YAML), Level 3 on-demand case tabs (`diff`, `ground_truth`, `validation`, `scanners`, `evaluation`), and Part A JSON/CSV exports. |
| `frontend/` (`Guide`, `Benchmark (Part A)`, `Scanners`) | **Missing** | Currently `frontend/src/App.tsx` implements `Corpus (Part B)` only; must integrate top-level tabs (`Guide`, `Benchmark (Part A)`, `Corpus (Part B)`, `Scanners`) while preserving Part B. |

---

## 3. Verified Database & Artifact State (`gamut`)

- **Database:** `gamut` (`workflow = 57`, `case = 300`, `variant = 1200`, `experiment = 1 [id=3]`, `execution = 7200`, `finding = 7877`, `match = 9284`, `scanner = 8`, `capability = 40`, `rule_mapping = 17`, `audit = 0`).
- **Smoke Check (`preflight_phase6.py`, exit code `0`):** `compute_benchmark_metrics(experiment_id=3, tolerance="overlap")` returned `40` recall entries, `40` twin_control entries, `140` Jaccard entries; `get_case_evaluation(case_id=275)` returned `8` scanner match rows.
- **No conflicts** with protected artifacts or Checkpoint H.

---

## 4. Implementation Sequence

1. Add `src/gamut/api/part_a.py` (Level 1–3 master-detail endpoints, guided-tour summary, Part A JSON/CSV exports) and register in `src/gamut/api/app.py`.
2. Extend `frontend/src/App.tsx` (and modularize cleanly into `GuideTab`, `BenchmarkPartATab`, `ScannersTab`, `CorpusPartBTab` or components) with top-level tabs, progressive disclosure, SVG/CSS charts (recall dot plot with CIs, capability heatmap, Jaccard heatmap, runtime distribution, execution status bars), and strict Part A / Part B separation.
3. Add backend API tests (`tests/test_phase6_dashboard_api.py` on `gamut_test`), TypeScript/Vite build checks, and Playwright E2E tests covering Guide, Part A 3-level drill-down, Scanners comparison, and Part B regression.
4. Run preservation & hash audit and write `docs/phase6_implementation_report.md` and `docs/phase6_acceptance_report.md`.
