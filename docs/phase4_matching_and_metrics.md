# GAMuT Phase 4 — Matching Engine, Metrics, Intervals & Sensitivity Analysis

Phase 4 evaluates stored Phase 3 normalised findings against Phase 2 ground-truth records without re-running scanners.

## 1. Matching Engine (`src/gamut/match/`)
- **Primary rule (§6.8):** `Match(f, c)` holds iff `mapped_class == case.weakness_class`, normalised bundle-relative `file == case.expected_file`, and `[f.line_start, f.line_end]` overlaps `[c.line_start, c.line_end]` under the active tolerance.
- **Differential detection (§4, §6.8):** `correct_detection` requires a matching finding on the mutant and **no** matching finding on either the hardened base or the safe twin.
- **Seven allowed outcomes (`ALLOWED_MATCH_OUTCOMES`):**
  1. `unsupported`: `capability.level` is `'no'`/`None` or any variant execution status is `unsupported`.
  2. `failed_or_timed_out`: any variant execution is missing (`None`) or has status in `{'failed', 'timed_out', 'incomplete', 'skipped'}`.
  3. `missed` (baseline conflict): hardened base has a matching finding (`reason="baseline_conflict_hardened_match"`, `hardened_matching_finding_id` recorded).
  4. `spurious_on_twin`: hardened base is clean and twin has a matching finding (`twin_matching_finding_id` recorded).
  5. `correct_detection`: hardened & twin are clean and mutant has a matching finding.
  6. `wrong_location`: mutant has a finding matching `class` and `expected_file` outside the active tolerance.
  7. `related_non_matching`: mutant has a finding matching `class` in a different bundle file.
  8. `missed`: evaluable mutant has no qualifying finding.
- **Four tolerances:** `overlap` (primary, `pad=0`), `lines_2` (`±2`), `lines_5` (`±5`), and `whole_step` (uses `case.validation["step_range"]` or parsed YAML step boundaries via `extract_step_range_from_yaml`; raises `StepBoundaryUnavailableError` and is skipped in multi-tolerance persistence rather than silently substituting `line_start..line_end` when unavailable).
- **Idempotency:** `run_matching_for_experiment()` filters `Case.review_status == 'accepted'` and persists at most one `Match` row per `(experiment_id, case_id, scanner_id, tolerance_used)`.

## 2. Evaluation Metrics (`src/gamut/metrics/`)
- **Class-specific Recall:** `TP / (TP + FN)` over evaluable, eligible cases (`capability.level IN {'yes', 'partial'}`). Excludes `unsupported` and `failed_or_timed_out` from the denominator and reports their counts separately.
- **Wilson 95% Score Interval (`intervals.py`):** Exact §6.9 formula (`z = 1.96`), returning `None` bounds when `n == 0`.
- **Cluster Bootstrap (`bootstrap.py`):** Resamples base-workflow clusters (`workflow_id`) with replacement and computes 95% percentile bounds. Implementation defaults: `replicates = 1000`, `seed = 42` (configurable).
- **Twin-Control Pass & Spurious Delta (`controls.py`):** Rate of evaluable twins clean for the seeded class/region; spurious delta compares deduplicated finding keys `(rule_id, mapped_class, file, line_start, line_end)` between twin and hardened base.
- **Pairwise Jaccard Overlap (`overlap.py`):** `|D_A ∩ D_B| / |D_A ∪ D_B|` over the shared evaluable case universe for `(weakness_class, tolerance)`.
- **Cohen's Kappa (`agreement.py`):** `kappa = (p_o - p_e) / (1 - p_e)` for two-reviewer agreement across `realistic`, `weakness_present`, and `twin_clean`, computed both with `unsure` and with `unsure` removed. (Real audit kappa awaits Phase 5 human review labels.)
- **Execution Success & Runtime (`execution.py`):** `completed / attempted` across all 7 §6.7 statuses, plus median and p95 runtime (ms) over completed runs.
- **Sensitivity Analysis (`sensitivity.py`):** Evaluates `overlap` (primary) alongside `lines_2`, `lines_5`, and `whole_step` without replacing the primary result.

## 3. API & CLI (`src/gamut/api/evaluation.py`, `src/gamut/cli.py`)
- `GET /api/v1/cases/{case_id}/evaluation?scanner_id=&tolerance=`
- `GET /api/v1/metrics/benchmark?class=&scanner_id=&tolerance=&replicates=&seed=` (strictly filters `Experiment.source == 'benchmark'`, `Workflow.part IN ('A', 'synthetic')`, `Case.review_status == 'accepted'`).
- CLI: `gamut match --experiment-id <id> --tolerance all` and `gamut metrics --tolerance overlap`.

## 4. Known Limitations & Deferred Work
- Real human audit labels (`audit` table) are not yet populated (Phase 5+), so `compute_cohens_kappa` is verified on controlled fixtures; real benchmark kappa is not yet available.
- No Part A 50–60 base benchmark, Part B corpus scan, dashboard, or AI features are implemented in Phase 4.
