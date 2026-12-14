# GAMuT Phase 5 — Part B: Corpus Dashboard & API

## 1. Backend API (`src/gamut/api/corpus.py`, §23)

- `GET /api/v1/corpus/overview` — Corpus counts, per-scanner reliability, and caption.
- `GET /api/v1/corpus/workflows` — Server-side paginated explorer (`page`, `page_size`, `search`, `org`, `repo`, `trigger`, `min_jobs`, `max_jobs`, `weakness_class`, `licence`, `dataset_id`, `dedup_status`).
- `GET /api/v1/corpus/workflows/{workflow_id}` — Provenance, original YAML, execution statuses, and native findings (`native_finding_unverified`).
- `POST /api/v1/corpus/scans` (`202`) — Enqueues Part B scan jobs (never runs scanners in-process).
- `GET /api/v1/corpus/metrics` & `GET /api/v1/corpus/capabilities` — Permitted metrics and frozen capability matrix.
- `GET /api/v1/corpus/exports/json` & `GET /api/v1/corpus/exports/csv` — Section 26 compliant aggregate exports (no named repository finding lists).
- `POST /api/v1/finding-labels/sample`, `GET /api/v1/finding-labels/queue`, `POST /api/v1/finding-labels`, `GET /api/v1/finding-labels/summary`.

## 2. Frontend Corpus Dashboard (`frontend/`)

Built with React 18 + Vite + TypeScript (`frontend/src/App.tsx`):
- Persistent caption banner: `"Native scanner findings. No ground truth. Not a measure of accuracy."`
- Sub-tabs: **Corpus Overview**, **Workflow Explorer** (server-side pagination & filters), **Workflow Detail**, **Scanner Comparison** (Jaccard + capability matrix), **Finding-Label Sample** (blinded queue; precision withheld until human labels exist), and **Export JSON / CSV**.
