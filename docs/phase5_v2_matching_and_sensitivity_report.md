# GAMuT Phase 5 — v2 Matching & Tolerance Sensitivity Report (Checkpoint E)

**Experiment ID:** `3` (`part-a-benchmark-v2`)  
**Total `match` rows:** `8,350` across tolerances `overlap`, `lines_2`, `lines_5`, and `whole_step`.

| Tolerance | `correct_detection` | `missed` | `wrong_location` | `unsupported` | `spurious_on_twin` | Total Rows |
|---|---:|---:|---:|---:|---:|---:|
| `overlap` (primary) | 794 | 438 | 30 | 1,138 | 0 | 2,400 |
| `lines_2` | 817 | 439 | 6 | 1,138 | 0 | 2,400 |
| `lines_5` | 816 | 444 | 2 | 1,138 | 0 | 2,400 |
| `whole_step` (step-scoped only) | 3 | 9 | 0 | 1,138 | 0 | 1,150 |

- **Note on `whole_step`:** Per `§6.8` and `src/gamut/match/persistence.py`, `whole_step` is evaluated only where a valid enclosing YAML step boundary exists (`1,150` rows; non-step or cross-region operators such as `P1`–`P3`, `S2`, `U3`, `T1`–`T2` raise `StepBoundaryUnavailableError` rather than substituting an unavailable boundary).
- **Note on `lines_2` / `lines_5`:** As tolerance widens, `wrong_location` drops from `30` (`overlap`) -> `6` (`lines_2`) -> `2` (`lines_5`).

---

## Checkpoint E.2 Correction Addendum (`DISC-02` Resolution — 2026-12-15)

- **Reason for Addendum:** The table above reflects the initial **Checkpoint E** pre-remediation `whole_step` counts (`3` `correct_detection`, `9` `missed`, `0` `wrong_location`, `1,138` `unsupported`, `1,150` `whole_step` rows; `8,350` total `match` rows). Following **Checkpoint E.2** whole-step matching remediation (`Approach D`, `resolve_whole_step_range`), `whole_step` was re-evaluated on `Experiment #3` and accepted in `results/part_a_v2_metrics_e2.json` (`SHA-256 a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c`).
- **Files Changed:** `docs/phase5_v2_matching_and_sensitivity_report.md` (this traceable addendum; historical Checkpoint E values above preserved).
- **Accepted Checkpoint E.2 Values (Independently Verified Against `gamut` DB `match WHERE experiment_id = 3` and `results/part_a_v2_metrics_e2.json`):**
  - **Total `match` rows across all 4 tolerances:** **`9,284`** (`2,400` `overlap` + `2,400` `lines_2` + `2,400` `lines_5` + `2,084` `whole_step`).
  - **`whole_step` Breakdown (`2,084` rows; `316` cross-region/non-step cases excluded):**
    - `correct_detection`: **`615`** *(supersedes Checkpoint E `3`)*
    - `missed`: **`301`** *(supersedes Checkpoint E `9`)*
    - `wrong_location`: **`30`** *(supersedes Checkpoint E `0`)*
    - `related_non_matching`: **`0`**
    - `unsupported`: **`1,138`** *(unchanged)*
    - `spurious_on_twin`: **`0`** *(unchanged)*
  - *(Note: Earlier audit prompt text referenced `wrong_location = 301, related_non_matching = 30` as illustrative placeholders; direct DB and `part_a_v2_metrics_e2.json` verification confirms `missed = 301`, `wrong_location = 30`, and `related_non_matching = 0`.)*

---

## DEF-05 Historical Matching-Sensitivity Disclosure (`T1` Multi-Hunk Line Spans)

- **Historical Stored Baseline (Experiment `#3`, Preserved Unchanged):**
  - All `25/25` Experiment `#3` `T1` (`privileged_triggers`) cases were generated prior to the `DEF-05` fix using the legacy hunk-header `_changed_line_span` (`min..max` across all unified-diff hunks).
  - All `25` `T1` cases carry `line_end - line_start + 1 > 10`, with a maximum historical span of `49` lines.
  - Experiment `#3`'s `7,200` executions, findings, `match` rows, and published metrics (`results/part_a_v2_metrics_e2.json`) are **preserved unchanged** and remain reproducible.
- **Read-Only Sensitivity Simulation (Non-Destructive, In-Memory Only):**
  - A read-only in-memory simulation using the `DEF-05`-corrected tight single-hunk `_changed_line_span` (selecting only the `steps[i]` hunk) changed `105` mutant finding matches from `True` to `False` across `overlap`, `lines_2`, and `lines_5`.
  - Corresponding simulated `Match.outcome` shifts (`correct_detection` -> `wrong_location`):
    - `overlap`: `50` (`25` `zizmor`, `25` `scorecard`)
    - `lines_2`: `30` (`25` `zizmor`, `5` `scorecard`)
    - `lines_5`: `25` (`25` `zizmor`)
  - These `105` simulated deltas are **not** updates to historical records and do **not** replace published Experiment `#3` baseline results.
- **Technical Interpretation & Future Mutations:**
  - `T1` (`privileged_triggers`) mutates both the `on:` trigger (`pull_request` -> `pull_request_target`) and the `actions/checkout` `with: ref:` step. Both mutation regions are legitimately relevant to different scanners (`zizmor` reports on `on:`, while `scorecard` reports on `actions/checkout`).
  - `src/gamut/mutate/engine.py` (`_changed_line_span`) is corrected for future mutations so multi-hunk diffs do not span unrelated intervening lines, while historical Experiment `#3` results remain reproducible subject to this documented matching-sensitivity limitation.
