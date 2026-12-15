# GAMuT — Complete Project Implementation Audit & Authoritative Plan Comparison

**Audit Date:** 2026-12-15
**Main Repository:** `/home/gjaya/gamut` (branch `master` @ `97b8857` + preserved working-tree changes)
**Protected Publication Repository:** `/home/gjaya/gamut_github_publication` (clean, untouched)
**Sole Authoritative Implementation Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Plan Title & SHA-256:** `# GAMuT: Final Implementation Plan (handoff document for another LLM)` | `67933aa8f828318a718f67e1c2e9eaf14ff94ea4a54a7fab3a2680baf7007590` (verified unmodified)

---

## 1. Executive Summary & Overall Assessment

GAMuT has been implemented across **Phases 0–9** (with Phase 10 optional extensions `RQ3`, extra classes, and `LLM-baseline` explicitly deferred per `§21`). All three project pillars are operational and technically verified with documented limitations:

- **Part A (Controlled Ground-Truth Evaluation):** **`ACCEPTED WITH DOCUMENTED LIMITATIONS`** ([part_a_final_acceptance_report.md](file:///home/gjaya/gamut/reports/part_a_final_acceptance_report.md)). `part_a_v2` (`57` base workflows across `32` repos, `300` accepted cases, `12` excluded, `7,200` canonical executions in `Experiment #3`, `7,877` findings, `9,284` `match` rows) reconciles with `0` discrepancies across `results/part_a_v2_metrics_e2.json`, live DB, and `/api/v1/metrics/benchmark`. `DISC-01` (`2,056` hashes absent from top-level `data/runs/`) is **closed** (`3,113/3,113` hashes verified via SHA-256 in `data/runs/part_a_v2/`). `DISC-02` is **resolved** via traceable Checkpoint E.2 addendum.
- **Part B (Real-World Corpus Evaluation):** **`ACCEPTED WITH DOCUMENTED LIMITATIONS`** ([part_b_part_c_complete_acceptance_report.md](file:///home/gjaya/gamut/reports/part_b_part_c_complete_acceptance_report.md)). `653` imported workflows (`650` eligible `MIT`/`Apache-2.0` across `30` repos, `3` invalid, `156` valid with `has_unresolved_local_refs`), `Experiment #21` (`5,200` canonical executions, `10,158` findings, `256/256` jobs, `358/358` raw `<hash>.json` files SHA-256 verified), and `180` Gemini advisory assessments (`99` completed: `72` `true_positive`, `26` `false_alarm`, `1` `unclear`; `81` failed: `75` HTTP `429`, `5` HTTP `503`, `1` timeout). `PBC-01` (cross-experiment double-count) and `PBC-04` (failure breakdown) are **fixed and verified**.
- **Part C (AI-Assisted Analysis):** **`ACCEPTED WITH DOCUMENTED LIMITATIONS`**. All `§10` AI endpoints (`/api/v1/ai/{status,narrative,why-missed,filter,cluster,mapping-draft,calls/{id}}`) enforce `UNTRUSTED_DATA_JSON=` framing, secret redaction, deterministic number checking (`422` on invented numbers), and `0` mutations to benchmark ground truth. `PBC-02` and `PBC-03` are **fixed and verified**.

**Key Remaining Limitations (Cannot Be Resolved by Code Alone):**
1. **`§6.10` / `§27.1` Part A Human Review:** Single-author `60/60` examination + advisory AI only; `R1`/`R2` independent human reviewers unavailable; no human Cohen's kappa.
2. **`§8.3` / `§27.2` Part B Human Precision:** `finding_label = 0`; human precision and Cohen's kappa not established (AI advisory labels are non-equivalent).
3. **`§8.3` Corpus Size:** `650` eligible workflows vs `~1,500` target (`850` shortfall from `GAP-02` unauthenticated GitHub rate limits).
4. **`DEF-01` Live DB Triggers:** Verified in `gamut_test`, pending separate authorization for live `gamut`.
5. **`DEF-05` Frozen Historical `T1` Spans:** `25/25` `Experiment #3` `T1` cases retain legacy spans (`<=49` lines; `105` simulated mutant match shifts in read-only sensitivity analysis).

---

## 2. Authoritative Plan Verification & Scope

- **File:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
- **SHA-256:** `67933aa8f828318a718f67e1c2e9eaf14ff94ea4a54a7fab3a2680baf7007590` (**MATCH**)
- **Sections Covered:** `§§0–27.3` (Rules, Context, RQs, Scope, Scanners, Part A `§6.1–6.11`, Weakness Classes `§7`, Part B `§8.1–8.5`, Licensing `§9`, Part C `§10`, Architecture & Stack `§§11–14`, Dashboard `§15`, Safety & Reproducibility `§§16–18`, Deferred/Open/Build Order `§§19–21`, Claims & Threats `§22`, API `§23`, Scanner Config `§24`, Cross-File Bundles `§25`, Ethics `§26`, Audit Tooling `§27`).

---

## 3. Chronological Implementation History

1. **Phases 0–4 (Foundation, Probes, Mutation Engine, Execution, Matching/Metrics):** Established `Python 3.13` + `FastAPI` + `PostgreSQL 16` (`alembic` `413b93f6b257`, `85070695e5ac`), offline Docker adapters (`--network=none`) for 8 pinned scanners (`scanners.lock`), 14 mutation operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`), safe-YAML/schema/predicate validators, differential matcher (`overlap`, `lines_2`, `lines_5`, `whole_step`), Wilson & cluster-bootstrap intervals.
2. **Phase 5 Part A (`part_a` v1 -> `part_a_v2`, Checkpoints A–G, E.1/E.2):** Remediated v1 -> `part_a_v2` (`57` bases, `300` cases, `Experiment #3` `7,200` executions); implemented Approach D `resolve_whole_step_range` (Checkpoint E.2, `results/part_a_v2_metrics_e2.json`); completed 60-case blinded AI advisory review (Checkpoint F) + single-author human inspection (Checkpoint G, `docs/phase5_protocol_addendum_v1.md`).
3. **Phases 6–9 (Dashboard, Part B, Lab/Uploads, AI Insights):** Implemented React/Vite/TS dashboard (`App.tsx`), Part B schema (`b2e4c19a7f01`), Lab/Uploads migrations (`c3f9a12d4e80`, `d4a1b2c3e5f6` on `gamut_test`), automatic `WorkerManager` lifespan, Part C AI endpoints (`src/gamut/api/ai.py`, `service.py`, `number_check.py`) with `UNTRUSTED_DATA_JSON=` framing and native Gemini provider.
4. **Stabilization, Publication Copy & Part B Expansion (Steps 1–8):** Isolated `gamut_app` vs `gamut_app_test`; created sanitized `/home/gjaya/gamut_github_publication`; expanded Part B corpus (`#7 -> #15 -> #16 -> #21`: `650` eligible workflows, `5,200` canonical executions, `10,158` findings); executed Step 5 Gemini advisory review (`e5f6a7b8c9d0` on `gamut`: `180` rows, `99` completed, `81` failed).
5. **Final Audits & Remediations (`DEF-01`–`09`, `DISC-01`–`02`, `PBC-01`–`04`):** Closed `DEF-01`–`09` (`part_a_final_acceptance_report.md`); closed `DISC-01` (`3,113/3,113` hashes verified in `data/runs/part_a_v2/`); resolved `DISC-02` (E.2 addendum in `docs/phase5_v2_matching_and_sensitivity_report.md`); fixed and verified `PBC-01`–`PBC-04` (`part_b_part_c_complete_acceptance_report.md`).

---

## 4. Implemented System Architecture

- **Verified Tech Stack Versions:** Python `>=3.13,<3.14` (`3.13.18` in `.venv`), FastAPI `>=0.115,<1.0` (`0.4.0` app), SQLAlchemy `>=2.0,<3.0`, Alembic `>=1.14,<2.0`, Pydantic `>=2.9,<3.0`, `psycopg[binary]>=3.2,<4.0`, `httpx>=0.27,<1.0`, `ruamel.yaml>=0.18,<1.0`, `pyyaml>=6.0,<7.0`, `jsonschema>=4.23,<5.0`, PostgreSQL `16` (`127.0.0.1:5433`), React `^18.3.1`, TypeScript `^5.6.3`, Vite `^5.4.11`, Playwright `^1.66.0`.

```mermaid
flowchart LR
    UI["React 18 + Vite UI (8 Tabs)"] -->|"HTTP JSON /api/v1/*"| API["FastAPI App (9 Routers)"]
    API -->|"SQLAlchemy + gamut_app"| DB["PostgreSQL 16 (gamut / gamut_test)"]
    API -->|"Lifespan"| WM["WorkerManager (GAMUT_AUTO_WORKER)"]
    WM -->|"SKIP LOCKED Jobs"| DB
    WM -->|"--network=none --cap-drop=ALL"| DK["8 Pinned Docker Scanners (scanners.lock)"]
    DK -->|"Redacted Raw Outputs"| FS["data/runs/ (Part A & Part B)"]
    API -->|"Optional + UNTRUSTED_DATA_JSON"| AI["AI Provider (Ollama / OpenAI / Gemini)"]
```

- **Data Flows:**
  - **Part A:** `workflow (part='A')` -> `harden` + `mutate` -> `variant (hardened/mutant/twin)` + `"case"` -> `execution` (`Exp #3`) -> `finding` -> `match` (`overlap`, `lines_2`, `lines_5`, `whole_step`) -> `metrics` (`wilson_interval`, `cluster_bootstrap_recall`).
  - **Part B:** `workflow (part='B')` -> `variant (original)` -> `execution` (`Exp #21`) -> `finding` (`10,158`) -> `compute_part_b_metrics` (`resolve_part_b_experiment_id`) + `ai_advisory_assessment` (`180` rows, isolated from `finding_label`).
  - **Part C:** Read-only queries -> `redact_secrets` + `sanitize_untrusted_text` -> AI provider -> `verify_narrative_numbers` / schema validation -> `ai_call` audit log.

---

## 5. Implemented User-Facing Functionality Inventory (8 Tabs / §15 7 Areas)

| Tab / UI Area (`App.tsx`) | §15 Area | Primary API Endpoints | Frontend File | Key Interactions |
|---|---|---|---|---|
| **Guide** | Area 1 (Guide) | `/api/v1/part-a/guide-summary`, `/api/v1/scanners/capabilities` | `GuideTab.tsx` | Methodology walkthrough, status legend, capability matrix |
| **Benchmark (Part A)** | Area 2 (Benchmark) | `/api/v1/metrics/benchmark`, `/api/v1/cases`, `/api/v1/cases/{id}` | `BenchmarkPartATab.tsx`, `YamlCompareViewer.tsx` | Tolerance switcher, master-detail case & YAML diff inspection |
| **Scanners** | Area 3 (Scanners) | `/api/v1/metrics/benchmark`, `/api/v1/scanners/capabilities`, `/api/v1/part-a/scanner-execution-stats` | `ScannersTab.tsx` | Capability heatmap, recall CIs, runtime, Jaccard overlap |
| **Audit & Quality** | Area 4 (Audit) | `/api/v1/audit/summary`, `/api/v1/audit/queue` | `AuditQualityTab.tsx` | 60-case audit sample inspection & protocol deviation view |
| **v1 vs v2** | *(Part A Enhancement)* | `/api/v1/part-a/v1-vs-v2` | `V1VsV2Tab.tsx` | Remediation lineage & frozen manifest comparison |
| **Corpus (Part B)** | Area 5 (Corpus) | `/api/v1/corpus/overview`, `/api/v1/corpus/workflows`, `/api/v1/corpus/workflows/{id}` | `CorpusPartBTab.tsx` | Paginated workflow explorer, unresolved-ref warnings, findings |
| **Lab & Uploads** | Area 6 (Lab/Uploads) | `/api/v1/lab/*`, `/api/v1/uploads*`, `/api/v1/experiments*` | `LabTab.tsx` | Case/operator preview, custom edits, sandboxed uploads, async scans |
| **AI Insights** | Area 7 (AI Insights) | `/api/v1/ai/{status,narrative,why-missed,filter,cluster,mapping-draft}`, `/api/v1/workflows/filter` | `AiInsightsTab.tsx` | Narratives (with number check), why-missed, editable filters, clustering, mapping drafts |

---

## 6. Methodological Deviations Summary

1. **Part A Human Audit (`§6.10` / `§27.1`) — Documented Deviation:** `R1`/`R2` independent humans unavailable; replaced by 60-case blinded AI advisory review + single-author `60/60` `Yes/Yes/Yes` inspection (`docs/phase5_protocol_addendum_v1.md`). No human Cohen's kappa claimed.
2. **Part B Finding Precision (`§8.3` / `§27.2`) — Approved Amendment (`finding_label = 0`):** Owner-approved `part_b_amendment_2026_12_15` executed `180` Gemini advisory assessments (`99` completed, `81` failed) in `ai_advisory_assessment`. Does **not** replace `finding_label` (`0` rows) or establish human precision/kappa.
3. **Part B Corpus Size (`§8.3`) — Dataset Shortfall:** `650` eligible workflows vs `~1,500` target (`850` shortfall due to `GAP-02` unauthenticated GitHub rate limits on `320` repos).
4. **Live DB Trigger Deployment (`§6.8`, `DEF-01`) — Pending Authorization:** `triggers.sql` parity (`_gamut_normalise_match_path`, `'skipped'`) applied to `gamut_test`, intentionally held back from `gamut`.
5. **Historical `T1` Spans (`§6.5`, `DEF-05`) — Frozen Baseline:** `25/25` `Experiment #3` `T1` cases retain legacy spans (`<=49` lines); `engine.py` fixed for future cases.
6. **Phase 10 Optional Work (`§21`) — Deferred:** `RQ3` robustness variants, extra classes, and `LLM-baseline` deferred per §21 scope control.

---

## 7. Testing & Verification Matrix (Separated by Suite)

| Suite / Check | Purpose | DB / Env | Mocks / Live | Latest Verified Result | What It Establishes / Does Not Establish |
|---|---|---|---|---|---|
| Part B/C Remediation (`tests/test_part_b_part_c_remediation.py` + 6 suites) | `PBC-01/02/03`, Part B, AI Insights, Gemini, Dashboard API | `gamut_test` | Mocked AI, no Docker | **`38 passed, 2 warnings in 10.54s`** | Verifies DB integration, metric isolation, clustering dedup, number check; does **not** prove live Gemini API |
| Part A Non-Docker Suite (`reports/part_a_defect_correction_and_verification_report.md`) | `DEF-01`–`09` & Part A phases | `gamut_test` | Mocked scanners, 2 Docker deselected | **`147 passed, 2 deselected`** | Verifies Part A logic & `DEF-01` trigger parity on `gamut_test`; does **not** prove live Docker execution |
| Live Docker Scanner Suites (`test_phase1_probes.py`, `test_phase3_real_scanners.py`) | Real container execution | Docker | Real containers | **Not run in latest cycle** | Historical Exp `#3` (`7,200`) & `#21` (`5,200`) prove prior execution |
| Ruff & Frontend Build | Static lint, TS types, Vite bundle | Local | Deterministic | **`All checks passed!` / `✓ built in 634ms`** | Proves syntax/types/bundling; does **not** prove browser runtime UX |
| Playwright E2E (`frontend/tests/e2e/`) | Browser dashboard & Lab checks | Local UI+API | Read-only / Lab test | `GAP-03` closed (`gap03_playwright_cli_issue_closure_report.md`) | Browser smoke coverage; full visual polish pending |
| Read-Only Audits & Preservation (`audit_preservation.py`, `DISC-01`) | Hashes, DB counts, raw evidence | `gamut` (RO) | Real DB & disk | **`5/5` protected hashes `MATCH`; `3,113/3,113` Exp `#3` & `358/358` Exp `#21` raw hashes verified** | Proves data & cryptographic integrity |

---

## 8. Companion Deliverables

1. [GAMUT_PLAN_COMPLIANCE_MATRIX.md](file:///home/gjaya/gamut/reports/GAMUT_PLAN_COMPLIANCE_MATRIX.md) — Section-by-section normative traceability matrix (`PASS`, `PARTIAL`, `DEVIATION`, `NOT IMPLEMENTED`, `UNVERIFIED`, `DEFERRED`).
2. [GAMUT_GAP_AND_READINESS_REGISTER.md](file:///home/gjaya/gamut/reports/GAMUT_GAP_AND_READINESS_REGISTER.md) — Prioritized gaps (Categories A–G) and UI polishing readiness baseline across all 7 §15 areas (+ `v1 vs v2`).
3. [GAMUT_CLAUDE_EVALUATION_GUIDE.md](file:///home/gjaya/gamut/reports/GAMUT_CLAUDE_EVALUATION_GUIDE.md) — Independent evaluation protocol and challenge checklist for Claude.
4. [GAMUT_RESEARCH_PAPER_READINESS.md](file:///home/gjaya/gamut/reports/GAMUT_RESEARCH_PAPER_READINESS.md) — RQ1–RQ3 validity assessment, paper-readiness audit, and proposed manuscript structure.
