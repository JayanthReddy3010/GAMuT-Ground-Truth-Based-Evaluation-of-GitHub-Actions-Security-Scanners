# GAMuT Phase 5 — Implementation Completion Report

**Date:** 2026-12-07  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`  

## 1. Summary of Implemented & Corrected Phase 5 Work

- **Part A Dataset, Licensing & Provenance (`src/gamut/part_a/`):**
  - Pointer+fetch provenance (`provenance.py`), 20 synthetic gap-filling bases (`synthetic.py`), normalised-YAML hash deduplication & stratification (`selection.py`), idempotent ground-truth generation & validation (`pipeline.py`), and `scripts/run_part_a.py`.
  - Authoritative dataset: `57` bases (`37` MIT/Apache-2.0 real + `20` synthetic), `312` accepted cases, `936` target variants, `0` outside-manifest matches.
- **Worker & Workspace Fixes (`src/gamut/worker/runner.py`, `src/gamut/scanners/workspace.py`):**
  - Added sibling `bundle/` forwarding, `stop_event` graceful shutdown, `incomplete` lease-retry fix via `gamut_retry_execution`, and `.github/workflows/<filename>` path preservation for `input_shape='file'`.
- **Experiment & Metrics Isolation (`src/gamut/metrics/service.py`, `src/gamut/api/evaluation.py`, `src/gamut/match/persistence.py`, `src/gamut/part_a/benchmark.py`):**
  - Added `experiment_id` and `allowed_case_ids` / `case_ids` isolation, restricted `compute_benchmark_metrics` to `Experiment.manifest['scanner_ids']`, added `unexecuted_scanners` metadata, and prevented ambiguous multi-experiment aggregation in `GET /api/v1/metrics/benchmark`.
- **Human Audit Tooling (`src/gamut/audit/service.py`, `src/gamut/api/audit.py`, `docs/reviewer_guide.md`):**
  - Fixed-seed (`42`) 60-case stratified sample (`data/audit/part_a_audit_sample.json`), blinded randomized queues, append-only `R1`/`R2` submissions, `R3` append-only adjudication, and completion-locked Cohen's kappa.
