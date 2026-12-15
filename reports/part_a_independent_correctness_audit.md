# GAMuT — Independent Part A Benchmark Results Correctness Audit

**Audit Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut` (branch `master` @ `97b8857`)
**Database Audited:** `gamut` (`127.0.0.1:5433`, `Experiment #3`)
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md` (unmodified)
**Final Audit Verdict:** **PASS WITH DOCUMENTED LIMITATIONS**

---

## 1. Executive Verdict

Independent, read-only recomputation from the live `gamut` PostgreSQL database, ground-truth manifests, capability/rule-mapping YAML files, raw execution directories on disk, `results/part_a_v2_metrics_e2.json`, and live FastAPI `/api/v1/metrics/benchmark` responses confirms that **all Part A (`Experiment #3`, `part_a_v2`) benchmark counts, differential match outcomes, per-scanner and per-class recall denominators, Wilson 95% confidence intervals, cluster-bootstrap 95% confidence intervals, and safe-twin control pass rates are arithmetically and structurally consistent (`0` discrepancies across all `40` scanner×class cells and all `4` tolerances).**

Two non-arithmetic gaps were identified and are recorded in the Discrepancy Register (§12):
1. **Incomplete On-Disk Raw Output Archive (Major — Evidence Auditability):** `2,056` of `3,113` distinct `raw_output_hash` values in `Experiment #3` (`2,056` of `7,200` executions, including `900/900` `scorecard` and `900/900` `semgrep`) do not have a corresponding `data/runs/<raw_output_hash>/` directory on disk. All `1,057` distinct hashes present on disk (`5,144` executions) passed independent SHA-256 verification (`0` mismatches).
2. **Stale Pre-E.2 Table in One Secondary Report (Minor — Documentation Consistency):** `docs/phase5_v2_matching_and_sensitivity_report.md` still lists Checkpoint E pre-E.2 `whole_step` counts (`3` `correct_detection`, `9` `missed`, `1,150` rows; `8,350` total `match` rows) rather than the accepted Checkpoint E.2 counts (`615` `correct_detection`, `301` `missed`, `30` `wrong_location`, `2,084` rows; `9,284` total `match` rows).

Preserved research-validity limitations (`DEF-05` frozen `T1` multi-hunk spans and the `§6.10` single-author human audit deviation) remain accurately disclosed in existing acceptance and research reports.

---

## 2. Audit Scope

- **Scope:** GAMuT Part A (`part_a_v2`, `Experiment #3`), strictly read-only.
- **Included:** Base workflows (`part = 'A'`), accepted/excluded cases (`data/bases/part_a_v2_manifest.json` and DB `"case"`), variants (`hardened`, `mutant`, `twin`), scanner lock and capability/rule mappings (`scanners.lock`, `truth/capability.yaml`, `truth/rule_mappings/*.yaml`), `Experiment #3` executions (`7,200`), on-disk raw output directories (`data/runs/<sha256>/`), findings (`7,877`), differential matches (`9,284`), published E.2 metrics (`results/part_a_v2_metrics_e2.json`), FastAPI benchmark endpoints (`/api/v1/metrics/benchmark`), and cross-document consistency.
- **Excluded / Untouched:** No source code, database records, Alembic migrations, protected manifests, scanner configurations, or `/home/gjaya/gamut_github_publication` were modified; no scanners were executed; Part B (`Experiment #21`) and Part C live AI calls were not altered.

---

## 3. Verification Methodology

1. **Direct SQL Verification (`gamut` DB):** Verified `SELECT current_database() == 'gamut'`, queried `workflow`, `"case"`, `variant`, `scanner`, `execution`, `finding`, and `match` tables for `experiment_id = 3`.
2. **Independent Python Recomputation:** Recomputed overall, per-scanner, and per-class TP, FN, denominator, recall, Wilson 95% CIs (`z = 1.96`), cluster-bootstrap 95% CIs (`seed = 42`, `replicates = 1000`, clustered by `workflow_id`), and `spurious_on_twin` / `twin_control` counts directly from raw `match` rows.
3. **Cryptographic & Protected-Artifact Verification:** Verified SHA-256 digests of the 5 protected files (`scanners.lock`, `truth/capability.yaml`, `data/bases/part_a_manifest.json`, `data/bases/part_a_v2_manifest.json`, `results/part_a_v2_metrics_e2.json`), live `gamut` vs `gamut_test` trigger states, and `_canonical_payload_bytes` SHA-256 digests for all on-disk `data/runs/<hash>/` directories referenced by `Experiment #3`.
4. **Live API Cross-Check:** Executed in-process FastAPI `TestClient` `GET /api/v1/metrics/benchmark?tolerance={overlap,lines_2,lines_5,whole_step}&replicates=1000` and compared field-by-field against `results/part_a_v2_metrics_e2.json` and independent DB calculations.

---

## 4. Population & Ground-Truth Reconciliation (Audit A)

| Check | Existing Reported Value | Independently Recomputed Value | Difference | Evidence | Status |
|---|---:|---:|---:|---|---|
| Part A base workflows | `57` valid (`32` repos) | `57` total, `57` valid, `32` distinct `source_repo` | `0` | DB `workflow WHERE part='A'` | PASS |
| Accepted `part_a_v2` cases | `300` (`12` excluded) | `300` accepted in DB & `part_a_v2_manifest.json` | `0` | DB `"case"` + manifest JSON | PASS |
| Distinct base workflows in Exp #3 | `57` | `57` | `0` | DB `COUNT(DISTINCT workflow_id)` | PASS |
| Class: `excessive_permissions` | `76` | `76` | `0` | DB `"case" GROUP BY class` | PASS |
| Class: `unpinned_dependencies` | `70` | `70` | `0` | DB `"case" GROUP BY class` | PASS |
| Class: `secrets_exposure` | `67` | `67` | `0` | DB `"case" GROUP BY class` | PASS |
| Class: `injection` | `57` | `57` | `0` | DB `"case" GROUP BY class` | PASS |
| Class: `privileged_triggers` | `30` | `30` | `0` | DB `"case" GROUP BY class` | PASS |
| Scanned variant kinds in Exp #3 | `300` each (`hardened`, `mutant`, `twin`) | `300` `hardened`, `300` `mutant`, `300` `twin` | `0` | DB `variant` joined to `execution` | PASS |

---

## 5. Capability & Rule-Mapping Audit (Audit B)

- **Pinned Scanners (`8`):** `actionlint 1.7.12`, `gitleaks 8.30.1`, `octoscan 0.1.7`, `poutine 1.1.6`, `scharf 1.4.2`, `scorecard 5.7.0`, `semgrep 1.188.0`, `zizmor 1.33.1`.
- **Capability Matrix (`truth/capability.yaml`):** `40` `(scanner, class)` cells (`14` `yes`, `18` `no`, `8` `partial`).
- **Unsupported Alignment:** Independent comparison of `capability.yaml` (`level == 'no'`) against `Experiment #3` `match.outcome == 'unsupported'` across all `2,400` `(case, scanner)` pairs yielded **`0` mismatches** (`1,138` `unsupported` rows per tolerance, 100% aligned).
- **Rule Mappings (`truth/rule_mappings/`):** `9` YAML files present (`8` active scanners + retired `frizbee.yaml`). In `Experiment #3`, `5,652` findings carry a `mapped_class` and `2,225` carry `mapped_class IS NULL` (findings outside the 5 benchmark weakness classes).

---

## 6. Execution & Raw-Evidence Reconciliation (Audit C)

| Check | Existing Reported Value | Independently Recomputed Value | Difference | Evidence | Status |
|---|---:|---:|---:|---|---|
| Total canonical executions (Exp #3) | `7,200` (`300 × 3 × 8`) | `7,200` (`is_canonical = true`) | `0` | DB `execution WHERE experiment_id=3` | PASS |
| `completed_with_findings` | `2,737` | `2,737` | `0` | DB `execution.status` | PASS |
| `completed_zero_findings` | `4,463` | `4,463` | `0` | DB `execution.status` | PASS |
| Failed / timed out / duplicate execs | `0` | `0` (`0` duplicates) | `0` | DB `execution` | PASS |
| On-disk `data/runs/<sha256>` verification | Protected evidence present | `1,057/3,113` distinct hashes (`5,144/7,200` execs) on disk; **`0` SHA-256 mismatches** | **`2,056` hashes (`2,056` execs) missing from `data/runs/`** | `data/runs/` vs `_canonical_payload_bytes` | **PARTIAL / GAP** |

**Missing On-Disk Raw Output Breakdown (`2,056` of `7,200` executions):**
- `scorecard`: `900 / 900` missing from `data/runs/` (`0` present)
- `semgrep`: `900 / 900` missing from `data/runs/` (`0` present)
- `poutine`: `90 / 900` missing (`810` present)
- `octoscan`: `57 / 900` missing (`843` present)
- `zizmor`: `54 / 900` missing (`846` present)
- `actionlint`: `31 / 900` missing (`869` present)
- `scharf`: `24 / 900` missing (`876` present)
- `gitleaks`: `0 / 900` missing (`900` present)

---

## 7. Finding & Differential Matching Audit (Audit D)

- **Findings:** `7,877` findings linked to `Experiment #3` executions, `0` orphaned findings.
- **Match Rows:** `9,284` total rows (`2,400` each for `overlap`, `lines_2`, `lines_5`; `2,084` for `whole_step` with `316` cross-region/non-step cases excluded per Checkpoint E.2).

| Tolerance | `correct_detection` | `missed` | `wrong_location` | `unsupported` | `spurious_on_twin` | Total | Matches `part_a_v2_metrics_e2.json` |
|---|---:|---:|---:|---:|---:|---:|---|
| `overlap` | `794` | `438` | `30` | `1,138` | `0` | `2,400` | Exact match |
| `lines_2` | `817` | `439` | `6` | `1,138` | `0` | `2,400` | Exact match |
| `lines_5` | `816` | `444` | `2` | `1,138` | `0` | `2,400` | Exact match |
| `whole_step` | `615` | `301` | `30` | `1,138` | `0` | `2,084` | Exact match |

---

## 8. Independent Metric Calculations (Audit E)

### 8.1 Overall Pooled Counts & Recall (DB vs E.2 JSON vs API)

| Tolerance | `tp` | `denominator` | `unsupported` | Pooled Recall | Wilson 95% CI | Safe-Twin Control | Status |
|---|---:|---:|---:|---:|---|---|---|
| `overlap` | `794` | `1,262` | `1,138` | `0.6292` | `[0.6022, 0.6554]` | `1,262 / 1,262` (`0` spurious) | PASS (`0` diffs) |
| `lines_2` | `817` | `1,262` | `1,138` | `0.6474` | `[0.6206, 0.6733]` | `1,262 / 1,262` (`0` spurious) | PASS (`0` diffs) |
| `lines_5` | `816` | `1,262` | `1,138` | `0.6466` | `[0.6198, 0.6725]` | `1,262 / 1,262` (`0` spurious) | PASS (`0` diffs) |
| `whole_step` | `615` | `946` | `1,138` | `0.6501` | `[0.6192, 0.6798]` | `946 / 946` (`0` spurious) | PASS (`0` diffs) |

### 8.2 Per-Scanner & Per-Class Recall (Independently Recomputed from DB)

- **`overlap` by Scanner:** `actionlint` `54/57` (`0.9474`), `scorecard` `220/233` (`0.9442`), `scharf` `66/70` (`0.9429`), `octoscan` `58/87` (`0.6667`), `semgrep` `149/224` (`0.6652`), `zizmor` `148/224` (`0.6607`), `gitleaks` `42/67` (`0.6269`), `poutine` `57/300` (`0.1900`).
- **`overlap` by Class:** `injection` `307/342` (`0.8977`), `unpinned_dependencies` `264/350` (`0.7543`), `privileged_triggers` `105/150` (`0.7000`), `excessive_permissions` `75/152` (`0.4934`), `secrets_exposure` `43/268` (`0.1604`).
- **`lines_2` by Scanner:** `actionlint` `54/57`, `gitleaks` `42/67`, `octoscan` `82/87`, `poutine` `57/300`, `scharf` `66/70`, `scorecard` `219/233`, `semgrep` `149/224`, `zizmor` `148/224`.
- **`lines_5` by Scanner:** `actionlint` `54/57`, `gitleaks` `42/67`, `octoscan` `82/87`, `poutine` `57/300`, `scharf` `66/70`, `scorecard` `218/233`, `semgrep` `149/224`, `zizmor` `148/224`.
- **`whole_step` by Scanner:** `actionlint` `54/57`, `gitleaks` `42/66`, `octoscan` `22/57`, `poutine` `57/191`, `scharf` `68/68`, `scorecard` `122/125`, `semgrep` `125/191`, `zizmor` `125/191`. (`excessive_permissions` and `privileged_triggers` are `N/A` under `whole_step` as non-step-scoped classes.)

---

## 9. Statistical-Method Verification (Audit E)

- **Cell-Level Wilson 95% CIs (`z = 1.96`):** Verified across all `40` `(scanner, class)` cells and all `4` tolerances (`0` differences > `1e-9` between independent calculation, `results/part_a_v2_metrics_e2.json`, and live API).
- **Cluster Bootstrap (`seed = 42`, `replicates = 1000`, clustered by `workflow_id`):** Independently recomputed for all evaluable cells across `overlap`; `0` cluster-count mismatches, `0` observation-count mismatches, and `0` percentile CI differences exceeding Monte Carlo tolerance (`0.03`).
- **API vs E.2 Artifact Parity:** `GET /api/v1/metrics/benchmark?tolerance={tol}&replicates=1000` returned HTTP `200` for all `4` tolerances with exact equality on `recall`, `twin_control`, `jaccard_overlap`, `sensitivity`, and `execution` against `results/part_a_v2_metrics_e2.json`.

---

## 10. Cross-Document Consistency (Audit F)

| Artifact / Source | Status | Notes |
|---|---|---|
| `results/part_a_v2_metrics_e2.json` | Consistent | Exact match with DB and live API across all 4 tolerances |
| `reports/part_a_final_acceptance_report.md` | Consistent | Accurately records `300` cases, `7,200` execs, `DEF-01`–`DEF-09`, `DEF-05` sensitivity |
| `reports/gamut_final_research_report.md` | Consistent | Accurately summarizes `part_a_v2`, `300` cases, `7,200` execs, `DEF-05`, and `§22` threats |
| `docs/phase5_v2_matching_and_sensitivity_report.md` | **Stale (Minor)** | Top table still shows pre-E.2 `whole_step` counts (`3/9/0/1,138 = 1,150`; `8,350` total) instead of accepted E.2 (`615/301/30/1,138 = 2,084`; `9,284` total) |
| Protected SHA-256 hashes & triggers | Verified | All 5 protected SHA-256 hashes match; `gamut` live triggers untouched; `gamut_github_publication` clean |

---

## 11. Scientific Limitations & §22 Threats to Validity (Audit G)

All `§22` threats to validity are present and remain binding on interpretation of Part A results:
1. Synthetic mutations on hardened bases are not real-world CVEs.
2. Canonical operator ceiling effects may inflate recall on textbook patterns.
3. Hardening/validator predicates may share assumptions with evaluated scanners.
4. Repository selection bias toward large open-source / big-tech workflows (`32` base repos).
5. Primary runs use pinned default/vendored configurations (`scanners.lock`).
6. Results apply strictly to exact pinned scanner versions (`scharf 1.4.2` replacing `frizbee`, vendored Semgrep rules).
7. Tolerance sensitivity and `DEF-05` frozen `T1` multi-hunk spans (`25` cases up to `49` lines; `105` simulated mutant match shifts in read-only sensitivity analysis).
8. Modest per-class sample sizes (`30`–`76` cases per class).
9. Cluster non-independence across cases from the same base workflow (mitigated via cluster bootstrap).
10. Thin evaluator coverage for `excessive_permissions` (`6/8` scanners unsupported) and `secrets_exposure` (`4/8` unsupported).
11. `§6.10` Ground-Truth Protocol Deviation: independent human reviewers (`R1`–`R3`) were unavailable; replaced by 60-case blinded AI advisory review (`seed = 42`) plus single-author human inspection (`60/60` `Yes/Yes/Yes`), with no human Cohen's kappa claimed.

---

## 12. Discrepancy Register

| ID | Severity | Component | Description | Impact on Published Metrics |
|---|---|---|---|---|
| `DISC-01` | **Major** | `data/runs/` raw evidence archive | `2,056` of `3,113` distinct `raw_output_hash` values in `Experiment #3` (`900` `scorecard`, `900` `semgrep`, `90` `poutine`, `57` `octoscan`, `54` `zizmor`, `31` `actionlint`, `24` `scharf`) have no `data/runs/<hash>/` directory on disk. (`1,057` present hashes / `5,144` execs passed SHA-256 verification with `0` mismatches.) | None on DB-derived metrics (`7,200` executions, `7,877` findings, `9,284` matches intact), but disk-level raw-output re-parsing is unavailable for those `2,056` executions. |
| `DISC-02` | **Minor** | `docs/phase5_v2_matching_and_sensitivity_report.md` | Lines 4 and 11 retain Checkpoint E pre-E.2 `whole_step` counts (`3/9/0/1,138 = 1,150`; `8,350` total `match` rows) instead of accepted Checkpoint E.2 counts (`615/301/30/1,138 = 2,084`; `9,284` total). | Documentation inconsistency only; `results/part_a_v2_metrics_e2.json`, DB, API, and acceptance reports reflect E.2. |

---

## 13. Unverified Items

- Root cause of why `2,056` `Experiment #3` `raw_output_hash` directories (specifically all `scorecard` and `semgrep` runs plus partial runs of 5 other scanners) are absent from `data/runs/` was not investigated beyond confirming their absence from `data/runs/` and verifying `0` SHA-256 mismatches on the `1,057` directories present.
- Sub-millisecond timing/runtime fields in `execution` were not re-benchmarked (no scanners were re-run).

---

## 14. Recommended Next Actions

1. **Archive / Locate Missing Raw Output Directories (`DISC-01`):** Determine whether the `2,056` `Experiment #3` raw output directories exist in an external backup or were pruned/not persisted for `scorecard` and `semgrep`, and document their provenance or regenerate only if explicitly authorized.
2. **Update Stale Table (`DISC-02`):** If authorized, update the summary table in `docs/phase5_v2_matching_and_sensitivity_report.md` to reference Checkpoint E.2 (`9,284` `match` rows; `whole_step` `615/301/30/1,138 = 2,084`) so all reports match `results/part_a_v2_metrics_e2.json`.
3. **Preserve Freeze:** Continue keeping `Experiment #3`, `part_a_v2_manifest.json`, `results/part_a_v2_metrics_e2.json`, and `gamut` DB triggers unchanged.
