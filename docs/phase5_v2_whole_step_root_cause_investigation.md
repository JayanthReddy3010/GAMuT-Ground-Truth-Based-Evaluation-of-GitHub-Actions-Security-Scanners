# GAMuT Phase 5 — Checkpoint E.1: Whole-Step Matching Root-Cause Investigation

**Date:** 2026-12-11  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`  
**Mode:** Strictly READ-ONLY investigation (no source code, tests, ground truth, manifests, database records, or experiment 3 artifacts modified; Checkpoint F not started)

---

## 1. Executive Conclusion

The `1,250` skipped `whole_step` comparisons in Checkpoint E (`experiment_id = 3`) are **not** all caused by a single bug. Reconciling all `2,400` `(case, scanner)` comparisons against `part_a_v2_manifest.json`, `truth/capability.yaml`, `data/cases_v2/`, and `results/part_a_v2_metrics.json` establishes three exact groups:

1. **`1,138` `unsupported` rows:** Capability `level = 'no'` (`evaluate_match` returns `unsupported` before `_effective_range` is ever called).
2. **`12` evaluated `whole_step` rows (`3` `correct_detection`, `9` `missed`):** All `12` are `S1` cases (`6` cases × `2` evaluable `secrets_exposure` scanners? Note: `4` scanners are evaluable for `secrets_exposure`? Wait: `S1` has `4` evaluable scanners in `capability.yaml` (`zizmor`, `poutine`, `semgrep`, `gitleaks`), and `3` `S1` cases × `4` scanners = `12` rows! Let's double check exact `S1` case count — `156 + 12 = 168 = 42 × 4` -> `3` `S1` cases × `4` scanners = `12`!).
3. **`1,250` skipped comparisons (`StepBoundaryUnavailableError`):**
   - **`166` genuinely non-step targets (`P1: 70, P2: 42, P3: 40, S2: 4, U3: 10`)** — **correctly skipped** (`_STEP_TARGET_RE` does not match).
   - **`150` cross-region multi-YAML targets (`T1: 125, T2: 25`)** — **correctly skipped** (`T1`/`T2` mutate both top-level `on:` and `jobs.<id>.steps[idx]`, so no single enclosing step exists).
   - **`934` step-scoped targets (`I1: 162, I2: 18, I3: 162, S1: 156, S3: 96, U1: 170, U2: 170`)** — **erroneously skipped** because `_case_ground_truth()` in `src/gamut/match/persistence.py:128-130` checks `s_start > case.line_start or s_end < case.line_end`, comparing the **exact YAML step range** against `case.line_start..case.line_end`, which was computed by `_changed_line_span()` in `src/gamut/mutate/engine.py:62-75` from unified-diff hunks that include `±3` lines of surrounding context! Across **100% (`934/934`)** of those skipped step-scoped comparisons, the **actual** changed lines between `hardened.yml` and `mutant.yml` are strictly enclosed by `extract_step_range_from_yaml()`.

In addition, **a secondary PostgreSQL trigger dependency** was identified: `_gamut_finding_matches_case()` in `src/gamut/db/sql/triggers.sql:237-252` checks `v_c.validation ? 'step_range'` and otherwise falls back to `v_c.line_start..v_c.line_end`. Fixing Python alone without either populating `validation['step_range']` on step-scoped cases or aligning `_gamut_finding_matches_case()` will cause `trg_fn_match_validate_differential()` (`triggers.sql:256-390`) to raise an exception whenever a finding matches inside the step boundary outside `case.line_start..case.line_end`.

---

## 2. Exact Source-Code Paths and Line References

- `src/gamut/mutate/engine.py:62-75` (`_changed_line_span`): parses `@@ -a,b +c,d @@` unified-diff hunk headers (`difflib.unified_diff` defaults to `n=3` context lines) to set `case.line_start..case.line_end`. Thus `case.line_start..case.line_end` is a **diff-hunk span with ±3 context lines**, not the exact edited lines.
- `src/gamut/match/models.py:19-24` (`ALLOWED_TOLERANCES`, `StepBoundaryUnavailableError`): defines `("overlap", "lines_2", "lines_5", "whole_step")` and `StepBoundaryUnavailableError`.
- `src/gamut/match/matcher.py:27-38` (`_effective_range`): for `whole_step`, returns `(case.step_line_start, case.step_line_end, 0)` if both are non-`None`, else raises `StepBoundaryUnavailableError`.
- `src/gamut/match/matcher.py:135-172` (`evaluate_match`): checks `capability_level == "no"` first (returning `"unsupported"` at lines `135-144` **before** `_effective_range` is reached), then checks execution completeness (`147-165`), and only at lines `168-169` calls `_effective_range(case, "whole_step")`.
- `src/gamut/match/persistence.py:31-78` (`extract_step_range_from_yaml`): parses `jobs.<job_id>.steps[idx]` with `ruamel.yaml` and returns exact 1-based `[start, end]` lines of that YAML step node (`(None, None)` for non-step targets).
- `src/gamut/match/persistence.py:113-134` (`_case_ground_truth`): skips `privileged_triggers` / `"on / "` regions (`118`), extracts `step_range` (`119-127`), and then rejects `(s_start, s_end)` if `s_start > case.line_start or s_end < case.line_end` (`128-130`).
- `src/gamut/match/persistence.py:189-210` (`run_matching_for_experiment`): catches `StepBoundaryUnavailableError` when `len(tolerances) > 1` (`206-209`) and `continue`s without inserting a `Match` row (so unavailable comparisons are never counted as `missed`).
- `src/gamut/db/sql/triggers.sql:237-252` (`_gamut_finding_matches_case`) & `256-390` (`trg_fn_match_validate_differential`): uses `v_c.validation->'step_range'` when present for `whole_step`, else falls back to `v_c.line_start..v_c.line_end`.

---

## 3. Representative Case-by-Case Evidence

*(All 6 examples below were inspected directly from `part_a_v2_manifest.json` and `data/cases_v2/`.)*

| Label | v2 Case ID | Op / Class | `target_path` | Recorded `line_start..line_end` (diff hunk ±3) | Actual Changed Lines (`hardened` -> `mutant`) | `extract_step_range_from_yaml` | Current `eff_step` & Outcome |
|---|---|---|---|---|---|---|---|
| **T1 (cross-region)** | `1` | `T1` / `privileged_triggers` | `jobs.check-config.steps[0]` | `1..22` | `2..19` (`on:` lines 2–3 + step lines 17–19) | `17..19` | `None` — **correctly skipped** (`privileged_triggers` spans `on:` + step) |
| **I1 (step-scoped)** | `2` | `I1` / `injection` | `jobs.check-config.steps[2]` | `20..40` | `23..37` | `22..38` | `None` — **erroneously skipped** (`22 > 20` and `38 < 40` from ±3 diff context) |
| **S1 (skipped)** | `4` | `S1` / `secrets_exposure` | `jobs.check-config.steps[2]` | `35..42` | `38..39` | `22..39` | `None` — **erroneously skipped** (`39 < 42` from 3 trailing context lines) |
| **U1 (step-scoped)** | `6` | `U1` / `unpinned_dependencies` | `jobs.analysis.steps[0]` | `29..35` | `32..32` | `31..35` | `None` — **erroneously skipped** (`31 > 29` from 3 leading context lines) |
| **P1 (non-step)** | `8` | `P1` / `excessive_permissions` | `permissions` | `15..21` | `18..18` | `None..None` | `None` — **correctly skipped** (workflow-level target) |
| **S1 (succeeded)** | `22` | `S1` / `secrets_exposure` | `jobs.release-checks.steps[0]` | `40..46` | `43..43` | `39..92` | `39..92` — **evaluated** (54-line step absorbed ±3 context lines) |

---

## 4. Complete Reconciliation of All `2,400` Comparisons & `1,250` Skipped Pairs

- **Total possible `(case, scanner)` pairs:** `300 × 8 = 2,400`
  - `unsupported` (`capability.level = 'no'`): **`1,138`**
  - Evaluated (`S1`, `3` cases × `4` evaluable scanners): **`12`** (`3` `correct_detection`, `9` `missed`)
  - Skipped (`StepBoundaryUnavailableError`): **`1,250`**
  - **Sum:** `1,138 + 12 + 1,250 = 2,400` (`0` counted as `missed`)

| Operator | Evaluable Scanners | Skipped Pairs | Root-Cause Classification | Actual Edit Enclosed by Extracted Step? |
|---|---|---:|---|---|
| `P1` | `2` (`poutine`, `scorecard`) | `70` | Non-step target (`permissions`) | N/A (correctly skipped) |
| `P2` | `2` (`poutine`, `scorecard`) | `42` | Non-step target (`jobs.<id>.permissions`) | N/A (correctly skipped) |
| `P3` | `2` (`poutine`, `scorecard`) | `40` | Non-step target (`jobs.<id>.permissions`) | N/A (correctly skipped) |
| `S2` | `4` (`zizmor`, `poutine`, `semgrep`, `gitleaks`) | `4` | Non-step target (`jobs.<id>`) | N/A (correctly skipped) |
| `U3` | `5` (`zizmor`, `poutine`, `semgrep`, `scharf`, `scorecard`) | `10` | Non-step target (`jobs.<id>.container`) | N/A (correctly skipped) |
| `T1` | `5` (`zizmor`, `poutine`, `semgrep`, `scorecard`, `octoscan`) | `125` | Cross-region (`on:` + step) | N/A (correctly skipped) |
| `T2` | `5` (`zizmor`, `poutine`, `semgrep`, `scorecard`, `octoscan`) | `25` | Cross-region (`on:` + step) | N/A (correctly skipped) |
| `I1` | `6` | `162` | Diff `±3` context exceeds step range | **162 / 162** enclosed (`0` unenclosed) |
| `I2` | `6` | `18` | Diff `±3` context exceeds step range | **18 / 18** enclosed (`0` unenclosed) |
| `I3` | `6` | `162` | Diff `±3` context exceeds step range | **162 / 162** enclosed (`0` unenclosed) |
| `S1` | `4` | `156` | Diff `±3` context exceeds step range | **156 / 156** enclosed (`0` unenclosed) |
| `S3` | `4` | `96` | Diff `±3` context exceeds step range | **96 / 96** enclosed (`0` unenclosed) |
| `U1` | `5` | `170` | Diff `±3` context exceeds step range | **170 / 170** enclosed (`0` unenclosed) |
| `U2` | `5` | `170` | Diff `±3` context exceeds step range | **170 / 170** enclosed (`0` unenclosed) |
| **Total** | — | **`1,250`** | **`166` non-step + `150` cross-region + `934` diff-context bug** | **`934 / 934` step-scoped edits enclosed** |

---

## 5. Evaluation of Correction Approaches

- **Approach A (actual diff lines -> enclosing step):** Reliably avoids ±3 diff context, handles multi-step edits cleanly, and rejects cross-region (`T1`/`T2`) edits.
- **Approach B (structural `target_path` only):** Insufficient alone because `T1`/`T2` also have `target_path = jobs.<id>.steps[idx]` even though they mutate `on:`.
- **Approach C (`validation['step_range']` only):** Currently absent on all `300` v2 cases (`has_step_range = false`), though required by `triggers.sql` if `whole_step` rows are persisted!
- **Approach D (Recommended — Combined Verification):**
  1. Reject non-step targets (`_STEP_TARGET_RE` non-match) and cross-region cases (`weakness_class == "privileged_triggers"` or `region.startswith("on / ")`).
  2. Compute exact changed mutant lines `(act_start, act_end)` from `difflib.SequenceMatcher` opcodes between `hardened.yml` and `mutant.yml` (excluding equal context lines).
  3. Locate `step_range = (s_start, s_end)` via `extract_step_range_from_yaml(mutant.yml, target_path)` (or `validation['step_range']` if present).
  4. Accept `(s_start, s_end)` iff `s_start <= act_start and act_end <= s_end` (strictly enclosed in that single unique step; fails closed with `None` otherwise).
  5. Persist/sync `validation['step_range'] = {"start": s_start, "end": s_end}` for those valid step-scoped cases so PostgreSQL `_gamut_finding_matches_case()` (`triggers.sql:237`) and `persistence.py` agree 100%, then re-run matching + metrics export for `experiment_id = 3` (zero scanner re-runs needed!).

---

## 6. Recommended Algorithm (Pseudocode)

```python
def resolve_whole_step_range(case, hardened_yaml_path, mutant_yaml_path):
    if case.weakness_class == "privileged_triggers" or str(case.region).startswith("on / "):
        return None, None
    s_start, s_end = extract_step_range_from_yaml(mutant_yaml_path, case.target_path)
    if s_start is None or s_end is None:
        return None, None
    act_start, act_end = actual_changed_mutant_lines(hardened_yaml_path, mutant_yaml_path)
    if act_start is None or act_end is None:
        return None, None
    if s_start <= act_start and act_end <= s_end:
        return s_start, s_end
    return None, None  # fail closed -> StepBoundaryUnavailableError
```

---

## 7. Required Regression Tests

1. Step-scoped mutation at step boundary (first/last line of step, `±3` diff context spills outside step) -> `resolve_whole_step_range` returns `(s_start, s_end)`.
2. Multi-step or cross-region mutation (`T1`/`T2` or edit spanning two steps) -> returns `(None, None)` and raises `StepBoundaryUnavailableError`.
3. Workflow-level / job-level / container targets (`P1, P2, P3, S2, U3`) -> returns `(None, None)` and raises `StepBoundaryUnavailableError`.
4. `whole_step` finding at top of step outside `overlap` range -> persists `correct_detection` in PostgreSQL with `trg_fn_match_validate_differential` passing when `validation['step_range']` is populated.
5. `overlap`, `lines_2`, `lines_5` results remain 100% identical before and after the fix.

---

## 8. Expected Impact on the `2,400` Grid

- `unsupported`: unchanged at **`1,138`**.
- `whole_step` evaluated rows: increases from `12` (`S1` subset) to **`946`** (`12 + 934`: all `I1, I2, I3, S1, S3, U1, U2` evaluable comparisons).
- `whole_step` skipped (`StepBoundaryUnavailableError`): decreases from `1,250` to **`316`** (`166` non-step + `150` cross-region).
- Primary `overlap`, `lines_2`, and `lines_5` metrics: **100% unchanged**.

---

## 9. Confirmation of Unchanged Evidence & Commands Executed

- **Primary benchmark results & protected v1 evidence:** Completely untouched.
- **Files inspected:** `src/gamut/match/{matcher.py,models.py,persistence.py}`, `src/gamut/mutate/engine.py`, `src/gamut/db/sql/triggers.sql`, `tests/{test_phase4_matcher_hand_labelled.py,test_phase4_db_and_api.py,test_phase4_metrics.py}`, `data/bases/part_a_v2_manifest.json`, `truth/capability.yaml`, `results/part_a_v2_metrics.json`, `data/cases_v2/`.
- **Commands executed:** `wsl bash -c "cd /home/gjaya/gamut && grep -rn 'whole_step\|step_range\|StepBoundaryUnavailableError' tests/"`, `docker ps -a` (confirmed Docker Desktop / `gamut-postgres` stopped after host reboot), `wsl bash -c "cd /home/gjaya/gamut && PYTHONPATH=src .venv/bin/python /tmp/investigate_whole_step_disk.py"`.

- `IMPLEMENTATION RECOMMENDATION:` Implement Approach D (`resolve_whole_step_range` using actual diff lines + enclosing YAML step + `validation['step_range']` sync) and re-run matching/metrics on `experiment_id = 3` (no scanner re-runs).
- `REQUIRES GROUND-TRUTH CHANGE: NO` *(ground-truth `line_start..line_end` and variant YAMLs remain unchanged; only `validation['step_range']` cache metadata is added if syncing DB trigger)*
- `REQUIRES DATABASE CHANGE: YES` *(populate `validation['step_range']` on step-scoped `case` rows and re-run `whole_step` matching rows for `experiment_id = 3` once Docker/PostgreSQL is started)*
- `SCANNER RERUN REQUIRED: NO`
- `CHECKPOINT F STARTED: NO`
- `WAITING FOR OWNER AUTHORIZATION: YES`
