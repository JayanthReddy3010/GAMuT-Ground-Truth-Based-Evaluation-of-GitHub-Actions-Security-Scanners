# GAMuT — Part A Final Acceptance Report

**Project:** GAMuT  
**Scope:** Part A — Controlled Ground-Truth Evaluation  
**Final Verdict:** **PART A IMPLEMENTATION: ACCEPTED WITH DOCUMENTED LIMITATIONS**

---

## 1. Executive Verdict

**PART A IMPLEMENTATION: ACCEPTED WITH DOCUMENTED LIMITATIONS**

This closeout records formal acceptance of the implemented Part A system following remediation of `DEF-01` through `DEF-09` and the strictly read-only independent remediation audit. Acceptance applies to the implemented Part A work and does **not** claim that every research-validity limitation has been eliminated:

- **Source-code remediation:** Accepted based on the independent audit (`reports/part_a_final_independent_remediation_audit.md`).
- **Historical Experiment `#3`:** Preserved unchanged, with material `DEF-05` matching-sensitivity disclosure.
- **Live database triggers (`gamut`):** Pending separate owner authorization (`gamut` triggers remain unchanged).
- **Docker scanner tests:** Not verified in this remediation cycle (`tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`, and Docker-marked tests were not executed).
- **Phase 5 human-review protocol:** Documented methodological deviation (single-author examination with advisory AI reviews; no independent human Cohen's kappa).
- **Part B:** Strictly excluded from Part A acceptance and tracked separately.

---

## 2. Scope & Authoritative Plan Reference

- **Sole Authoritative Implementation Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (SHA-256 `67933AA8F828318A718F67E1C2E9EAF14FF94EA4A54A7FAB3A2680BAF7007590`, preserved unchanged).
- **Supporting Audit & Remediation Evidence:**
  1. `reports/part_a_comprehensive_implementation_audit.md` — original Part A implementation audit identifying `DEF-01` through `DEF-09`.
  2. `reports/part_a_defect_correction_and_verification_report.md` — defect correction and verification report (`147 passed, 2 deselected` non-Docker tests on `gamut_test`, Ruff, TypeScript/Vite build, and live read-only API checks).
  3. `reports/part_a_final_independent_remediation_audit.md` — strictly read-only independent audit (`PASS WITH LIMITATIONS`).
  4. `docs/phase5_v2_matching_and_sensitivity_report.md` — updated with the `DEF-05` historical matching-sensitivity disclosure.

---

## 3. DEF-01 through DEF-09 Acceptance & Traceability Matrix

| ID | Original Defect | Corrected Source Files | Regression Tests | Independent Audit Evidence | Remaining Limitation | Acceptance Status |
|---|---|---|---|---|---|---|
| **DEF-01** | `triggers.sql` lacked `normalise_match_path` parity, fell back to `line_start..line_end` for `whole_step`, and omitted `'skipped'` | `src/gamut/db/sql/triggers.sql` | `tests/test_phase4_db_and_api.py::test_sql_trigger_parity_with_python_matcher` | Verified in `triggers.sql` and `gamut_test` `pg_proc` (`_gamut_normalise_match_path` present; `norm=True`, `skipped=True`) | Live `gamut` triggers remain unchanged pending separate authorization | **ACCEPTED (Pending Live DB Deployment)** |
| **DEF-02** | `store_raw_evidence` wrote unredacted `meta` (`argv`, `env`, `error`) to `metadata.json` | `src/gamut/runs/evidence.py` | `tests/test_phase3_adapters_and_normalise.py::test_raw_evidence_metadata_redacts_argv_env_and_error` | Verified `_redact_value` recursive redaction on `metadata.json` with `raw_output_hash` unchanged | None | **ACCEPTED** |
| **DEF-03** | Frontend requested `replicates=200` instead of `1000` | `frontend/src/components/BenchmarkPartATab.tsx`, `frontend/src/components/ScannersTab.tsx` | `npx tsc --noEmit && npm run build`; live `GET /api/v1/metrics/benchmark?tolerance=overlap&replicates=1000` (`200`) | Verified `replicates=1000` in both components | None | **ACCEPTED** |
| **DEF-04** | `ScannersTab.tsx` mixed Part B overview, plotted `null` recall as `0%`; `AuditQualityTab.tsx` & `V1VsV2Tab.tsx` had hardcoded fallback counts | `frontend/src/components/ScannersTab.tsx`, `frontend/src/components/AuditQualityTab.tsx`, `frontend/src/components/V1VsV2Tab.tsx` | `npx tsc --noEmit && npm run build` | Verified Part B section/fetch removed from `ScannersTab.tsx`, `N/A` for `null` recall, hardcoded fallbacks removed | None | **ACCEPTED** |
| **DEF-05** | `_changed_line_span` used `min..max` across all unified-diff hunks, inflating `T1` `line_start..line_end` | `src/gamut/mutate/engine.py` | `tests/test_phase2_mutation_engine.py::test_changed_line_span_handles_single_multi_adjacent_noop_and_boundary` | Verified tight per-hunk `_changed_line_span`; historical Experiment `#3` `T1` impact quantified | Historical Experiment `#3` `T1` spans remain frozen (see Section 4) | **ACCEPTED WITH LIMITATION** |
| **DEF-06** | `I2` & `S1 job.env` hardening gaps; `T1/T2` `on:` list & `with:` overwrite; `U3` dict `container` gap | `src/gamut/harden/transforms.py`, `src/gamut/mutate/registry.py`, `src/gamut/mutate/transforms.py` | `tests/test_phase2_mutation_engine.py::test_def06_harden_and_mutate_edge_cases` | Verified all five edge-case fixes in source and tests | None | **ACCEPTED** |
| **DEF-07** | `_is_context_valid_for_triggers` defaulted `True`; `S3` `_eval_secrets` used broad substring check | `src/gamut/validate/predicates.py` | `tests/test_phase2_mutation_engine.py::test_def07_s3_same_line_heredoc_and_context_trigger_validation` | Verified fail-closed context check and line/heredoc `S3` check | None | **ACCEPTED** |
| **DEF-08** | YAML `True -> "True"` vs `"on"` in `_canonicalize`; license allowlist mismatch (`MIT`/`Apache-2.0` vs `BSD-2/3`) | `src/gamut/part_a/provenance.py`, `src/gamut/part_a/v2_validate.py` | `tests/test_phase5_v2_remediation.py::test_def08_provenance_on_key_and_license_allowlist_alignment` | Verified `True -> "on"` normalization and `ALLOWED_SPDX_LICENSES` alignment | None | **ACCEPTED** |
| **DEF-09** | `ScannersTab.tsx` ignored `!sRes.ok` and swallowed `disagreements` errors via `.catch(() => {})` | `frontend/src/components/ScannersTab.tsx` | `npx tsc --noEmit && npm run build` | Verified `scanner-execution-stats` error throw and `disError` banner | None | **ACCEPTED** |

---

## 4. DEF-05 Sensitivity Analysis & Implications

1. **Historical Stored Benchmark Results (Preserved Unchanged):**
   - `25/25` Experiment `#3` `T1` (`privileged_triggers`) cases had inflated historical `line_start..line_end` spans (all `25` with `span > 10`, maximum historical span `49`).
   - All `7,200` Experiment `#3` executions, findings, `match` rows, and published baseline metrics (`results/part_a_v2_metrics_e2.json`) remain **unmodified and reproducible**.
2. **Read-Only Sensitivity Simulation (Not Applied to Historical Records):**
   - An in-memory read-only simulation using tighter single-hunk spans (`steps[i]` hunk) changed `105` mutant finding matches from `True` to `False`.
   - Corresponding simulated `Match.outcome` changes (`correct_detection` -> `wrong_location`):
     - `overlap`: `50` (`25` `zizmor`, `25` `scorecard`)
     - `lines_2`: `30` (`25` `zizmor`, `5` `scorecard`)
     - `lines_5`: `25` (`25` `zizmor`)
   - These `105` simulated changes are diagnostic sensitivity findings only and have **not** been written to `gamut` or substituted for published baseline results.
3. **Domain Explanation & Future Mutations:**
   - `T1` mutates both the `on:` trigger (`pull_request` -> `pull_request_target`) and the `actions/checkout` `with: ref:` step; both regions are legitimately relevant to different scanner findings (`zizmor` reports on `on:`, `scorecard` on `actions/checkout`).
   - `src/gamut/mutate/engine.py` (`_changed_line_span`) is fixed for future mutations, while historical Experiment `#3` results remain reproducible subject to this documented matching-sensitivity limitation.

---

## 5. Historical Experiment `#3` Preservation Statement

Experiment `#3` (`part-a-benchmark-v2`, `300` accepted cases × `3` variants × `8` scanners = `7,200` canonical executions) was **not** rerun, modified, or regenerated. All persisted `case`, `variant`, `execution`, `finding`, and `match` records in `gamut` remain untouched.

---

## 6. Phase 5 Human-Review Deviation

The documented methodological deviation from `§6.10` and `§27.1` is preserved verbatim:

> Phase 5 used an AI-assisted technical review process with single-author human examination and adjudication because independent human reviewers were unavailable. This is a documented deviation from the original two-independent-human-reviewer protocol. Human inter-reviewer agreement and Cohen's kappa were not established. AI reviews were advisory and were not treated as independent human ground-truth labels.

---

## 7. Docker Test Limitation

During remediation verification, live Docker scanner tests (`tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`, and Docker-marked tests — `2 deselected`) were **not** executed per the no-scanner-execution constraint. Only the non-Docker suite (`147 passed, 2 deselected`) and mocked adapter/normalizer tests were executed.

---

## 8. Database Trigger Status

- **`gamut_test`:** Verified via `pg_proc` inspection to contain `_gamut_normalise_match_path` and updated `_gamut_finding_matches_case` (`norm=True`) and `trg_fn_match_validate_differential` (`norm=True`, `skipped=True`), with `test_sql_trigger_parity_with_python_matcher` passing.
- **`gamut` (Production/Primary):** Verified via `pg_proc` inspection to remain **unchanged** (`_gamut_normalise_match_path` absent; `norm=False`, `skipped=False`). Production database trigger parity is **not** claimed until Section 6 of `src/gamut/db/sql/triggers.sql` is separately authorized and deployed.

---

## 9. Test & Independent-Audit Evidence

- **Non-Docker Backend Suite (`gamut_test`):** `147 passed, 2 deselected, 2 warnings in 71.77s` (`reports/part_a_defect_correction_and_verification_report.md`).
- **Ruff Check:** `All checks passed!` across modified Python files (`--ignore E501` on `src/gamut/part_a/v2_validate.py`).
- **Frontend Build:** `npx tsc --noEmit && npm run build` passed (`✓ 40 modules transformed`, `✓ built in 660ms`).
- **Live Read-Only API (`127.0.0.1:8000`):** HTTP `200` on all six verified Part A GET endpoints.
- **Independent Read-Only Audit:** `reports/part_a_final_independent_remediation_audit.md` (`PASS WITH LIMITATIONS`).

---

## 10. Protected-Artifact & `gamut` Preservation

All five protected SHA-256 checksums matched identically after remediation and audit:
- `scanners.lock`: `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81` (**MATCH**)
- `truth/capability.yaml`: `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d` (**MATCH**)
- `data/bases/part_a_manifest.json`: `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926` (**MATCH**)
- `data/bases/part_a_v2_manifest.json`: `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b` (**MATCH**)
- `results/part_a_v2_metrics_e2.json`: `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c` (**MATCH**)

`gamut` read-only row counts verified unchanged: `workflow=138`, `case=306`, `variant=1301`, `experiment=10`, `execution=7926`, `finding=8789`, `match=9284`.

---

## 11. Remaining Limitations

1. **Live `gamut` SQL Triggers (`DEF-01`):** Pending separate authorization to deploy `src/gamut/db/sql/triggers.sql` Section 6 to `gamut`.
2. **Historical Experiment `#3` `T1` Spans (`DEF-05`):** Frozen historical spans (`25/25` `T1` cases, `span > 10`, `max_span = 49`) create documented matching sensitivity (`105` finding-level shifts in read-only simulation).
3. **Phase 5 Human-Review Deviation:** Single-author examination + advisory AI reviews only; two-reviewer human Cohen's kappa not established.
4. **Docker Scanner Verification:** Live Docker container scanner tests not executed during this remediation cycle.
5. **Part B Separation:** Part B corpus scanning and precision sampling remain separate from Part A acceptance.

---

## 12. Explicit Final Acceptance Statement

Based on the verified remediation of `DEF-01` through `DEF-09`, the passing non-Docker regression suite on `gamut_test`, the passing frontend build, the intact protected artifacts and `gamut` records, and the independent read-only audit (`reports/part_a_final_independent_remediation_audit.md`), **Part A** is formally closed out as:

**PART A IMPLEMENTATION: ACCEPTED WITH DOCUMENTED LIMITATIONS**
