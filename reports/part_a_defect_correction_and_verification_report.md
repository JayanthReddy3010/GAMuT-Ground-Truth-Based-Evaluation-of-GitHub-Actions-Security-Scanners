# GAMuT — Part A Defect Correction and Verification Report

**Project:** GAMuT  
**Scope:** Part A — Controlled Ground-Truth Evaluation (`DEF-01` through `DEF-09`)  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (SHA-256 `67933AA8F828318A718F67E1C2E9EAF14FF94EA4A54A7FAB3A2680BAF7007590`)  
**Audit Baseline:** `reports/part_a_comprehensive_implementation_audit.md`

---

## A. Executive Summary

All nine Part A implementation defects (`DEF-01` through `DEF-09`) identified in `reports/part_a_comprehensive_implementation_audit.md` have been remediated in source code and verified against `gamut_test`, unit tests, Ruff, TypeScript/Vite build, and live read-only API endpoints (`127.0.0.1:8000`), while leaving the main `gamut` database, Experiment `#3` (`7,200` executions), and all protected ground-truth/manifest/metrics files completely untouched.

- **Non-Docker Backend Test Suite (`gamut_test`):** `147 passed, 2 deselected, 2 warnings` in `71.77s` (`tests/test_phase1_probes.py` and `tests/test_phase3_real_scanners.py` excluded, `-k 'not docker'`).
- **Ruff (`ruff check`):** `All checks passed!` across all modified Python files (with `--ignore E501` on `src/gamut/part_a/v2_validate.py` for pre-existing long report-string literals).
- **Frontend Build (`npx tsc --noEmit && npm run build`):** Passed (`✓ 40 modules transformed`, `✓ built in 660ms`).
- **Protected Artifacts & `gamut` DB Integrity:** `5/5` protected SHA-256 hashes matched; `gamut` row counts verified unchanged via read-only queries.

---

## B. Authoritative Plan & Preservation Compliance

1. **No writes to `gamut`:** All DB-modifying tests ran exclusively against `gamut_test` after verifying `SELECT current_database() == 'gamut_test'`.
2. **No scanner or benchmark re-execution:** Experiment `#3` (`300 × 3 × 8 = 7,200` executions) was not rerun; no workers or Docker scanners were started; `Experiments #5, #6, #8, #9` and Part B were untouched.
3. **Protected files untouched:** `scanners.lock`, `truth/capability.yaml`, `truth/rule_mappings/*.yaml`, `data/bases/part_a_manifest.json`, `data/bases/part_a_v2_manifest.json`, and `results/part_a_v2_metrics_e2.json` retain their exact SHA-256 digests.
4. **Methodological Deviation (Preserved Verbatim):**
   > Phase 5 used an AI-assisted technical review process with single-author human examination and adjudication because independent human reviewers were unavailable. This is a documented deviation from the original two-independent-human-reviewer protocol. Human inter-reviewer agreement and Cohen's kappa were not established. AI reviews were advisory and were not treated as independent human ground-truth labels.

---

## C. Defect-by-Defect Remediation Summary

### DEF-01 — SQL Differential Matching Trigger Parity (`src/gamut/db/sql/triggers.sql`)
- **Root Cause:** `_gamut_finding_matches_case` and `trg_fn_match_validate_differential` lacked `normalise_match_path` parity (stripping `/work/`, `./`, `\`, leading `/`), fell back to `line_start..line_end` for `whole_step` when `validation.step_range` was absent, and omitted `'skipped'` from `failed_or_timed_out`.
- **Fix Implemented:**
  - Added `_gamut_normalise_match_path(p_path TEXT)` implementing `normalise_match_path` semantics.
  - Updated `_gamut_finding_matches_case` to use `_gamut_normalise_match_path`, require `line_start >= 1 AND line_end >= line_start`, and return `FALSE` for `whole_step` when `validation.step_range` is missing.
  - Updated `trg_fn_match_validate_differential` to include `'skipped'` in `failed_or_timed_out`, reject evaluable `whole_step` without `validation.step_range`, and use `_gamut_normalise_match_path` for `wrong_location` and `related_non_matching`.
- **Verification:** `tests/test_phase4_db_and_api.py::test_sql_trigger_parity_with_python_matcher` passed on `gamut_test`.
- **Note on Live `gamut` Deployment:** Because `gamut` is strictly read-only during this task, the updated trigger functions in `src/gamut/db/sql/triggers.sql` have **not** been applied to `gamut` (see Section J).

### DEF-02 — Raw Evidence Metadata Secret Redaction (`src/gamut/runs/evidence.py`)
- **Root Cause:** `store_raw_evidence` redacted `stdout`, `stderr`, and `machine_output`, but wrote `meta` (`argv`, `env`, `error`) to `metadata.json` unredacted.
- **Fix Implemented:** Added `_redact_value(value)` applying `redact_secrets` recursively across strings, lists/tuples, and dicts in `meta` before `json.dumps(...)`, without altering `raw_output_hash` computation.
- **Verification:** `tests/test_phase3_adapters_and_normalise.py::test_raw_evidence_metadata_redacts_argv_env_and_error` passed.

### DEF-03 — Frontend Bootstrap Replicates Alignment (`BenchmarkPartATab.tsx`, `ScannersTab.tsx`)
- **Root Cause:** Both tabs requested `replicates=200` instead of the authoritative default `replicates=1000` (`DEFAULT_BOOTSTRAP_REPLICATES = 1000`, `GuideTab.tsx` `B=1,000, seed=42`).
- **Fix Implemented:** Updated `/api/v1/metrics/benchmark?...&replicates=200` to `replicates=1000` in both `BenchmarkPartATab.tsx` and `ScannersTab.tsx`.
- **Verification:** `tsc --noEmit && npm run build` passed; live `GET /api/v1/metrics/benchmark?tolerance=overlap&replicates=1000` returned HTTP `200`.

### DEF-04 — Part A / Part B Separation & Null Recall Display (`ScannersTab.tsx`, `AuditQualityTab.tsx`, `V1VsV2Tab.tsx`)
- **Root Cause:** `ScannersTab.tsx` fetched `/api/v1/corpus/overview` and rendered a Part B section (`scanners-part-b-section`), plotted `null` recall as `0%`, and `AuditQualityTab.tsx` / `V1VsV2Tab.tsx` contained hardcoded fallback counts.
- **Fix Implemented:**
  - Removed `/api/v1/corpus/overview` fetch and `scanners-part-b-section` from `ScannersTab.tsx`.
  - Rendered `N/A (not evaluable)` in the `ScannersTab.tsx` recall dot plot when `r.recall === null || r.recall === undefined` instead of plotting `0%`.
  - Replaced hardcoded fallback numbers in `AuditQualityTab.tsx` and `V1VsV2Tab.tsx` with `"—"` or dynamic counts from API payloads.
- **Verification:** `tsc --noEmit && npm run build` passed.

### DEF-05 — Multi-Hunk Diff Line Span Inflation (`src/gamut/mutate/engine.py`)
- **Root Cause:** `_changed_line_span` parsed unified-diff hunk headers (`@@ -a,b +c,d @@`) and took `min(starts)..max(ends)` across all hunks, including 3-line diff context and spanning unrelated lines between disjoint hunks (e.g., `T1`).
- **Fix Implemented:** Updated `_changed_line_span` to collect actual `+` changed lines (or deletion points for pure deletions) per hunk and select the hunk(s) overlapping or closest to `[fallback_start, fallback_end]`. Existing Experiment `#3` variants were **not** regenerated.
- **Read-Only Impact Quantification on Experiment `#3` (`gamut`):** Querying `public."case"` for Experiment `#3` showed `25` `T1` cases, `25/25` with `line_end - line_start + 1 > 10` (`max_span = 49`).
- **Verification:** `tests/test_phase2_mutation_engine.py::test_changed_line_span_handles_single_multi_adjacent_noop_and_boundary` passed (covering single-hunk, 2-hunk, 3-hunk, adjacent, no-op, and boundary deletion).

### DEF-06 — Hardening & Mutation Edge-Case Gaps (`harden/transforms.py`, `mutate/registry.py`, `mutate/transforms.py`)
- **Root Cause & Fixes:**
  - `src/gamut/harden/transforms.py`: Added `DISPATCH_INPUT_PREFIXES` check to `injection` hardening (`I2`), and scrubbed `SYNTHETIC_TOKEN_RE` from `doc.env` and `job.env` in addition to `step.env` (`S1`).
  - `src/gamut/mutate/registry.py` & `transforms.py`: Added list-form `on:` support (`[pull_request]`, `[issue_comment]`) for `T1`/`T2`, merged `with["ref"]` into existing `with:` mapping instead of overwriting keys (e.g., `fetch-depth: 0`), and added `dict` `container` (`container.image`) support for `U3`.
- **Verification:** `tests/test_phase2_mutation_engine.py::test_def06_harden_and_mutate_edge_cases` passed.

### DEF-07 — Validation Predicates Tightening (`src/gamut/validate/predicates.py`)
- **Root Cause:** `_is_context_valid_for_triggers` returned `True` for unrecognized expressions, and `_eval_secrets` (`S3`) checked `"echo " in run_text` anywhere in the step rather than on the same line or heredoc as `${{ secrets.* }}`.
- **Fix Implemented:**
  - `_is_context_valid_for_triggers` now fails closed (`return False`) for unrecognized expressions.
  - `_eval_secrets` (`S3`) now checks line-by-line (ignoring comments) for both a `secrets.` expression and an exposure sink (`echo`/`printf`/`GITHUB_ENV`/`GITHUB_OUTPUT`), or a heredoc writing to `GITHUB_ENV`/`GITHUB_OUTPUT` containing `secrets.`.
- **Verification:** `tests/test_phase2_mutation_engine.py::test_def07_s3_same_line_heredoc_and_context_trigger_validation` passed.

### DEF-08 — Provenance `on:` Normalization & License Allowlist Alignment (`provenance.py`, `v2_validate.py`)
- **Root Cause:** `_canonicalize` converted YAML 1.1 boolean key `True` (`on:`) to `"True"` instead of `"on"`, and `v2_validate.py` checked `("MIT", "Apache-2.0")` while `provenance.py` defined `ALLOWED_SPDX_LICENSES = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause"}`.
- **Fix Implemented:**
  - `src/gamut/part_a/provenance.py`: Normalized boolean `True` dict keys to `"on"` in `_canonicalize`.
  - `src/gamut/part_a/v2_validate.py`: Imported and checked `ALLOWED_SPDX_LICENSES` from `gamut.part_a.provenance`.
- **Verification:** `tests/test_phase5_v2_remediation.py::test_def08_provenance_on_key_and_license_allowlist_alignment` passed.

### DEF-09 — Silent Error Swallowing in `ScannersTab.tsx`
- **Root Cause:** `ScannersTab.tsx` ignored non-OK `/api/v1/part-a/scanner-execution-stats` responses and swallowed `/api/v1/part-a/disagreements` fetch errors with `.catch(() => {})`.
- **Fix Implemented:** Surfacing HTTP errors for `scanner-execution-stats` in the main error banner and `disagreements` errors via `disError` (`<div className="error-box">`).
- **Verification:** `tsc --noEmit && npm run build` passed.

---

## D. Files Modified

| File | Defect(s) | Summary of Change |
|---|---|---|
| `src/gamut/db/sql/triggers.sql` | DEF-01 | Path normalization, `whole_step` `step_range` guard, `'skipped'` status |
| `src/gamut/runs/evidence.py` | DEF-02 | Recursive `_redact_value` on `metadata.json` |
| `src/gamut/mutate/engine.py` | DEF-05 | Tight per-hunk `_changed_line_span` |
| `src/gamut/harden/transforms.py` | DEF-06 | `I2` dispatch-input check; `S1` `doc.env` & `job.env` scrubbing |
| `src/gamut/mutate/registry.py` | DEF-06 | `T1`/`T2` list `on:` discovery; `U3` dict `container.image` discovery |
| `src/gamut/mutate/transforms.py` | DEF-06 | `T1` list `on:`, `T1`/`T2` `with:` merge, `U3` dict `container` |
| `src/gamut/validate/predicates.py` | DEF-07 | Fail-closed `_is_context_valid_for_triggers`; `S3` same-line/heredoc check |
| `src/gamut/part_a/provenance.py` | DEF-08 | Normalize YAML `True` key to `"on"` |
| `src/gamut/part_a/v2_validate.py` | DEF-08 | Align license check to `ALLOWED_SPDX_LICENSES` |
| `frontend/src/components/BenchmarkPartATab.tsx` | DEF-03 | `replicates=1000` |
| `frontend/src/components/ScannersTab.tsx` | DEF-03, DEF-04, DEF-09 | `replicates=1000`, remove Part B section, `N/A` null recall, error surfacing |
| `frontend/src/components/AuditQualityTab.tsx` | DEF-04 | Remove hardcoded numeric fallbacks |
| `frontend/src/components/V1VsV2Tab.tsx` | DEF-04 | Remove hardcoded case/scanner counts |
| `tests/test_phase4_db_and_api.py` | DEF-01 | Added `test_sql_trigger_parity_with_python_matcher` |
| `tests/test_phase2_mutation_engine.py` | DEF-05, DEF-06, DEF-07 | Added `_changed_line_span`, `def06`, and `def07` tests |
| `tests/test_phase3_adapters_and_normalise.py` | DEF-02 | Added `test_raw_evidence_metadata_redacts_argv_env_and_error` |
| `tests/test_phase5_v2_remediation.py` | DEF-08 | Added `test_def08_provenance_on_key_and_license_allowlist_alignment` |

---

## E. Test & Lint Results

1. **Full Non-Docker Pytest Suite (`gamut_test`):**
   - Command: `.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k 'not docker' -q`
   - Result: `147 passed, 2 deselected, 2 warnings in 71.77s` (exit code `0`).
2. **Ruff Check:**
   - Command: `.venv/bin/ruff check src/gamut/mutate/engine.py src/gamut/harden/transforms.py src/gamut/mutate/registry.py src/gamut/mutate/transforms.py src/gamut/validate/predicates.py src/gamut/runs/evidence.py src/gamut/part_a/provenance.py tests/test_phase2_mutation_engine.py tests/test_phase3_adapters_and_normalise.py tests/test_phase4_db_and_api.py tests/test_phase5_v2_remediation.py && .venv/bin/ruff check --ignore E501 src/gamut/part_a/v2_validate.py`
   - Result: `All checks passed!` (exit code `0`).
3. **Git Whitespace Check:**
   - Command: `git diff --check`
   - Result: Exit code `0` (no whitespace errors).
4. **Frontend TypeScript & Build:**
   - Command: `cd frontend && npx tsc --noEmit && npm run build`
   - Result: `✓ 40 modules transformed`, `✓ built in 660ms` (exit code `0`).

---

## F. Live Read-Only API Verification (`127.0.0.1:8000`)

All six Part A read-only GET endpoints returned HTTP `200`:
- `GET /api/v1/metrics/benchmark?tolerance=overlap&replicates=1000` -> `200`
- `GET /api/v1/part-a/guide-summary` -> `200`
- `GET /api/v1/part-a/audit-quality` -> `200`
- `GET /api/v1/part-a/v1-vs-v2` -> `200`
- `GET /api/v1/part-a/scanner-execution-stats` -> `200`
- `GET /api/v1/part-a/disagreements?scanner_a=zizmor&scanner_b=semgrep&tolerance=overlap&page=1&page_size=5` -> `200`

---

## G. Protected Artifact & `gamut` Database Integrity

| Artifact | Expected SHA-256 | Status |
|---|---|---|
| `scanners.lock` | `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81` | **MATCH** |
| `truth/capability.yaml` | `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d` | **MATCH** |
| `data/bases/part_a_manifest.json` | `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926` | **MATCH** |
| `data/bases/part_a_v2_manifest.json` | `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b` | **MATCH** |
| `results/part_a_v2_metrics_e2.json` | `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c` | **MATCH** |

Read-only `gamut` row counts after all edits and tests:
`workflow=138`, `case=306`, `variant=1301`, `experiment=10`, `execution=7926`, `finding=8789`, `match=9284`.

---

## H. Deferred / Separate Deployment Items

1. **Live `gamut` Trigger Deployment (`DEF-01`):** `src/gamut/db/sql/triggers.sql` was updated and verified against `gamut_test`, but **not** applied to `gamut` because `gamut` is read-only under this task's constraints. Applying Section 6 of `triggers.sql` to `gamut` requires separate owner authorization.
2. **Existing Experiment `#3` `T1` Line Spans (`DEF-05`):** The `25` existing `T1` cases in Experiment `#3` retain their persisted `line_start..line_end` values (`span > 10`, `max_span = 49`) because regenerating `part_a_v2` variants or altering Experiment `#3` is out of scope and prohibited.
3. **Live Docker Scanner Tests:** `tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`, and Docker-marked tests (`2 deselected`) were not executed per the no-scanner-execution constraint.
