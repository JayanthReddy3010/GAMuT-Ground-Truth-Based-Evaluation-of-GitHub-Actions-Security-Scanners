# GAMuT — Dashboard Enhancements Implementation Report

**Status:** `PASS` (All 4 Authorized Enhancements Implemented & Verified)

---

## 1. Enhancement 1 — Audit & Data Quality Tab (`AuditQualityTab.tsx`, `GET /api/v1/part-a/audit-quality`)

- Displays **Mandatory Protocol Deviation Banner** (`data-testid="audit-deviation-banner"`) from `results/phase5_single_author_review_decisions.json`.
- Shows **v1 Dataset Status** (`312` accepted cases, manifest SHA-256 `9eef8358...`, disk artifacts preserved, DB history lost in earlier incident).
- Shows **v2 Dataset Status** (`300` accepted cases, `data-testid="aq-v2-accepted"`, `12` excluded cases with exact reasons, manifest SHA-256 `c0f6671e...`, live DB counts `57` workflows / `300` cases).
- Shows **Deterministic Validation Summary** (`results/phase5_v2_validation_report.json`), **AI Advisory Review Summary** (`results/phase5_v2_ai_review_summary.json`), and **Single-Author Human Review Summary** (`60/60`, `two_independent_human_reviewers_established: false`, `cohens_kappa_established: false`, `audit_table_rows: 0`).

## 2. Enhancement 2 — v1 vs v2 Comparison Tab (`V1VsV2Tab.tsx`, `GET /api/v1/part-a/v1-vs-v2`)

- Reads preserved disk JSON files read-only without modifying v1:
  - `results/part_a_metrics.json` (v1 baseline, `312` cases, `8` scanners)
  - `results/part_a_metrics_corrected.json` (v1 path-corrected, `312` cases, `5` file-shaped scanners)
  - `results/part_a_v2_metrics.json` (v2 Checkpoint E, `300` cases, `8` scanners)
  - `results/part_a_v2_metrics_e2.json` (v2 Checkpoint E.2, `300` cases, `8` scanners, `whole_step` fix)
- Extracts tolerance-scoped `recall` arrays from `metrics_by_tolerance[tolerance]` across all four tolerances (`overlap`, `lines_2`, `lines_5`, `whole_step`).
- Displays explicit comparability note (`data-testid="v1-v2-note"`) explaining dataset remediation and path/step-boundary differences without inventing statistical significance claims.

## 3. Enhancement 3 — Reproducibility Manifest Export (`GET /api/v1/part-a/reproducibility-manifest`)

- Added **Reproducibility Manifest** download button in `BenchmarkPartATab.tsx` (`part_a_reproducibility_manifest.json`).
- Returns benchmark experiment metadata (`id = 3`), pinned scanner image digests from PostgreSQL `scanner` table, SHA-256 hashes of manifests/capability/rule mappings, Alembic migration revision/file list (gracefully falling back to `alembic/versions/*.py` filenames when the restricted `gamut_app` role lacks `SELECT` on `alembic_version`), and explicit external dependency notice (Docker Engine, PostgreSQL 16, `part_a_v2` inputs, `uv.lock`).

## 4. Enhancement 4 — Scanner-Disagreement Explorer (`ScannersTab.tsx`, `GET /api/v1/part-a/disagreements`)

- Filters Part A `Match` rows where both selected scanners are evaluable (`outcome NOT IN ('unsupported', 'failed_or_timed_out')`) and their outcomes differ, with optional weakness-class filter and server-side pagination.
- Provides clickable `#finding_id` buttons opening `FindingModal` and **Open Case** buttons jumping directly to **Benchmark (Part A)** Level 3 inspection.
- Preserves no-ranking / no-combined-score rules and keeps Part A and Part B strictly separated.
