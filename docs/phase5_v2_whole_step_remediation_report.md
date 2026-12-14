# GAMuT Phase 5 — Checkpoint E.2: Whole-Step Matching Remediation Report (Approach D)

**Date:** 2026-12-11  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`  
**Investigation Reference:** `docs/phase5_v2_whole_step_root_cause_investigation.md`

---

## 1. Root Cause (Verified)

In `src/gamut/match/persistence.py`, `_case_ground_truth()` previously rejected `extract_step_range_from_yaml()` whenever `s_start > case.line_start or s_end < case.line_end`. Because `case.line_start..case.line_end` is computed from unified-diff hunk headers (`±3` context lines in `src/gamut/mutate/engine.py`), `934` valid step-scoped `(case, scanner)` comparisons were erroneously skipped via `StepBoundaryUnavailableError`. Additionally, `src/gamut/db/sql/triggers.sql:237` (`_gamut_finding_matches_case()`) requires `validation['step_range']` on `case` rows for SQL trigger consistency.

## 2. Exact Code & Database Changes

- **Code changes:**
  - `src/gamut/match/persistence.py`: added `_read_yaml_text()`, `_changed_opcodes_enclosed_by_step()`, and `resolve_whole_step_range()`, and updated `_case_ground_truth()` to use Approach D (rejecting non-step targets and cross-region `privileged_triggers` / `"on / "` targets, deriving exact changed mutant lines via `difflib.SequenceMatcher` opcodes, and accepting `extract_step_range_from_yaml()` iff every changed opcode is enclosed by `[step_start, step_end]`).
  - `tests/test_phase5_e2_whole_step.py`: added 6 focused regression tests covering replacement + diff-context spill, insertion, deletion, non-step & cross-region `T1`/`T2` rejection, disjoint same-step vs cross-step edits, and Python/SQL trigger consistency on `gamut_test`.
- **Database changes (`gamut`, `experiment_id = 3`):**
  - Updated `case.validation['step_range']` (preserving all other keys) for **`191`** valid step-scoped v2 cases (`109` non-step / cross-region cases left without `step_range`).
  - Recomputed ONLY missing `tolerance_used = 'whole_step'` `match` rows for `experiment_id = 3` (`+934` rows; `1,150 -> 2,084` `whole_step` rows).
  - Preserved `7,200` executions, `7,877` findings, all `data/runs/part_a_v2/` raw outputs, and all `overlap` (`2,400`), `lines_2` (`2,400`), and `lines_5` (`2,400`) `match` rows untouched.

## 3. Before / After Whole-Step Comparison Counts

| Metric / Outcome | Before E.2 | After E.2 | Delta |
|---|---:|---:|---:|
| Total possible `(case, scanner)` pairs | 2,400 | 2,400 | 0 |
| `unsupported` (`capability.level = 'no'`) | 1,138 | 1,138 | 0 |
| Evaluated `whole_step` rows | 12 | **946** | **+934** |
| — `correct_detection` | 3 | **615** | **+612** |
| — `missed` | 9 | **301** | **+292** |
| — `wrong_location` | 0 | **30** | **+30** |
| — `spurious_on_twin` | 0 | **0** | 0 |
| Unavailable (`StepBoundaryUnavailableError`, skipped) | 1,250 | **316** | **-934** |

## 4. Verification & Preservation

- `overlap`, `lines_2`, and `lines_5` `recall`, `twin_control`, `jaccard_overlap`, and `execution` metrics in `results/part_a_v2_metrics_e2.json` are **100% identical** to `results/part_a_v2_metrics.json`.
- Original `results/part_a_v2_metrics.json` (`ad0c372c...`), `results/part_a_v2_execution_summary.json` (`25878d06...`), and all protected v1 files remain untouched.
- **Remaining limitations:** `316` `(case, scanner)` comparisons remain legitimately unavailable for `whole_step` (`166` non-step targets + `150` cross-region `T1`/`T2` targets) and are excluded from `whole_step` recall denominators.
