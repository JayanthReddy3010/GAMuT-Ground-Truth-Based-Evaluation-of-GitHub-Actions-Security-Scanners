# GAMuT — Final Independent Part A Defect Remediation Audit

**Audit Type:** Strictly Read-Only Independent Verification Audit  
**Scope:** Part A Defect Corrections (`DEF-01` through `DEF-09`)  
**Sources Audited:**
- `reports/part_a_comprehensive_implementation_audit.md`
- `reports/part_a_defect_correction_and_verification_report.md`
- `GAMuT_Final_Implementation_Plan_improved.md` (SHA-256 `67933AA8F828318A718F67E1C2E9EAF14FF94EA4A54A7FAB3A2680BAF7007590`)

**Final Verdict:** **PASS WITH LIMITATIONS**

---

## 1. Executive Summary

Independent read-only inspection of the modified source files, regression tests, `gamut` and `gamut_test` PostgreSQL catalogs, and protected artifact SHA-256 hashes confirms that all nine defects (`DEF-01` through `DEF-09`) have been implemented in source code as reported, without modifying `gamut` data, live `gamut` triggers, Experiment `#3` records, or protected ground-truth/metrics files.

Three documented limitations prevent an unconditional `PASS`:
1. **Live `gamut` triggers remain un-updated (`DEF-01`):** `src/gamut/db/sql/triggers.sql` was tested on `gamut_test` only; `gamut` retains the pre-remediation trigger functions per read-only preservation rules.
2. **Historical Experiment `#3` `T1` line spans remain frozen (`DEF-05`):** All `25/25` `T1` cases in Experiment `#3` carry inflated multi-hunk `line_start..line_end` spans, which materially affect `zizmor` and `scorecard` `Match.outcome` classifications when compared against tight single-hunk spans (quantified in Section 4).
3. **Live Docker scanner execution unverified:** `tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`, and Docker-marked tests (`2 deselected` in the prior run) were excluded per the no-scanner-execution constraint.

---

## 2. DEF-01 through DEF-09 Verification Matrix

| ID | Severity | Audited Source & Test Files | Independent Verification Result | Notes / Limitations |
|---|---|---|---|---|
| **DEF-01** | HIGH | `src/gamut/db/sql/triggers.sql`, `tests/test_phase4_db_and_api.py::test_sql_trigger_parity_with_python_matcher` | **VERIFIED (Source & `gamut_test`)** | `_gamut_normalise_match_path`, `whole_step` `step_range` guard, and `'skipped'` in `failed_or_timed_out` verified in `triggers.sql` and `gamut_test` `pg_proc`. Live `gamut` `pg_proc` confirmed unchanged. |
| **DEF-02** | HIGH | `src/gamut/runs/evidence.py`, `tests/test_phase3_adapters_and_normalise.py::test_raw_evidence_metadata_redacts_argv_env_and_error` | **VERIFIED** | `_redact_value` recursively redacts `str`, `list`/`tuple`, and `dict` values (including nested `argv`, `env`, `error`) via `redact_secrets` before writing `metadata.json`; `raw_output_hash` unchanged. |
| **DEF-03** | MEDIUM | `frontend/src/components/BenchmarkPartATab.tsx`, `frontend/src/components/ScannersTab.tsx` | **VERIFIED** | Both components request `replicates=1000` (matching `DEFAULT_BOOTSTRAP_REPLICATES = 1000` and `GuideTab.tsx`). |
| **DEF-04** | MEDIUM | `frontend/src/components/ScannersTab.tsx`, `frontend/src/components/AuditQualityTab.tsx`, `frontend/src/components/V1VsV2Tab.tsx` | **VERIFIED** | Part B fetch (`/api/v1/corpus/overview`) and `scanners-part-b-section` removed from `ScannersTab.tsx`; `null` recall renders `N/A (not evaluable)` instead of `0%`; hardcoded numeric fallbacks removed from `AuditQualityTab.tsx` and `V1VsV2Tab.tsx`. |
| **DEF-05** | MEDIUM | `src/gamut/mutate/engine.py`, `tests/test_phase2_mutation_engine.py::test_changed_line_span_handles_single_multi_adjacent_noop_and_boundary` | **VERIFIED (Source) / HISTORICAL IMPACT QUANTIFIED** | `_changed_line_span` computes tight per-hunk changed lines and selects hunk(s) overlapping/closest to `[fallback_start, fallback_end]`. Historical Experiment `#3` `T1` impact quantified in Section 4. |
| **DEF-06** | MEDIUM | `src/gamut/harden/transforms.py`, `src/gamut/mutate/registry.py`, `src/gamut/mutate/transforms.py`, `tests/test_phase2_mutation_engine.py::test_def06_harden_and_mutate_edge_cases` | **VERIFIED** | `I2` dispatch-input check, `S1` `doc.env`/`job.env` scrubbing, `T1`/`T2` list-form `on:` & `with:` merge (preserving `fetch-depth: 0`), and `U3` dict `container.image` handling verified. |
| **DEF-07** | MEDIUM | `src/gamut/validate/predicates.py`, `tests/test_phase2_mutation_engine.py::test_def07_s3_same_line_heredoc_and_context_trigger_validation` | **VERIFIED** | `_is_context_valid_for_triggers` fails closed (`False`) on unknown expressions; `S3` `_eval_secrets` requires same-line or `GITHUB_ENV`/`GITHUB_OUTPUT` heredoc co-occurrence with `${{ secrets.* }}`. |
| **DEF-08** | LOW | `src/gamut/part_a/provenance.py`, `src/gamut/part_a/v2_validate.py`, `tests/test_phase5_v2_remediation.py::test_def08_provenance_on_key_and_license_allowlist_alignment` | **VERIFIED** | `_canonicalize` normalizes boolean `True` dict keys to `"on"`; `v2_validate.py` imports and checks `ALLOWED_SPDX_LICENSES`. |
| **DEF-09** | LOW | `frontend/src/components/ScannersTab.tsx` | **VERIFIED** | Non-OK `scanner-execution-stats` responses throw into `error`; `disagreements` HTTP/network failures populate `disError` (`<div className="error-box">`). |

---

## 3. Exact Files & Tests Inspected

- **Backend & SQL:** `src/gamut/db/sql/triggers.sql`, `src/gamut/runs/evidence.py`, `src/gamut/mutate/engine.py`, `src/gamut/harden/transforms.py`, `src/gamut/mutate/registry.py`, `src/gamut/mutate/transforms.py`, `src/gamut/validate/predicates.py`, `src/gamut/part_a/provenance.py`, `src/gamut/part_a/v2_validate.py`, `src/gamut/match/models.py`, `src/gamut/match/matcher.py`, `src/gamut/config.py`.
- **Frontend:** `frontend/src/components/BenchmarkPartATab.tsx`, `frontend/src/components/ScannersTab.tsx`, `frontend/src/components/AuditQualityTab.tsx`, `frontend/src/components/V1VsV2Tab.tsx`.
- **Tests:** `tests/test_phase2_mutation_engine.py`, `tests/test_phase3_adapters_and_normalise.py`, `tests/test_phase4_db_and_api.py`, `tests/test_phase5_v2_remediation.py`.
- **Note on Test Execution:** Per the strict audit restriction (`Do not write to either database`), `pytest` was **not** re-executed during this read-only audit; prior test results (`147 passed, 2 deselected` on `gamut_test`) are cited as reported in `part_a_defect_correction_and_verification_report.md`, while all source, test, catalog, and hash checks below were independently verified read-only.

---

## 4. DEF-05 Historical Impact Analysis (Experiment `#3` `T1` Cases)

A read-only simulation in memory against `gamut` Experiment `#3` canonical executions and findings (using `evaluate_match` across `overlap`, `lines_2`, and `lines_5`, without writing to any DB or modifying any case) established:

- **Affected Cases:** **25 / 25** Experiment `#3` `T1` cases have inflated historical `line_start..line_end` spans (all `25` have `span > 10`, `max_span = 49`) relative to the tight single-hunk `_changed_line_span` computed on their `hardened -> mutant` diffs.
- **Mutant Finding Match Deltas:** `105` finding-level match evaluations changed (`True -> False`) when switching from historical `c.line_start..c.line_end` to tight `steps[i]`-hunk spans.
- **Benchmark `Match.outcome` Deltas (25 cases × 8 scanners):**
  - **`overlap`:** `50` outcomes shift `correct_detection -> wrong_location` (`25` `zizmor`, `25` `scorecard`).
  - **`lines_2`:** `30` outcomes shift `correct_detection -> wrong_location` (`25` `zizmor`, `5` `scorecard`).
  - **`lines_5`:** `25` outcomes shift `correct_detection -> wrong_location` (`25` `zizmor`).
- **Root Technical Interpretation:**
  - `T1` (`privileged_triggers`) mutates two disjoint regions: `on: pull_request -> pull_request_target` (top of file) and `actions/checkout` `with: ref:` (step at bottom of file).
  - `zizmor` (`dangerous-triggers`) reports on the `on:` hunk, while `scorecard` (`Dangerous-Workflow`) reports on the `- uses: actions/checkout@...` line (1–3 lines above `with: ref:`).
  - Therefore, while the historical `min..max` span inflated `line_start..line_end` across unrelated intervening lines, narrowing `T1` to only the `with: ref:` hunk would misclassify legitimate `zizmor` `on:` detections as `wrong_location` under a single-range `Case.line_start..line_end` schema. Keeping Experiment `#3` historical records frozen and documenting this multi-hunk `T1` nuance is appropriate.

---

## 5. Plan Compliance & Methodological Deviation

- **Authoritative Plan Alignment (`GAMuT_Final_Implementation_Plan_improved.md`):**
  - `§5`, `§24`: Frozen scanner lock and capability matrix untouched.
  - `§6.2`–`§6.4`: Mutation, hardening, and independent validation defects (`DEF-05`–`DEF-07`) corrected without introducing `actionlint` into validity gating.
  - `§6.7`–`§6.9`: SQL trigger parity (`DEF-01`) and `replicates=1000` bootstrap alignment (`DEF-03`) implemented; no prohibited scanner rankings or composite scores introduced.
  - `§15`, `§23`: Part A/Part B separation restored in `ScannersTab.tsx`; `null` recall displayed as `N/A`; silent error swallowing removed (`DEF-04`, `DEF-09`).
- **Preserved Methodological Deviation (`§6.10`, `§27.1`):**
  > Phase 5 used an AI-assisted technical review process with single-author human examination and adjudication because independent human reviewers were unavailable. This is a documented deviation from the original two-independent-human-reviewer protocol. Human inter-reviewer agreement and Cohen's kappa were not established. AI reviews were advisory and were not treated as independent human ground-truth labels.

---

## 6. Database & Protected-Artifact Preservation

1. **Live `gamut` vs `gamut_test` Trigger Catalog (`pg_proc`):**
   - `gamut`: `_gamut_normalise_match_path` = **MISSING**; `_gamut_finding_matches_case` = `norm=False, skipped=False`; `trg_fn_match_validate_differential` = `norm=False, skipped=False`.
   - `gamut_test`: `_gamut_normalise_match_path` = **PRESENT**; `_gamut_finding_matches_case` = `norm=True`; `trg_fn_match_validate_differential` = `norm=True, skipped=True`.
2. **`gamut` Row Counts (Unchanged):**
   `workflow=138`, `case=306`, `variant=1301`, `experiment=10`, `execution=7926`, `finding=8789`, `match=9284`.
3. **Protected Artifact SHA-256 Checksums (`5/5` MATCH):**
   - `scanners.lock`: `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81` (**MATCH**)
   - `truth/capability.yaml`: `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d` (**MATCH**)
   - `data/bases/part_a_manifest.json`: `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926` (**MATCH**)
   - `data/bases/part_a_v2_manifest.json`: `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b` (**MATCH**)
   - `results/part_a_v2_metrics_e2.json`: `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c` (**MATCH**)

---

## 7. Final Verdict

**PASS WITH LIMITATIONS**

All nine Part A defects (`DEF-01`–`DEF-09`) are accurately remediated in source code, `gamut_test` holds the verified `DEF-01` trigger updates, and `gamut` plus all protected artifacts remain intact. Production deployment of `triggers.sql` to `gamut` remains pending separate owner authorization, historical Experiment `#3` `T1` spans remain frozen (impact quantified above), and live Docker scanner tests remain unexecuted.
