# GAMuT — Part A Final Acceptance Report

**Project:** GAMuT
**Scope:** Part A — Controlled Ground-Truth Evaluation (`part_a_v2`, `Experiment #3`)
**Updated:** 2026-12-15 (Audit Closure: `DISC-01` Closed, `DISC-02` Corrected)
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md` (SHA-256 `67933aa8f828318a718f67e1c2e9eaf14ff94ea4a54a7fab3a2680baf7007590`, preserved unchanged)
**Final Verdict:** **`ACCEPTED WITH DOCUMENTED LIMITATIONS`**

---

## A. Executive Verdict

**`ACCEPTED WITH DOCUMENTED LIMITATIONS`**

This final closeout reconciles:
1. **Original Phase 5 & Part A Acceptance (`DEF-01`–`DEF-09` remediation & independent audit):** `reports/part_a_final_independent_remediation_audit.md`.
2. **Independent Part A Benchmark Correctness Audit:** `reports/part_a_independent_correctness_audit.md` (`0` arithmetic or matching discrepancies across all `40` scanner×class cells and `4` tolerances).
3. **Step 1 `DISC-01` Raw Evidence Provenance Investigation:** `reports/part_a_disc01_raw_evidence_provenance_investigation.md` & `results/part_a_disc01_missing_evidence_inventory.json` (**`CLOSED — ALL MISSING EVIDENCE RECOVERED AND VERIFIED`**; all `2,056` hashes absent from top-level `data/runs/` are present and SHA-256 verified under `data/runs/part_a_v2/`).
4. **Step 2 `DISC-02` Documentation Correction:** `docs/phase5_v2_matching_and_sensitivity_report.md` updated with a traceable **Checkpoint E.2 Correction Addendum** superseding Checkpoint E `whole_step` figures (`3/9/0/1,138 = 1,150`) with accepted Checkpoint E.2 figures (`615/301/30/1,138 = 2,084`; `9,284` total `match` rows).

Acceptance is **WITH DOCUMENTED LIMITATIONS** because the `§6.10` / `§27.1` two-independent-human-reviewer protocol was not met, `DEF-05` historical `Experiment #3` `T1` multi-hunk spans remain frozen, and live `gamut` SQL triggers await separate deployment authorization.

---

## B. Requirement Traceability Matrix (Authoritative Plan)

| Plan Section | Requirement | Implementation / Evidence | Verification Status | Remaining Limitation |
|---|---|---|---|---|
| **§6.1** | Base workflow selection & eligibility | `57` valid Part A base workflows across `32` repos (`data/bases/part_a_v2_manifest.json`, DB `workflow WHERE part='A'`) | **Verified** | Selection skewed to large OSS repos (`32` repos) |
| **§6.3** | Deterministic hardening & safe-twin controls | `300` `(hardened, mutant, twin)` triplets; `0` spurious detections on safe twins across all `4` tolerances | **Verified** | Canonical operator ceiling effect (`§22`) |
| **§6.4** | Independent safe-YAML, schema & predicate validation | `300` accepted cases (`12` excluded in `part_a_v2_manifest.json`); `DEF-06`/`DEF-07` fixes verified on `gamut_test` | **Verified** | Validator/hardening shared assumptions (`§22`) |
| **§6.5** | Ground-truth record completeness | All `300` DB `"case"` rows linked to `workflow_id`, `class`, `operator_id`, `line_start..line_end`, `hardened/mutant/twin` variants | **Verified** | `DEF-05`: `25` historical `T1` cases retain legacy span (`<=49` lines) |
| **§6.6** | Frozen scanner capability table | `truth/capability.yaml` (`40` cells: `14` `yes`, `18` `no`, `8` `partial`; SHA-256 matched); `0` mismatches vs `unsupported` outcomes | **Verified** | `18/40` cells unsupported (`6/8` permissions, `4/8` secrets) |
| **§6.7** | Execution status semantics & raw output | `7,200` canonical executions (`2,737` with findings, `4,463` zero findings, `0` failed/timed out); `3,113/3,113` hashes SHA-256 verified in `data/runs/part_a_v2/` (`DISC-01` closed) | **Verified** | Storage split (`data/runs/` vs `data/runs/part_a_v2/`) |
| **§6.8** | Normalization & differential matching | `9,284` `match` rows (`overlap`, `lines_2`, `lines_5`, `whole_step` E.2); `DEF-01` trigger parity verified in `gamut_test` | **Verified** | Live `gamut` SQL triggers remain pre-`DEF-01` pending authorization |
| **§6.9** | Recall, Wilson 95% CIs & cluster bootstrap | Exact parity across DB, `results/part_a_v2_metrics_e2.json`, and `/api/v1/metrics/benchmark?replicates=1000` (`0` diffs across `40` cells) | **Verified** | Modest per-class denominators (`30`–`76` cases) |
| **§6.10** | Two-independent-human-reviewer audit | Single-author `60/60` `Yes/Yes/Yes` examination + 60-case blinded AI advisory review (`seed = 42`; `docs/phase5_protocol_addendum_v1.md`) | **Deviation Documented** | R1/R2 independent humans unavailable; no human Cohen's kappa |
| **§17** | Reproducibility & frozen artifacts | `5/5` protected SHA-256 hashes verified; `Experiment #3` & `scanners.lock` preserved unchanged | **Verified** | `gamut` triggers & `T1` historical spans frozen |
| **§18** | Testing & acceptance gates | Non-Docker backend suite (`147 passed, 2 deselected` on `gamut_test`), Ruff, TypeScript/Vite build, live API read-only checks | **Verified (Partial)** | Live Docker scanner tests deselected during remediation |
| **§22** | Claims to avoid & threats to validity | Complete §22 threat list & prohibited claims retained in Section K & L | **Verified** | Inherent benchmark limitations remain |
| **§26** | Ethics, licensing & secret redaction | Permissive licenses only (`DEF-08` aligned); `DEF-02` recursive secret redaction in `metadata.json`; raw evidence redacted | **Verified** | Restricted paths excluded from `gamut_github_publication` |
| **§27.1** | Part A audit protocol compliance | Protocol deviation formally documented in `docs/phase5_protocol_addendum_v1.md` | **Deviation Documented** | Original dual-reviewer protocol not satisfied |
| **§27.3** | Data & provenance traceability | `part_a_v2_manifest.json`, `part_a_v2_metrics_e2.json`, `part_a_disc01_missing_evidence_inventory.json`, `part_a_independent_correctness_audit.md` | **Verified** | None |

---

## C. Population & Ground Truth

- **Base Workflows (`workflow WHERE part = 'A'`):** `57` total, `57` valid, `32` distinct `source_repo` values.
- **Accepted Cases (`part_a_v2_manifest.json` & DB `"case"`):** `300` accepted (`review_status = 'accepted'`), `12` excluded in manifest.
- **Class Distribution (`300` cases):** `excessive_permissions` `76`, `unpinned_dependencies` `70`, `secrets_exposure` `67`, `injection` `57`, `privileged_triggers` `30`.
- **Variants in `Experiment #3`:** `300` `hardened`, `300` `mutant`, `300` `twin` (`900` scanned variants; `1,200` total including `300` originals).

---

## D. Scanner Capability & Rule Mappings

- **Active Pinned Scanners (`8`, `scanners.lock`):** `actionlint 1.7.12`, `gitleaks 8.30.1`, `octoscan 0.1.7`, `poutine 1.1.6`, `scharf 1.4.2`, `scorecard 5.7.0`, `semgrep 1.188.0`, `zizmor 1.33.1`.
- **Capability Matrix (`truth/capability.yaml`):** `40` `(scanner, weakness_class)` capability cells (`14` `yes`, `18` `no`, `8` `partial`). Every `level == 'no'` cell aligns with `match.outcome == 'unsupported'` (`1,138` rows per tolerance; `0` mismatches).
- **Rule Mappings (`truth/rule_mappings/`):** `9` YAML mapping files (the `8` active scanners plus retired `frizbee.yaml`), each mapping individual scanner rule IDs to the `5` core weakness classes. In `Experiment #3`, `5,652` findings carry a `mapped_class` and `2,225` carry `mapped_class IS NULL` (findings outside the 5 classes).

---

## E. Execution & Raw Evidence (`DISC-01` Disposition)

- **Executions (`Experiment #3`):** `7,200` canonical executions (`2,737` `completed_with_findings`, `4,463` `completed_zero_findings`, `0` failed, `0` timed out, `0` duplicate).
- **Findings:** `7,877` findings (`0` orphans).
- **`DISC-01` Disposition (`CLOSED — ALL MISSING EVIDENCE RECOVERED AND VERIFIED`):**
  - The prior audit (`DISC-01`) flagged `2,056` of `3,113` distinct `raw_output_hash` entries as absent from top-level `data/runs/<hash>/`.
  - Step 1 (`reports/part_a_disc01_raw_evidence_provenance_investigation.md`, `results/part_a_disc01_missing_evidence_inventory.json`) established that **all `3,113` distinct `raw_output_hash` directories (`7,200/7,200` executions) are present under `data/runs/part_a_v2/<hash>/`**, including all `2,056` previously flagged entries (`scorecard: 900`, `semgrep: 900`, `poutine: 90`, `octoscan: 57`, `zizmor: 54`, `actionlint: 31`, `scharf: 24`).
  - All `2,056` directories passed independent SHA-256 verification against `_canonical_payload_bytes` (`0` mismatches) and `metadata.json` provenance verification (`RECOVERED_VERIFIED: 2,056`).

---

## F. Matching & Metrics (`DISC-02` Disposition)

- **`DISC-02` Disposition (`RESOLVED`):** `docs/phase5_v2_matching_and_sensitivity_report.md` has been updated with a traceable **Checkpoint E.2 Correction Addendum** superseding Checkpoint E `whole_step` counts (`3/9/0/1,138 = 1,150`; `8,350` total rows) with verified Checkpoint E.2 counts (`615/301/30/1,138 = 2,084`; `9,284` total rows).
- **Verified Outcomes & Metrics (`gamut` DB = `results/part_a_v2_metrics_e2.json` = `/api/v1/metrics/benchmark?replicates=1000`):**

| Tolerance | `correct_detection` | `missed` | `wrong_location` | `unsupported` | `spurious_on_twin` | Total Rows | Pooled Recall (`tp/denom`) | Wilson 95% CI | Safe-Twin Control |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `overlap` | `794` | `438` | `30` | `1,138` | `0` | `2,400` | `0.6292` (`794/1,262`) | `[0.6022, 0.6554]` | `1,262/1,262` |
| `lines_2` | `817` | `439` | `6` | `1,138` | `0` | `2,400` | `0.6474` (`817/1,262`) | `[0.6206, 0.6733]` | `1,262/1,262` |
| `lines_5` | `816` | `444` | `2` | `1,138` | `0` | `2,400` | `0.6466` (`816/1,262`) | `[0.6198, 0.6725]` | `1,262/1,262` |
| `whole_step` (E.2) | `615` | `301` | `30` | `1,138` | `0` | `2,084` | `0.6501` (`615/946`) | `[0.6192, 0.6798]` | `946/946` |

- **Cell-Level Parity:** All `40` `(scanner, class)` cells across all `4` tolerances match `0` discrepancies on `tp`, `fn`, `denominator`, `recall`, Wilson 95% CIs (`z = 1.96`), and cluster-bootstrap 95% CIs (`seed = 42`, `replicates = 1000`, clustered by `workflow_id`).

---

## G. Human-Review Deviation (§6.10 & §27.1)

> Phase 5 used an AI-assisted technical review process with single-author human examination and adjudication because independent human reviewers were unavailable. This is a documented deviation from the original two-independent-human-reviewer protocol. Human inter-reviewer agreement and Cohen's kappa were not established. AI reviews were advisory and were not treated as independent human ground-truth labels.

The original `§6.10` and `§27.1` requirement (two independent human reviewers `R1`/`R2` plus `R3` tie-break) was **not** fully satisfied; no human Cohen's kappa is claimed (`docs/phase5_protocol_addendum_v1.md`).

---

## H. `DEF-01` through `DEF-09` Traceability

| ID | Original Defect | Correction / Disposition | Verification & Test Evidence | DB Scope | Remaining Limitation |
|---|---|---|---|---|---|
| **DEF-01** | `triggers.sql` lacked `normalise_match_path` parity, fell back to `line_start..line_end` for `whole_step`, omitted `'skipped'` | Fixed in `src/gamut/db/sql/triggers.sql` | `tests/test_phase4_db_and_api.py::test_sql_trigger_parity_with_python_matcher`; verified in `gamut_test` `pg_proc` | Applied to `gamut_test`; **`gamut` unchanged** | Live `gamut` triggers await separate authorization |
| **DEF-02** | `store_raw_evidence` wrote unredacted `meta` to `metadata.json` | Fixed (`_redact_value`) in `src/gamut/runs/evidence.py` | `tests/test_phase3_adapters_and_normalise.py::test_raw_evidence_metadata_redacts_argv_env_and_error` | N/A | None |
| **DEF-03** | Frontend requested `replicates=200` instead of `1000` | Fixed in `BenchmarkPartATab.tsx` & `ScannersTab.tsx` | `npx tsc --noEmit && npm run build`; live API `200` | Read-only | None |
| **DEF-04** | `ScannersTab.tsx` mixed Part B / plotted `null` as `0%`; `AuditQualityTab.tsx` & `V1VsV2Tab.tsx` hardcoded fallbacks | Fixed in all 3 TSX components | `npx tsc --noEmit && npm run build` | Read-only | None |
| **DEF-05** | `_changed_line_span` spanned `min..max` across multi-hunk diffs (`T1`) | Fixed in `src/gamut/mutate/engine.py`; historical Exp `#3` frozen (`105` simulated shifts: `50` `overlap`, `30` `lines_2`, `25` `lines_5`) | `tests/test_phase2_mutation_engine.py::test_changed_line_span_handles_single_multi_adjacent_noop_and_boundary` | `gamut` Exp `#3` preserved unchanged | `25/25` historical `T1` cases retain legacy span (`<=49` lines) |
| **DEF-06** | `I2`/`S1` hardening, `T1/T2` `on:`/`with:`, `U3` dict `container` edge cases | Fixed in `transforms.py`, `registry.py` | `tests/test_phase2_mutation_engine.py::test_def06_harden_and_mutate_edge_cases` | N/A | None |
| **DEF-07** | `_is_context_valid_for_triggers` defaulted `True`; `S3` broad substring check | Fixed in `src/gamut/validate/predicates.py` | `tests/test_phase2_mutation_engine.py::test_def07_s3_same_line_heredoc_and_context_trigger_validation` | N/A | None |
| **DEF-08** | YAML `True -> "on"` in `_canonicalize`; license allowlist mismatch | Fixed in `provenance.py` & `v2_validate.py` | `tests/test_phase5_v2_remediation.py::test_def08_provenance_on_key_and_license_allowlist_alignment` | N/A | None |
| **DEF-09** | `ScannersTab.tsx` ignored `!sRes.ok` and swallowed `disagreements` errors | Fixed in `ScannersTab.tsx` | `npx tsc --noEmit && npm run build` | Read-only | None |

---

## I. Testing & Verification

- **Remediation Suite (`gamut_test`, non-Docker):** `147 passed, 2 deselected, 2 warnings in 71.77s` (`reports/part_a_defect_correction_and_verification_report.md`). Live Docker scanner tests (`tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`) were **not** executed under the no-scanner-execution constraint.
- **Audit & Closure Read-Only Verification:**
  - Independent SQL & Python metric/CI recomputation (`gamut` `Experiment #3`, `40` cells × `4` tolerances).
  - Independent SHA-256 verification of all `2,056` `DISC-01` raw evidence directories in `data/runs/part_a_v2/` (`0` mismatches) + JSON validation of `results/part_a_disc01_missing_evidence_inventory.json`.
  - Live in-process FastAPI `TestClient` `GET /api/v1/metrics/benchmark?tolerance={overlap,lines_2,lines_5,whole_step}&replicates=1000` (`200` OK).
  - `git diff --check` and protected SHA-256 verification.

---

## J. Preservation Verification

- **Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` SHA-256 `67933aa8f828318a718f67e1c2e9eaf14ff94ea4a54a7fab3a2680baf7007590` (**UNCHANGED**).
- **Protected Artifacts (`5/5` MATCH):**
  - `scanners.lock`: `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81`
  - `truth/capability.yaml`: `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d`
  - `data/bases/part_a_manifest.json`: `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`
  - `data/bases/part_a_v2_manifest.json`: `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b`
  - `results/part_a_v2_metrics_e2.json`: `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c`
- **Database (`gamut`):** Preserved unchanged (`workflow=710`, `case=312`, `variant=1891`, `experiment=19`, `execution=16047`, `finding=25429`, `match=9284`; live triggers unchanged).
- **Publication Repository (`/home/gjaya/gamut_github_publication`):** Clean and untouched.

---

## K. Threats to Validity (§22)

1. Seeded mutations in hardened bases are synthetic weaknesses, not discovered real-world CVEs.
2. Canonical operator ceiling effects may inflate recall on textbook patterns.
3. Hardening/validator predicates may share assumptions with evaluated scanners.
4. Repository selection bias toward `32` large open-source / big-tech repositories.
5. Scanners ran with pinned default/vendored configurations (`scanners.lock`), not org-specific tuning.
6. Results apply strictly to pinned scanner versions (`scharf 1.4.2` replacing `frizbee`, vendored Semgrep rules).
7. Tolerance sensitivity across `overlap`, `lines_2`, `lines_5`, and `whole_step` (amplified by `DEF-05` frozen `T1` spans).
8. Modest per-class denominators (`30`–`76` cases).
9. Within-base cluster correlation across cases from the same workflow (mitigated via cluster bootstrap, not eliminated).
10. Thin evaluator coverage for `excessive_permissions` (`6/8` unsupported) and `secrets_exposure` (`4/8` unsupported).
11. `§6.10` / `§27.1` human-review deviation (single-author + advisory AI only; no independent human Cohen's kappa).

---

## L. Final Claims (Permitted vs. Avoided)

- **Permitted Claims:** Exact per-scanner and per-class recall with Wilson 95% and cluster-bootstrap CIs on `300` `part_a_v2` synthetic benchmark cases across `8` pinned scanners (`Experiment #3`), safe-twin control behavior (`0` spurious detections), and tolerance sensitivity across `overlap`, `lines_2`, `lines_5`, and `whole_step` (E.2), subject to documented limitations.
- **Claims Explicitly Avoided (§22):** No claims of *"first benchmark"*, real-world vulnerability *"accuracy"* or *"false-positive rate"*, single combined scanner rankings, *"statistically significant"* differences on small strata, *"real-world CVEs"* for synthetic mutants, `100%` without denominators, *"live monitoring"*, or two-reviewer human Cohen's kappa.
