# GAMuT Phase 5 — Checkpoint E.2: Whole-Step Reconciliation Report

**Date:** 2026-12-11  
**Database:** `gamut` (`experiment_id = 3`, `part-a-benchmark-v2`)  
**Metrics Artifact:** `results/part_a_v2_metrics_e2.json`

---

## 1. Complete `2,400`-Comparison Grid Reconciliation

| Category | `(case, scanner)` Count | Share of `2,400` | Included in `whole_step` Miss Denominator? |
|---|---:|---:|---|
| **Capability `unsupported`** (`level = 'no'`) | 1,138 | 47.4% | No (`unsupported` outcome) |
| **Evaluated valid step-scoped** (`191` cases) | 946 | 39.4% | **Yes** (`615` `correct_detection`, `301` `missed`, `30` `wrong_location`, `0` `spurious_on_twin`) |
| **Unavailable: genuinely non-step** (`P1: 70, P2: 42, P3: 40, S2: 4, U3: 10`) | 166 | 6.9% | No (`StepBoundaryUnavailableError` skipped) |
| **Unavailable: cross-region `T1`/`T2`** (`T1: 125, T2: 25`) | 150 | 6.3% | No (`StepBoundaryUnavailableError` skipped) |
| **Other unavailable / ambiguous** | 0 | 0.0% | — |
| **Total** | **2,400** | **100.0%** | — |

## 2. Preservation & Consistency Confirmations

- Every one of the `946` evaluated `whole_step` comparisons uses actual `SequenceMatcher` diff lines enclosed by a validated YAML step (`validation['step_range']` synced across all `191` step-scoped cases).
- All `316` skipped comparisons are excluded from `missed` denominators.
- Original `7,200` canonical executions, `7,877` findings, `7,200` raw `result.json` hashes, and all `2,400` rows each of `overlap`, `lines_2`, and `lines_5` remain completely unchanged.
