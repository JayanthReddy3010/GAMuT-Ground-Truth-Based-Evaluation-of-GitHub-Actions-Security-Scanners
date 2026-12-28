# GAMuT — Demo Guide & Live UI Rehearsal

**Date:** 2026-12-15
**URLs:** Frontend `http://127.0.0.1:5173` | Backend `http://127.0.0.1:8000` (`API Docs: /docs`)

---

## 1. Starting the Application

1. **PostgreSQL:** `docker compose up -d`
2. **Backend (includes supervised `WorkerManager` when `GAMUT_AUTO_WORKER=1`):**
   ```bash
   .venv/bin/uvicorn gamut.api.app:create_app --factory --host 127.0.0.1 --port 8000
   ```
3. **Frontend:**
   ```bash
   cd frontend && npm run dev -- --host 127.0.0.1 --port 5173
   ```

---

## 2. Seven-Area Walkthrough (Read-Only Demonstration Path)

1. **Guide (`GuideTab`):** Explains Parts A, B, and C, methodology disclaimers, and Light/Dark theme toggle (`theme-toggle-btn`) + collapsible left sidebar (`sidebar-collapse-btn`).
2. **Benchmark (Part A) (`BenchmarkPartATab`):** Displays `Experiment #3` (`300` accepted cases, `7,200` executions) across tolerances (`overlap`, `lines_2`, `lines_5`, `whole_step`), Wilson & cluster-bootstrap CIs (`replicates=1000`), JSON/CSV exports, and `YamlCompareViewer` diffs.
3. **Scanners (`ScannersTab`):** Compares all 8 pinned scanners (`scanners.lock`), capability matrix (`truth/capability.yaml`), and `N/A` handling for `null` recall (never plotted as `0%`).
4. **Dataset & Quality (`DatasetQualityTab`):** Presents `part_a_v2` 60-case audit sample quality and v1-vs-v2 remediation comparisons (with single-author + advisory AI disclosure).
5. **Corpus (Part B) (`CorpusPartBTab`):** Displays `"Native scanner findings. No ground truth. Not a measure of accuracy."`, `650` eligible workflows, per-workflow `has_unresolved_local_refs` warnings, `YamlSourceViewer`, and `FindingModal`.
6. **Lab & Uploads (`lab/OperatorMutationLabPage`, `lab/CustomFreeEditPage`, `lab/UploadWorkflowPage`):** Demonstrates live mutation preview, `11`-check independent validation, sandboxed YAML upload, and automatic background worker status (`GAMUT_AUTO_WORKER=1`). *(During read-only demo rehearsal, do not submit new mutations to live `gamut`.)*
7. **AI Insights (`AiInsightsTab`):** Demonstrates Part C advisory flows (`/filter`, `/narrative`, `/why-missed`, `/cluster`, `/rule-mapping`), clearly labelled advisory-only.

---

## 3. Read-Only Rehearsal Record

- **Verified:** See `reports/step9_phase10_finalization_report.md` for the executed Playwright + live read-only UI rehearsal against `http://127.0.0.1:5173` + `http://127.0.0.1:8000`.
