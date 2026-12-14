# GAMuT — Part A Comprehensive Implementation Audit

**Audit Type:** Read-Only Comprehensive Technical & Plan-Compliance Audit  
**Scope:** Part A — Controlled Ground-Truth Evaluation (`/home/gjaya/gamut`)  
**Date:** 2026-12-14  
**Authoritative Plan Note:** `/mnt/data/GAMuT_Final_Implementation_Plan_improved.md` is not present on disk in this environment (`ls` / `find` returned no file). Compliance checks below reference the plan sections and normative rules directly verified in the codebase, `truth/`, `scanners.lock`, manifests, and database, and explicitly flag any item requiring the external plan text as **NOT VERIFIED** where applicable.

---

## A. Executive Summary

- **Overall Part A Status:** **ACCEPTED WITH DOCUMENTED LIMITATIONS**
- **Readiness:** The Part A v2 ground-truth corpus (`57` base workflows, `300` accepted cases, `1,200` variants), `8`-scanner execution grid (`7,200` canonical executions in Experiment `#3`), deterministic multi-tolerance matching, statistical metrics (`recall`, Wilson 95% CI, cluster bootstrap, twin control, Jaccard), and read-only backend APIs are **implemented, internally consistent, and reproducible from stored evidence**.
- **Critical Defects:** **0**
- **High Defects:** **1**
  - **DEF-01 (`HIGH`):** `triggers.sql` (`_gamut_finding_matches_case` and `trg_fn_match_validate_differential`) diverges from Python `matcher.py` on path normalisation, `whole_step` fallback when `step_range` is absent, and `'skipped'` execution status handling.
- **Medium Defects:** **6**
  - **DEF-02 (`MEDIUM`):** `evidence.py` writes `argv`, `env`, and `error` to `metadata.json` without `redact_secrets`.
  - **DEF-03 (`MEDIUM`):** Frontend `BenchmarkPartATab.tsx` and `ScannersTab.tsx` request `replicates=200` while `GuideTab.tsx` and `bootstrap.py` specify `1,000`; `ScannersTab.tsx` also mixes Part B (`/api/v1/corpus/overview`) into the Part A comparison tab and plots `null` recall as `0%`.
  - **DEF-04 (`MEDIUM`):** `AuditQualityTab.tsx` and `V1VsV2Tab.tsx` contain hardcoded fallback numbers (`312`, `300`, `"60/60"`, `"Case 246"`) instead of relying solely on API data.
  - **DEF-05 (`MEDIUM`):** `engine.py` `_changed_line_span` uses `min..max` across all unified-diff hunks, inflating `line_start..line_end` for multi-hunk `T1` cases (partially mitigated for `whole_step` by `resolve_whole_step_range` in `persistence.py`).
  - **DEF-06 (`MEDIUM`):** `harden/transforms.py` (`I2` check omits `DISPATCH_INPUT_PREFIXES`; `S1` omits `job.env`) and `mutate/registry.py` (`T1/T2` `on:` list form; `U3` `container` dict form; `T1/T2` `with:` overwrite) have minor edge-case gaps relative to `predicates.py`.
  - **DEF-07 (`MEDIUM`):** `predicates.py` `_eval_secrets` (`S3`) and `_is_context_valid_for_triggers` use broad structural heuristics without dataflow analysis.
- **Minor / Low Defects:** **4** (YAML `on:` key normalization `True -> "True"` vs `"on"`, license allowlist discrepancy `provenance.py` vs `v2_validate.py`, silent `.catch(() => {})` in `ScannersTab.tsx`, and minor unused constants).
- **Unverified Areas:** Live Docker scanner execution and Phase 1 image probes (`test_phase1_probes.py`, `test_phase3_real_scanners.py`, Docker tests in `test_phase8_lab_and_uploads.py`) were intentionally **NOT VERIFIED** during this audit per §3.2 (`No scanner execution`).
- **Methodological Deviation (Preserved Verbatim):**
  > Phase 5 used an AI-assisted technical review process with single-author human examination and adjudication because independent human reviewers were unavailable. This is a documented deviation from the original two-independent-human-reviewer protocol. Human inter-reviewer agreement and Cohen's kappa were not established. AI reviews were advisory and were not treated as independent human ground-truth labels.

---

## B. Plan Compliance Matrix

| Plan Section | Requirement | Source Files / Functions | Evidence Inspected | Test / Verification | Status | Gap |
|---|---|---|---|---|---|---|
| §5, §24 | 8 pinned scanners, digests, offline `--network=none` | `scanners.lock`, `registry.py`, `docker_runner.py`, `adapters.py` | Inspected `scanners.lock`, `DEFAULT_TIMEOUTS`, `build_docker_argv` | `test_phase3_adapters_and_normalise.py` (mocked Docker); live probes skipped | **IMPLEMENTED BUT NOT FULLY VERIFIED** | Live Docker execution prohibited in audit |
| §6.1 | 50–60 base workflows, real + synthetic, dedup, provenance | `part_a/selection.py`, `provenance.py`, `synthetic.py`, `v2.py` | DB: `37` `'A'` + `20` `'synthetic'` = `57` bases | `test_phase5_v2_remediation.py`, `audit_part_a_db.py` | **IMPLEMENTED AND VERIFIED** | `provenance.py` allows BSD-2/3 while `v2_validate.py` restricts to MIT/Apache-2.0 |
| §6.2 | 14 mutation operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`) | `mutate/registry.py`, `mutate/transforms.py`, `mutate/engine.py` | Line-by-line inspection of all 14 operators | `test_phase2_mutation_engine.py` (all 14 operators) | **PARTIALLY IMPLEMENTED** | `T1` multi-hunk line span; `T1/T2` `list` trigger & `with:` overwrite; `U3` dict container |
| §6.3 | Hardened bases, single-weakness mutants, safe twins | `harden/transforms.py`, `mutate/transforms.py`, `mutate/ground_truth.py` | DB: `300` accepted cases, `306` hardened/twin, `308` mutant | `test_phase2_mutation_engine.py`, `test_phase5_v2_remediation.py` | **IMPLEMENTED AND VERIFIED** | `harden_workflow` `I2` & `S1 job.env` minor gaps |
| §6.4 | Independent validation (safe YAML, schema, diffs, predicates; no `actionlint`) | `validate/schema.py`, `validate/predicates.py`, `validate/validators.py`, `part_a/v2_validate.py` | Confirmed zero scanner calls in `validate/` | `test_phase2_mutation_engine.py`, `test_phase5_v2_remediation.py` | **PARTIALLY IMPLEMENTED** | `S3` & `_is_context_valid_for_triggers` predicates are broad |
| §6.5 | Ground-truth records & hashes | `db/models/workflow.py`, `mutate/ground_truth.py` | DB: `300` accepted cases, `0` orphan variants | `test_schema_and_constraints.py`, `audit_part_a_db.py` | **IMPLEMENTED AND VERIFIED** | None |
| §6.6 | Frozen capability table (`truth/capability.yaml`) | `truth/capability.yaml`, `scanners/registry.py`, `metrics/recall.py` | `40` DB rows (`8 × 5`), `frozen: true` | `test_phase4_metrics.py`, `audit_part_a_db.py` | **IMPLEMENTED AND VERIFIED** | 5 `poutine` rules marked `unconfirmed_catalogue_candidate` |
| §6.7 | 7 distinct execution statuses | `scanners/models.py`, `scanners/status.py`, `db/sql/triggers.sql` | DB Exp #3: `2,737` with findings, `4,463` zero findings | `test_phase3_queue_worker_and_api.py` | **PARTIALLY IMPLEMENTED** | `triggers.sql` omits `'skipped'` in `failed_or_timed_out` check |
| §6.8 | Normalization & differential matching (`overlap`, `lines_2`, `lines_5`, `whole_step`) | `scanners/normalise.py`, `match/matcher.py`, `match/persistence.py`, `triggers.sql` | DB Exp #3 matches (`2400`/`2400`/`2400`/`2084`) | `test_phase4_matcher_hand_labelled.py`, `test_phase5_e2_whole_step.py` | **PARTIALLY IMPLEMENTED** | `triggers.sql` differs from `matcher.py` on path norm & `whole_step` fallback |
| §6.9 | Recall, Wilson 95% CI, cluster bootstrap, twin control, Jaccard; no rankings | `metrics/{recall,intervals,bootstrap,controls,overlap,sensitivity,execution}.py` | Exact formula inspection; zero ranking/weighted score | `test_phase4_metrics.py` | **IMPLEMENTED AND VERIFIED** | Frontend requests `replicates=200` instead of `1000` |
| §6.10, §27.1 | Two independent human reviewers + Cohen's kappa | `audit/service.py`, `metrics/agreement.py`, `api/audit.py` | DB `audit` table: `0` rows | `test_phase5_part_a_and_audit.py` (unit/API) | **METHODOLOGICAL DEVIATION** | Independent human reviewers unavailable; single-author + advisory AI used |
| §23 | Read-only Part A APIs & Part A/B separation | `api/{evaluation,part_a,experiments,ai}.py`, `db/models/ops.py` | All 18 GET endpoints returned HTTP `200` | `test_phase4_db_and_api.py`, `test_phase6_dashboard_api.py` | **IMPLEMENTED AND VERIFIED** | None after `part_a_benchmark_predicate()` fix |
| §26 | Ethics, secret redaction, no workflow execution, AI boundaries | `runs/evidence.py`, `validate/schema.py`, `ai/service.py` | Safe YAML loader, `--network=none`, AI read-only | `test_phase9_ai_insights.py` (earlier run; excluded here) | **PARTIALLY IMPLEMENTED** | `metadata.json` (`argv`, `env`, `error`) bypasses `redact_secrets` |

---

## C. Source-Code Inspection Inventory

| Area | Files Inspected (Line Counts) | Key Symbols | Problems Found |
|---|---|---|---|
| Mutation Engine | `src/gamut/mutate/{contexts.py(33), registry.py(368), transforms.py(216), engine.py(129), bundle.py(114), ground_truth.py(175)}` | `OPERATORS`, `discover_targets`, `build_mutant_and_twin`, `generate_mutation`, `persist_ground_truth_case` | `_changed_line_span` `min..max` inflation on `T1`; `T1/T2` `list` `on:` gap & `with:` overwrite; `U3` dict container gap |
| Hardening | `src/gamut/harden/transforms.py(87)` | `harden_workflow`, `_least_privilege_map` | `I2` omits `DISPATCH_INPUT_PREFIXES`; `S1` omits `job.env` |
| Validation | `src/gamut/validate/{schema.py(151), predicates.py(332), validators.py(150)}` | `parse_safe_yaml`, `validate_github_workflow_schema`, `evaluate_semantic_predicate`, `validate_mutation_artifact` | `S3` & `_is_context_valid_for_triggers` broad heuristics |
| Part A Pipeline | `src/gamut/part_a/{selection.py(274), provenance.py(120), synthetic.py(448), pipeline.py(330), v2.py(356), v2_validate.py(522), benchmark.py(604)}` | `select_part_a_bases`, `evaluate_repository_license`, `build_part_a_v2_dataset`, `run_full_v2_validation` | `provenance.py` (`True->"True"`, BSD-2/3) vs `schema.py` (`True->"on"`) & `v2_validate.py` (MIT/Apache-2.0); minor unused constants |
| Scanners & Evidence | `src/gamut/scanners/{models.py, registry.py, workspace.py, docker_runner.py, adapters.py, status.py, normalise.py}`, `src/gamut/runs/evidence.py` | `load_scanners_lock`, `build_docker_argv`, `run_scanner_adapter`, `classify_scanner_status`, `normalise_scanner_output`, `store_raw_evidence` | `evidence.py:93–116` omits `redact_secrets` on `metadata.json` (`argv`, `env`, `error`) |
| Matching & Triggers | `src/gamut/match/{models.py, matcher.py, persistence.py}`, `src/gamut/db/sql/triggers.sql` | `evaluate_match`, `resolve_whole_step_range`, `_gamut_finding_matches_case`, `trg_fn_match_validate_differential` | `triggers.sql` differs from `matcher.py` on path norm, `whole_step` fallback, and `'skipped'` |
| Metrics & Audit | `src/gamut/metrics/{recall.py, intervals.py, bootstrap.py, controls.py, overlap.py, sensitivity.py, execution.py, agreement.py, service.py}`, `src/gamut/audit/service.py` | `compute_class_recall`, `wilson_interval`, `cluster_bootstrap_recall`, `compute_twin_control_pass`, `compute_jaccard_overlap`, `compute_benchmark_metrics` | None in backend formulas |
| Part A Frontend | `frontend/src/components/{BenchmarkPartATab.tsx(372), ScannersTab.tsx(344), AuditQualityTab.tsx(99), V1VsV2Tab.tsx(95), GuideTab.tsx(154), FindingModal.tsx(73)}` | React dashboard views | `replicates=200` vs `1000`; Part B section inside `ScannersTab.tsx`; `null` recall plotted at `0%`; hardcoded numbers in `AuditQualityTab`/`V1VsV2Tab` |

*(Excluded from line-by-line inspection in this Part A audit: `src/gamut/part_b/*`, `src/gamut/api/corpus.py`, `CorpusPartBTab.tsx`, `LabTab.tsx`, `AiInsightsTab.tsx`, and `alembic/versions/*` except schema/trigger checks.)*

---

## D. Ground-Truth and Mutation Audit
- **Base workflows:** `37` real (`part='A'`) + `20` hand-written (`part='synthetic'`) = `57` bases; `300` accepted cases (`part_a_v2`), `12` excluded v1 cases documented in `v2.py` & `v2_validate.py`.
- **Operators:** All 14 operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`) are implemented in `registry.py` and `transforms.py` with independent `predicates.py` checks.
- **Validation:** `validate_mutation_artifact` enforces safe YAML parsing (`ruamel.yaml` safe mode), vendored GitHub workflow JSON Schema (`Draft7Validator`), non-empty exact diffs, `hard_ok` (hardened predicate false), `mut_ok` (mutant predicate true), and `twin_ok` (twin predicate false for targeted class/region). `actionlint` is not used as a validity gate.

---

## E. Scanner Implementation Audit
- All 8 active scanners (`zizmor 1.33.1`, `poutine 1.1.6`, `actionlint 1.7.12`, `semgrep 1.188.0`, `scharf 1.4.2`, `gitleaks 8.30.1`, `scorecard 5.7.0`, `octoscan 0.1.7`) are pinned by version, `image_digest`, and `config_hash` in `scanners.lock`.
- `docker_runner.py` enforces `--network=none`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--cpus=1.0`, `--memory=1g`, `--pids-limit=128`, and read-only `/work:ro` mounts.
- `status.py` cleanly separates all 7 statuses (`completed_with_findings`, `completed_zero_findings`, `unsupported`, `skipped`, `failed`, `timed_out`, `incomplete`) so failures/timeouts cannot be misclassified as zero findings.
- `evidence.py` stores `stdout.txt`, `stderr.txt`, `result.json`, and `metadata.json` under `<runs_root>/<raw_output_hash>/`. For Experiment `#3`, all `3,113` distinct `raw_output_hash` directories are verified present under `data/runs/part_a_v2/`.

---

## F. Matching and Metrics Audit
- **Matching (`matcher.py`):** Exact differential formula `Match(f, c)` checks `mapped_class == weakness_class`, normalised file path equality, and line overlap (`pad=0` for `overlap`/`whole_step`, `±2` for `lines_2`, `±5` for `lines_5`). Hardened matches produce `baseline_conflict_hardened_match` (`missed`); twin matches produce `spurious_on_twin`; non-overlapping same-file/same-class produce `wrong_location`; cross-file same-class produce `related_non_matching`.
- **Recall (`recall.py`):** Computed strictly over `EVALUABLE_OUTCOMES`, excluding `unsupported` and `failed_or_timed_out`.
- **Wilson 95% CI (`intervals.py`):** Exact `z = 1.96` formula with boundary clamping `[0.0, 1.0]`.
- **Cluster Bootstrap (`bootstrap.py`):** Resamples `workflow_id` clusters (`seed = 42`, default `replicates = 1000`), preserving intra-workflow correlation.
- **Twin Control & Jaccard (`controls.py`, `overlap.py`):** Verified exact against Plan §6.9; zero prohibited global scores or scanner rankings exist in `src/gamut/metrics/`.

---

## G. Database Integrity Report (`gamut`, read-only via `gamut_app` / `gamut_admin`)
- **Alembic revision:** `b2e4c19a7f01`
- **Workflows:** `A: 37`, `synthetic: 20`, `B: 81` (`57` Part A bases)
- **Cases:** `accepted: 300`, `interactive_unreviewed: 6`
- **Variants:** `hardened: 306`, `mutant: 308`, `original: 381`, `twin: 306`
- **Scanners / Capabilities / Rule Mappings:** `8` / `40` / `17`
- **Audit rows:** `0` (reflects documented Phase 5 deviation)
- **Experiment `#3`:**
  - `manifest_hash`: `30bab3e14bd01070863926aa07d0ac56073f2071d7908e4df483246ed6d97a53`
  - Canonical executions: `7,200` (`7,200` distinct `(scanner_id, variant_id)` pairs = `300 × 3 × 8`): `2,737` `completed_with_findings`, `4,463` `completed_zero_findings`, `0` failed/timed_out/incomplete.
  - Findings: `7,877` (`0` orphan findings).
  - Matches (`0` orphan matches):
    - `overlap`: `794` `correct_detection`, `438` `missed`, `1,138` `unsupported`, `30` `wrong_location` (`2,400` total)
    - `lines_2`: `817` `correct_detection`, `439` `missed`, `1,138` `unsupported`, `6` `wrong_location` (`2,400` total)
    - `lines_5`: `816` `correct_detection`, `444` `missed`, `1,138` `unsupported`, `2` `wrong_location` (`2,400` total)
    - `whole_step`: `615` `correct_detection`, `301` `missed`, `1,138` `unsupported`, `30` `wrong_location` (`2,084` rows; `316` unavailable)
  - Raw evidence: `3,113` / `3,113` distinct `raw_output_hash` directories verified in `data/runs/part_a_v2/`.

---

## H. API Verification (`http://127.0.0.1:8000`, read-only GETs)
All `18` inspected Part A / evaluation / scanner endpoints returned **HTTP `200`**:
- `/api/v1/part-a/guide-summary`, `/api/v1/part-a/workflows`, `/api/v1/part-a/workflows/18/cases`, `/api/v1/part-a/cases/1/detail`, `/api/v1/cases/1/evaluation`, `/api/v1/metrics/benchmark?tolerance=overlap&replicates=200`, `/api/v1/part-a/exports/json`, `/api/v1/part-a/exports/csv`, `/api/v1/part-a/audit-quality`, `/api/v1/part-a/disagreements`, `/api/v1/part-a/reproducibility-manifest`, `/api/v1/part-a/scanner-execution-stats`, `/api/v1/part-a/v1-vs-v2`, `/api/v1/part-a/findings/1`, `/api/v1/executions/1/raw`, `/api/v1/scanners`, `/api/v1/operators`, `/api/v1/audit/summary`.

---

## I. Test Quality and Execution Report
- **Database used:** `gamut_test` (isolated via `tests/conftest.py` using `gamut_app_test`).
- **Safe non-Docker Part A suite executed:**
  ```text
  .venv/bin/pytest tests/test_phase2_mutation_engine.py tests/test_phase2_api_and_db.py \
    tests/test_phase3_adapters_and_normalise.py tests/test_phase4_matcher_hand_labelled.py \
    tests/test_phase4_metrics.py tests/test_phase4_db_and_api.py tests/test_phase5_e2_whole_step.py \
    tests/test_phase5_part_a_and_audit.py tests/test_phase5_v2_remediation.py \
    tests/test_phase6_dashboard_api.py tests/test_execution_lifecycle.py \
    tests/test_expected_grid_and_differential.py tests/test_schema_and_constraints.py -q
  -> 114 passed, 2 warnings in 31.09s
  ```
- **Intentionally NOT run (Docker-executing):** `test_phase1_probes.py`, `test_phase3_real_scanners.py`, `test_phase3_queue_worker_and_api.py` (contains `test_cross_phase_0_to_3_end_to_end_pipeline`), `test_phase8_lab_and_uploads.py`.
- **Test quality observations:** Strong hand-labelled matcher, metrics, schema, and lifecycle tests; `test_phase3_adapters_and_normalise.py` mocks `run_docker_scanner` (so adapter arg/container behavior relies on `test_phase3_real_scanners.py`).

---

## J. Reproducibility Assessment
Experiment `#3` **can be independently reconstructed** from stored evidence without re-running scanners:
- `data/bases/part_a_v2_manifest.json` (`c0f6671e92d9...`) + `data/cases_v2/` + `scanners.lock` (`0084ea4d...`) + `truth/capability.yaml` (`6870829e...`) + `truth/rule_mappings/*.yaml` + `3,113` `data/runs/part_a_v2/<hash>/` evidence directories + PostgreSQL `execution` (`7,200`), `finding` (`7,877`), and `match` (`8,884`) rows + `results/part_a_v2_metrics_e2.json` (`a13342d5...`) with fixed `seed = 42`.

---

## K. Defect Register

| ID | Severity | Plan Section | File / Function | Evidence | Impact | Recommended Correction |
|---|---|---|---|---|---|---|
| **DEF-01** | **HIGH** | §6.8, §6.7 | `src/gamut/db/sql/triggers.sql` (`_gamut_finding_matches_case`, `trg_fn_match_validate_differential`) | L232 lacks path normalisation; L237–249 falls back to `line_start..line_end` on `whole_step`; L320–322 omits `'skipped'` | DB trigger semantics diverge from Python `matcher.py` | Align SQL trigger with `matcher.py` in a future migration |
| **DEF-02** | **MEDIUM** | §26.3 | `src/gamut/runs/evidence.py` (`store_raw_evidence`) | L93–116 writes `argv`, `env`, `error` into `metadata.json` without `redact_secrets` | Potential secret leakage if `error`/`argv`/`env` contains token strings | Apply `redact_secrets` to `meta` strings before writing `metadata.json` |
| **DEF-03** | **MEDIUM** | §6.9, §15 | `frontend/src/components/BenchmarkPartATab.tsx`, `ScannersTab.tsx` | `replicates=200` vs `1000`; `ScannersTab.tsx:36,316–339` fetches Part B overview; `L148–150` plots `null` recall as `0%` | Inconsistent bootstrap precision, Part A/B tab mixing, misleading 0% dot | Pass `replicates=1000`, remove Part B section from `ScannersTab`, omit/mark `null` recall |
| **DEF-04** | **MEDIUM** | §15 | `frontend/src/components/AuditQualityTab.tsx`, `V1VsV2Tab.tsx` | Hardcoded fallbacks (`312`, `300`, `"60/60"`, `"Case 246"`, `"312 cases / 8 scanners"`) | UI can mask API errors or show stale counts | Render strictly from API payload fields |
| **DEF-05** | **MEDIUM** | §6.2 | `src/gamut/mutate/engine.py` (`_changed_line_span`) | L62–74 uses `min(starts)..max(ends)` across all hunks | Broadens `line_start..line_end` on multi-hunk `T1` cases | Track primary vulnerable hunk or per-hunk spans |
| **DEF-06** | **MEDIUM** | §6.2, §6.3 | `src/gamut/harden/transforms.py`, `src/gamut/mutate/registry.py`, `transforms.py` | `I2` & `S1 job.env` hardening gaps; `T1/T2` `list` trigger & `with:` overwrite; `U3` dict container gap | Missed valid targets or overwritten `actions/checkout` `with:` options | Support `list` `on:`, merge `with:`, handle `container` dict & `job.env` |
| **DEF-07** | **MEDIUM** | §6.4 | `src/gamut/validate/predicates.py` (`_eval_secrets`, `_is_context_valid_for_triggers`) | L305–307 substring check for `S3`; L96–110 permissive default `True` | Overly broad acceptance on edge-case custom edits | Tighten `S3` same-line/heredoc check and explicit context mapping |
| **DEF-08** | **LOW** | §9 | `src/gamut/part_a/provenance.py`, `v2_validate.py` | `True -> "True"` vs `"on"`; `BSD-2/3` allowed in `provenance.py` vs MIT/Apache-2.0 in `v2_validate.py` | Minor inconsistency between helper modules | Normalize `on:` consistently and align allowlists |
| **DEF-09** | **LOW** | §15 | `frontend/src/components/ScannersTab.tsx` | L47–50, L64–68 silently ignore/swallow fetch errors | Silent UI failure on API errors | Surface error banner on `!res.ok` / catch |

---

## L. Verified Strengths
1. Clean 8-scanner pinning in `scanners.lock` with `--network=none`, `--cap-drop=ALL`, `--cpus=1.0`, `--memory=1g`, `--pids-limit=128`, and read-only `/work:ro`.
2. Zero-failure `7,200`-execution Experiment `#3` grid (`300 × 3 × 8`) with `100%` (`3,113/3,113`) raw evidence traceability under `data/runs/part_a_v2/`.
3. Independent deterministic validators (`schema.py`, `predicates.py`, `validators.py`) completely decoupled from all 8 evaluated scanners (`actionlint` excluded from validity gating).
4. Exact implementation of Recall, Wilson 95% CI, `workflow_id`-clustered bootstrap, twin control, and Jaccard overlap without any prohibited ranking or composite score.
5. `gamut_test` isolation (`gamut_app_test`) and Part A/Part B experiment selection separation (`part_a_benchmark_predicate()`).

---

## M. Unverified Items
1. `/mnt/data/GAMuT_Final_Implementation_Plan_improved.md` was not present on disk in this environment.
2. Live Docker scanner container execution and Phase 1 image probes (`test_phase1_probes.py`, `test_phase3_real_scanners.py`, Docker tests in `test_phase8_lab_and_uploads.py`) — **NOT VERIFIED** per §3.2.

---

## N. Acceptance Recommendation

**ACCEPTED WITH DOCUMENTED LIMITATIONS**

Part A's core ground-truth dataset (`300` accepted cases), `7,200`-execution Experiment `#3`, deterministic matching, statistical evaluation, and read-only APIs are technically sound, reproducible, and protected. Full formal acceptance under the original protocol remains limited by the documented Phase 5 human-reviewer deviation (`0` rows in `audit`, single-author + advisory AI used instead of two independent human reviewers and Cohen's kappa) and the high/medium defects logged in Section K.

---

## O. Next Implementation Priorities (Do Not Implement During Audit)
1. **DEF-01:** Align `src/gamut/db/sql/triggers.sql` with `matcher.py` (`normalise_match_path`, `whole_step` unavailability, `'skipped'` status) via a reviewed migration.
2. **DEF-02:** Apply `redact_secrets` to `metadata.json` fields (`argv`, `env`, `error`) in `src/gamut/runs/evidence.py`.
3. **DEF-03 & DEF-04 & DEF-09:** Align frontend `replicates=1000`, remove Part B section from `ScannersTab.tsx`, fix `null` recall dot-plot rendering, remove hardcoded numbers in `AuditQualityTab.tsx`/`V1VsV2Tab.tsx`, and surface fetch errors.
4. **DEF-05, DEF-06, DEF-07:** Tighten `engine.py` multi-hunk span tracking, `harden/transforms.py` (`I2`, `S1 job.env`), `registry.py`/`transforms.py` (`on:` list, `with:` merge, `U3` dict), and `predicates.py` (`S3`).
