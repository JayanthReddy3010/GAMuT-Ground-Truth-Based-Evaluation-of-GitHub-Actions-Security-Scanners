# GAMuT Phase 5 — Metrics Evaluability and Experiment Isolation

**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`  
**Manifest SHA-256:** `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926` (`data/bases/part_a_manifest.json`)  

## 1. Experiment Isolation Architecture

| Experiment | ID | Source | Scanner Scope | Case Scope | Canonical Executions | Exported Artifacts |
|---|---|---|---|---|---:|---|
| Baseline (`part-a-benchmark-v1`) | `1` | `benchmark` | All `8` pinned scanners | `312` manifest cases (`+28` historical `needs_review` excluded) | `7,488` manifest (`+120` historical preserved) | `results/part_a_metrics.json`, `results/part_a_execution_summary.json` |
| Path-Corrected (`part-a-benchmark-v2-pathfix`) | `2` | `benchmark` | `5` file-shaped scanners (`actionlint`, `gitleaks`, `octoscan`, `semgrep`, `zizmor`) | `312` manifest cases | `4,680` (`936 × 5`) | `results/part_a_metrics_corrected.json`, `results/part_a_execution_summary_corrected.json` |

### Why `7,488` vs `7,608` Occurred in Experiment 1
- An early `generate` pass persisted `28` extra cases (`672` jobs: `120` completed, `552` later marked `cancelled`) alongside the `312` authoritative manifest cases (`7,488` jobs).
- Those `28` cases were transitioned to `review_status = 'needs_review'` and excluded from all matching and metrics queries (`0` non-manifest `Match` rows).
- `7,488` is the authoritative manifest execution count (`312 × 3 × 8`); `7,608` (`7,488 + 120`) was the raw pre-filter count across all canonical rows in `experiment_id = 1`.

## 2. Implemented Code Fixes

1. **`src/gamut/metrics/service.py` (`compute_benchmark_metrics`):**
   - Validates `experiment_id` exists (`KeyError` -> HTTP `404`) and has `source == 'benchmark'` (`ValueError` -> HTTP `400`).
   - Filters `scanners` strictly to `Experiment.manifest['scanner_ids']`, eliminating `evaluable=true, 0/0 (N/A)` rows for unexecuted scanners (`poutine`, `scharf`, `scorecard` in Experiment 2).
   - Explicitly lists unexecuted scanners under `unexecuted_scanners` with `status: "not_run"`.
   - Filters `exec_stmt` by `Case.review_status == "accepted"` and `Experiment.manifest['case_ids']`, guaranteeing `execution.attempted = 7,488` for Experiment 1 and `4,680` for Experiment 2.
2. **`src/gamut/api/evaluation.py` (`GET /api/v1/metrics/benchmark`):**
   - Added optional `experiment_id: int | None = Query(default=None, ge=1)`.
   - When omitted and multiple `source='benchmark'` experiments exist, returns HTTP `400` (`ambiguous_benchmark_experiment`) instead of silently aggregating Experiment 1 and Experiment 2.
