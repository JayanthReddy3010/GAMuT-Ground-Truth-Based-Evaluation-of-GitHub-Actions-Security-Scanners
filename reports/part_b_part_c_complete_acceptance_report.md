# GAMuT — Part B and Part C Complete Correction, Verification & Acceptance Report

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut` (`master` @ `97b8857`)
**Authoritative Implementation Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md` (SHA-256 `67933aa8f828318a718f67e1c2e9eaf14ff94ea4a54a7fab3a2680baf7007590`, preserved unchanged)

---

## 1. Executive Verdict

- **Part B Verdict:** **`ACCEPTED WITH DOCUMENTED LIMITATIONS`**
- **Part C Verdict:** **`ACCEPTED WITH DOCUMENTED LIMITATIONS`**
- **Overall Verdict:** **`ACCEPTED WITH DOCUMENTED LIMITATIONS`**

All four identified technical/documentation defects (`PBC-01`, `PBC-02`, `PBC-03`, `PBC-04`) are **FIXED AND VERIFIED** with deterministic regression tests on `gamut_test` (`38 passed, 2 warnings in 10.54s`), Ruff (`All checks passed!`), and frontend TypeScript/Vite build (`✓ 41 modules transformed`, `✓ built in 634ms`). Full research-protocol acceptance remains **WITH DOCUMENTED LIMITATIONS** because `§8.3` / `§27.2` human precision review (`finding_label = 0`), the `~1,500`-workflow target (`650` eligible vs `~1,500`), and live external AI provider execution remain uncompleted.

---

## 2. Original Audit Findings

1. **`PBC-01` (High):** `compute_part_b_metrics` (`src/gamut/part_b/metrics.py`) summed canonical executions across Experiments `#7`, `#15`, `#16`, and `#21` when `experiment_id=None`, reporting `1,058` attempted executions per scanner and `17,203` findings against `eligible_workflows = 650`.
2. **`PBC-02` (Medium):** `generate_narrative` (`src/gamut/api/ai.py`) passed `replicates=200` for Part A (instead of `DEFAULT_BOOTSTRAP_REPLICATES = 1000`) and called `get_corpus_overview(db)` without experiment scoping for Part B (inheriting `PBC-01`).
3. **`PBC-03` (Low/Medium):** `cluster_findings` (`src/gamut/api/ai.py`) and `AiInsightsTab.tsx` did not deduplicate `finding_id`s within/across clusters, did not explicitly report omitted findings, and did not scope Part B findings to the resolved benchmark experiment.
4. **`PBC-04` (Info):** `reports/part_b_step5_ai_advisory_review_report.md` summarized all `81` failed AI advisory calls as `HTTP 429/503`, whereas DB records show `75` HTTP `429`, `5` HTTP `503`, and `1` request timeout.

---

## 3. Root-Cause Analysis

- **`PBC-01`:** `compute_part_b_metrics` filtered `Execution.is_canonical.is_(True)` without resolving a default Part B benchmark experiment when `experiment_id is None`.
- **`PBC-02`:** `generate_narrative` hardcoded `replicates=200` and delegated Part B to un-scoped `get_corpus_overview(db)`.
- **`PBC-03`:** `cluster_findings` checked `fid in findings_map` without tracking `seen_fids` or filtering `Execution.experiment_id` to the resolved benchmark experiment.
- **`PBC-04`:** Shorthand narrative summary omitted the `1` request timeout among the `81` `AiProviderError` rows.

---

## 4. `PBC-01` Correction (`src/gamut/part_b/metrics.py`)

- Added `resolve_part_b_experiment_id(session, *, experiment_id=None, dataset_id=None)`:
  - Preserves explicit `experiment_id` selection (`#7`, `#15`, `#16`, `#21`, or test IDs).
  - When `experiment_id is None`, deterministically selects the latest eligible Part B benchmark experiment (`Experiment.source == "benchmark"`, `Experiment.manifest["part"].astext == "B"`, `Workflow.part == "B"`, `Execution.is_canonical.is_(True)` ordered by `Experiment.id.desc()`), with fallback to the latest Part B canonical execution `experiment_id`.
- Scopes `exec_rows` to `Execution.experiment_id == resolved_experiment_id` and returns `"experiment_id": resolved_experiment_id`.
- **Live Verification (`GET /api/v1/corpus/overview`):** Returns `experiment_id = 21`, `eligible_workflows = 650`, `attempted = 650` per scanner (`5,200` total), and `10,158` total findings.

---

## 5. `PBC-02` Correction (`src/gamut/api/ai.py`)

- **Part A Replicates Investigation:** `src/gamut/metrics/bootstrap.py` defines `DEFAULT_BOOTSTRAP_REPLICATES = 1000`, matching `§6.9`, `results/part_a_v2_metrics_e2.json`, and the Part A dashboard (`DEF-03`). Updated `generate_narrative` to pass `replicates=DEFAULT_BOOTSTRAP_REPLICATES` (`1000`).
- **Part B Narrative Scope:** Added optional `experiment_id: int | None = None` to `NarrativeRequest` and switched Part B narrative data to `compute_part_b_metrics(db, experiment_id=payload.experiment_id)`, matching the dashboard population (`Experiment #21` by default).
- **Number-Checking Safeguards:** Preserved `verify_narrative_numbers` (`HTTP 422 ai_unsupported_numeric_claims` on invented numbers) and `"AI-generated"` labelling.

---

## 6. `PBC-03` Correction (`src/gamut/api/ai.py`, `frontend/src/components/AiInsightsTab.tsx`)

- **Finding Identity Integrity:** Added `seen_fids: set[int]` deduplication across and within clusters, rejected booleans (`not isinstance(fid, bool)`), dropped invalid/out-of-scope IDs, dropped empty post-dedup clusters, and returned explicit `unassigned_finding_ids` + `is_complete_partition`.
- **Experiment Isolation:** Added `experiment_id: int | None = None` to `ClusterRequest`. Part B defaults to `resolve_part_b_experiment_id`; Part A defaults to latest `part_a_benchmark_predicate()`.
- **Exploratory Labelling:** Preserved `label = "Exploratory AI-assisted cluster"` alongside `deterministic = False` and `non_deterministic_note` (distinct from deterministic feature-based workflow selection).
- **Frontend (`AiInsightsTab.tsx`):** Displays `part`, `experiment_id`, `unassigned_finding_ids` count, exploratory disclaimer, and deduplicated valid `finding_ids`.

---

## 7. `PBC-04` Documentation Correction (`reports/part_b_step5_ai_advisory_review_report.md`)

- Appended a dated **Correction Addendum (`PBC-04` Resolution — 2026-12-15)** preserving all historical lines while recording the exact DB failure breakdown (`75` HTTP `429`, `5` HTTP `503`, `1` request timeout = `81` failed API requests) and distinguishing completed judgments (`99`), failed requests (`81`), and human `finding_label` (`0`).

---

## 8. Part B Dataset Compliance (§8.3, §22)

- **Workflows (`workflow WHERE part = 'B'`):** `653` imported, `650` valid (`MIT`: `377`, `Apache-2.0`: `273`, `30` repos, 40-char SHAs, `0` duplicates), `3` invalid (`IDs 137, 141, 153`).
- **`~1,500`-Workflow Target:** §8.3 specifies *"Target ~1,500 eligible workflows"*; `650` eligible workflows represents an `850`-workflow shortfall driven by `GAP-02` unauthenticated GitHub API rate limits on `320` unverified catalog repos.
- **Unresolved Local Refs (`159` total / `156` valid):** Per `§8.3` / `§27.2`, workflows with unresolved local actions are **not** invalidated; they are tagged `has_unresolved_local_refs = true`, reported in `corpus_overview`, and flagged per workflow in `CorpusPartBTab.tsx`.

---

## 9. Part B Human-Review Compliance (§8.3, §27.2)

- **Status:** **UNMET / BLOCKED ON EXTERNAL HUMAN REVIEWERS.**
- `finding_label = 0`: Independent human reviewers (`R1`/`R2`/`R3`) were not available; human finding-level precision and Cohen's kappa are **not** established.
- **AI Advisory Amendment:** `part_b_amendment_2026_12_15` (`ai_advisory_assessment`: `180` sampled, `99` completed, `81` failed) is strictly **advisory** and is **not** a substitute for `§27.2` human precision or Cohen's kappa.

---

## 10. Part B Metrics Verification

- `Experiment #21` (`650 × 8 = 5,200` canonical executions, `256/256` jobs completed, `10,158` findings, `0` orphans, `358/358` raw `<hash>.json` files SHA-256 verified) matches `GET /api/v1/corpus/overview` (`experiment_id = 21`) with `0` cross-experiment double-counting.

---

## 11. Part C Feature-by-Feature Compliance (§10)

| Feature | Endpoint | Plan Safeguards Verified | Status |
|---|---|---|---|
| Result Narrative | `POST /api/v1/ai/narrative` | Precomputed JSON (`replicates=1000` Part A, `Exp #21` Part B), `verify_narrative_numbers` (`422` on invented numbers), `"AI-generated"` label | **VERIFIED** |
| Why Missed | `POST /api/v1/ai/why-missed` | Uses case diff, ground truth, rule docs, raw output; `"Hypothesis, not evidence."`; `UNTRUSTED_DATA_JSON=` | **VERIFIED** |
| Workflow Selection | `POST /api/v1/ai/filter` + `/api/v1/workflows/filter` | Structured `StructuredWorkflowFilter` JSON only, no text-to-SQL, user confirmation/edit before deterministic SQL | **VERIFIED** |
| Finding Clustering | `POST /api/v1/ai/cluster` | Analysis-only, experiment-scoped, deduplicated valid `finding_ids`, explicit `unassigned_finding_ids`, exploratory label | **VERIFIED** |
| Rule Mapping Drafts | `POST /api/v1/ai/mapping-draft` | `"Unverified mapping draft"`, `human_verification_required=True`, never modifies `truth/` | **VERIFIED** |
| AI Status & Audit | `GET /api/v1/ai/status`, `GET /api/v1/ai/calls/{id}` | No secrets exposed; graceful `503` when unconfigured; logs `ai_call` | **VERIFIED** |

---

## 12. Security Verification (§16)

- `redact_secrets` + `_redact_obj` strip tokens/secrets before prompts and `ai_call` audit logs.
- `sanitize_untrusted_text` uses `json.dumps` (`UNTRUSTED_DATA_JSON=`), preventing `</untrusted_data>` boundary escapes.
- Sliding-window rate limiting, provider timeout handling, and strict non-mutation of `"case"`, `match`, `finding_label`, and `truth/` verified.

---

## 13. Test Results (`gamut_test`)

- **Backend & DB Integration (`gamut_test`, mocked AI providers):**
  `.venv/bin/pytest tests/test_part_b_part_c_remediation.py tests/test_phase5_part_b.py tests/test_phase9_ai_insights.py tests/test_gemini_provider.py tests/test_step5_ai_advisory_storage_and_sampling.py tests/test_phase4_db_and_api.py tests/test_phase6_dashboard_api.py -q`
  -> **`38 passed, 2 warnings in 10.54s`**.
  - Includes **mocked provider tests** (`test_phase9_ai_insights.py`, `test_gemini_provider.py`, `test_part_b_part_c_remediation.py`), **local deterministic tests**, and **`gamut_test` database integration tests**.
  - **Live external AI provider tests & Docker scanner suites:** Not executed (prohibited without separate authorization).
- **Ruff:** `.venv/bin/ruff check src/gamut/part_b/metrics.py src/gamut/api/ai.py tests/test_part_b_part_c_remediation.py` -> **`All checks passed!`**.
- **Frontend Build:** `cd frontend && npx tsc --noEmit && npm run build` -> **`✓ 41 modules transformed`, `✓ built in 634ms`**.

---

## 14. Cross-Part Integrity

- Part A (`Experiment #3`, `9,284` `match` rows), Part B (`Experiment #21`, `5,200` executions, `358/358` raw hashes), and Part C (`0` `ai_call` writes in live `gamut`) remain strictly isolated; `0` Part B rows exist in `"case"` or `match`.

---

## 15. Requirement Traceability Matrix

| Plan Section | Requirement | Evidence | Status |
|---|---|---|---|
| **§8.3** | Part B corpus, 8-scanner metrics, unresolved-ref tagging | `workflow WHERE part='B'` (`650` valid, `156` unresolved), `compute_part_b_metrics` (`Exp #21` default) | **VERIFIED WITH LIMITATIONS** (`650` vs `~1,500`) |
| **§10** | Part C AI Insights (`narrative`, `why-missed`, `filter`, `cluster`, `mapping-draft`) | `src/gamut/api/ai.py`, `service.py`, `number_check.py`, `AiInsightsTab.tsx`, `38` passing tests | **VERIFIED WITH LIMITATIONS** (mocked live provider) |
| **§16 / §26** | Security, secret redaction, untrusted-data framing, licensing | `UNTRUSTED_DATA_JSON=`, `redact_secrets`, `MIT`/`Apache-2.0` only | **VERIFIED** |
| **§27.2** | Part B human precision sample & Cohen's kappa | `finding_label = 0`; AI advisory stored separately in `ai_advisory_assessment` | **BLOCKED ON HUMAN REVIEWERS** |

---

## 16. Defect Closure Register

| ID | Severity | Status | Evidence |
|---|---|---|---|
| `PBC-01` | High | **FIXED AND VERIFIED** | `resolve_part_b_experiment_id` in `src/gamut/part_b/metrics.py`; `test_pbc01_part_b_metrics_default_and_explicit_experiment_selection` + live `/api/v1/corpus/overview` |
| `PBC-02` | Medium | **FIXED AND VERIFIED** | `DEFAULT_BOOTSTRAP_REPLICATES` (`1000`) & `compute_part_b_metrics` in `src/gamut/api/ai.py`; `test_pbc02_narrative_replicates_and_part_b_scope` |
| `PBC-03` | Low/Med | **FIXED AND VERIFIED** | `seen_fids` dedup, experiment isolation, `unassigned_finding_ids` in `ai.py` + `AiInsightsTab.tsx`; `test_pbc03_cluster_findings_identity_dedup_and_isolation` |
| `PBC-04` | Info | **FIXED AND VERIFIED** | Dated addendum in `reports/part_b_step5_ai_advisory_review_report.md` (`75` HTTP `429`, `5` HTTP `503`, `1` timeout) |

---

## 17. Remaining Limitations

1. `finding_label = 0`: no human precision estimate or human Cohen's kappa for Part B (`§27.2`).
2. `850`-workflow shortfall (`650` eligible vs `~1,500` target).
3. `81 / 180` transient failures in Step 5 AI advisory review.
4. Live external AI provider calls and Docker scanner suites were not executed in this remediation cycle.

---

## 18. Preservation Verification

- Authoritative plan SHA-256: `67933aa8f828318a718f67e1c2e9eaf14ff94ea4a54a7fab3a2680baf7007590` (**UNCHANGED**).
- Protected artifacts (`5/5` MATCH): `scanners.lock`, `truth/capability.yaml`, `part_a_manifest.json`, `part_a_v2_manifest.json`, `part_a_v2_metrics_e2.json`.
- Live `gamut` DB counts & triggers: unchanged (`workflow=710`, `case=312`, `variant=1891`, `experiment=19`, `execution=16047`, `finding=25429`, `match=9284`).
- Publication repository (`/home/gjaya/gamut_github_publication`): clean (`PUB_CLEAN`).

---

## 19. Supported Research Claims

- `650` eligible `MIT`/`Apache-2.0` real-world workflows scanned across `8` pinned scanners in `Experiment #21` (`5,200` canonical executions, `10,158` native findings, `358/358` raw `<hash>.json` files SHA-256 verified).
- Step 5 AI advisory review (`99/180` completed: `72` `true_positive`, `26` `false_alarm`, `1` `unclear`; `81` failed) is preserved separately from human ground truth.
- Part C AI tools operate strictly as read-only analytical aids with number checking, secret redaction, and `UNTRUSTED_DATA_JSON=` framing.

## 20. Claims That Must Remain Qualified

- No claims of human-verified Part B precision, false-positive rate, recall, accuracy, or human Cohen's kappa (`finding_label = 0`).
- No claim that the `~1,500`-workflow target was reached (`650` eligible).
- No claim that LLM-based `cluster_findings` is deterministic or produces a validated scientific partition.
