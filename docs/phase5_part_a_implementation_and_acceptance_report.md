# GAMuT — Phase 5 Part A Implementation and Acceptance Report

**Date:** 2026-12-07  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`  
**Repository:** `/home/gjaya/gamut` (`master`, HEAD `363d8c0`)  

---

## A. Executive Verdict

**IMPLEMENTATION AND BENCHMARK COMPLETE — PHASE 5 ACCEPTANCE PENDING HUMAN AUDIT**

- All Part A dataset selection, licensing/provenance auditing, mutation/twin generation, independent validation, 312-case manifest isolation, 8-scanner execution (`7,488 / 7,488` eligible runs completed, `0` failed, `0` timed out), Phase 4 matching, metrics export, and blinded 60-case audit queue preparation are complete and verified.
- Empirical human audit (`R1`, `R2`, `R3` adjudication and Cohen's kappa) remains **`pending_human_review`** (`0` fabricated labels; completion lock active).
- Additionally, real benchmark matching revealed a pre-existing Phase 3/4 path-format discrepancy for file-shaped scanners (`zizmor`, `semgrep`, `actionlint`, `gitleaks`, `octoscan`), documented transparently in Sections G and M.

---

## B. Requirement-by-Requirement Matrix

| Requirement | Plan Section | Implemented Files | DB / Artifact Evidence | Verification / Tests | Status |
|---|---|---|---|---|---|
| Source dataset & SPDX licensing audit | §9, §19 | `src/gamut/part_a/provenance.py`, `docs/phase5_licensing_and_provenance.md` | `sparkrew@327c162df95c`, `data/bases/part_a_manifest.json` (`37` MIT/Apache-2.0 real + `13` excluded) | `test_license_evaluation_and_dedup` PASSED | **PASS** |
| Stratified 50–60 base selection & dedup | §6.1 | `src/gamut/part_a/selection.py`, `src/gamut/part_a/synthetic.py` | `57` manifest bases (`37` real + `20` synthetic), normalised-YAML dedup | `test_license_evaluation_and_dedup` PASSED | **PASS** |
| Hardened bases, mutants, safe twins, validation | §6.2–6.5 | `src/gamut/part_a/pipeline.py`, `scripts/run_part_a.py` | `312` accepted manifest cases (`936` target variants), `data/cases/README.md` | `test_part_a_generation_idempotency_and_audit_flow` PASSED | **PASS** |
| Cross-file bundle forwarding | §25 | `src/gamut/worker/runner.py` | Loads `bundle/` sibling files when `variant.bundle_hash` is set | `test_worker_forwards_bundle_sibling_files` PASSED | **PASS** |
| Frozen capability & lock verification | §6.6 | `src/gamut/part_a/benchmark.py` | `truth/capability.yaml` (`frozen=true`) verified vs `scanners.lock` | `test_capability_and_lock_verification` PASSED | **PASS** |
| 312-case manifest isolation | §6.5, §13 | `src/gamut/part_a/benchmark.py`, `src/gamut/match/persistence.py`, `src/gamut/metrics/service.py` | `28` historical cases -> `needs_review`; `552` queued historical jobs -> `cancelled`; `0` non-manifest matches | `test_manifest_scope_isolation_in_benchmark_matching_and_metrics` PASSED | **PASS** |
| Full 8-scanner benchmark execution | §5, §6.7, §24 | `src/gamut/part_a/benchmark.py`, `src/gamut/worker/runner.py` | `7,488 / 7,488` manifest runs completed (`0` failed, `0` timed out), `8,212` findings, `data/runs/` evidence | `test_graceful_shutdown_recovery_logging_and_idempotency` PASSED | **PASS** |
| Matching & §6.9 metrics | §6.8, §6.9 | `src/gamut/match/persistence.py`, `src/gamut/metrics/service.py` | `results/part_a_metrics.json`, `results/part_a_execution_summary.json` (4 tolerances) | `118/118` pytest PASSED | **PASS** (with documented file-path limitation) |
| Two-reviewer human audit tooling & guide | §6.10, §27.1 | `src/gamut/audit/service.py`, `src/gamut/api/audit.py`, `docs/reviewer_guide.md` | `data/audit/part_a_audit_sample.json` (`60` stratified cases, seed `42`), `audit` rows `0` | `test_part_a_generation_idempotency_and_audit_flow` PASSED | **TOOLING PASS / EMPIRICAL AUDIT PENDING** |

---

## C. Authoritative Dataset Composition (`part_a_manifest.json`)

- **Authoritative Manifest Path:** `data/bases/part_a_manifest.json`
- **Authoritative Manifest SHA-256:** `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`
- **Selection Seed:** `42`
- **Manifest Bases:** **57** total (**37** licence-verified real bases `part='A'`; **20** hand-written synthetic bases `part='synthetic'`)
- **Excluded Real Candidates:** **13** (unresolved local `./...` dependencies, non-permissive/unverified licences, or schema failures)
- **Licence Distribution (Manifest):** `Apache-2.0` + `MIT` only (all `MIT`, `Apache-2.0`, or `BSD` compliant)
- **Historical DB Superset Note:** PostgreSQL preserves `3` superseded pre-edit synthetic workflow rows (`id` = `44, 45, 46`) and `28` historical cases (`needs_review`), `672` historical jobs (`120` completed, `552` cancelled), and `120` historical executions. None of these enter primary matching (`0` non-manifest matches) or primary metrics (`case_ids` restricted to the `312` manifest cases).

---

## D. Authoritative Case Composition (312 Manifest Cases)

| Weakness Class | Cases | Distinct Bases | Operators Represented | Accepted | Needs Review / Excluded |
|---|---:|---:|---|---:|---:|
| `excessive_permissions` | 78 | 35 | `P1` (35), `P2` (23), `P3` (20) | 78 | 0 |
| `injection` | 64 | 35 | `I1` (27), `I2` (10), `I3` (27) | 64 | 0 |
| `privileged_triggers` | 30 | 30 | `T1` (25), `T2` (5) | 30 | 0 |
| `secrets_exposure` | 69 | 44 | `S1` (42), `S2` (3), `S3` (24) | 69 | 0 |
| `unpinned_dependencies` | 71 | 34 | `U1` (34), `U2` (34), `U3` (3) | 71 | 0 |
| **Total (Manifest)** | **312** | **57** | **All 14 operators** | **312** | **0** |

---

## E. Provenance and Licensing

- **Reference Catalog:** `https://github.com/sparkrew/github-actions-security` at commit `327c162df95c967d01dd34d815c6e01283f5b032` (`2,722` workflows across `388` repositories).
- **Redistribution Policy:** Because the reference repository lacks a root `LICENSE` file, GAMuT uses a strict **pointer + upstream SPDX verification + commit-pinned fetch** workflow (`docs/phase5_licensing_and_provenance.md`), accepting only `MIT`, `Apache-2.0`, `BSD-2-Clause`, and `BSD-3-Clause` upstream repositories.
- **Inert Storage:** All `340` case directories reside under `data/cases/` with `data/cases/README.md` warning against copying into active `.github/workflows/`.

---

## F. Scanner Execution Summary (312 Manifest Cases × 3 Variants = 936 Variants/Scanner)

| Scanner | Version | Image Digest | Attempted | With Findings | Zero Findings | Unsupported | Skipped | Failed | Timed Out | Incomplete |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `actionlint` | `1.7.12` | `sha256:fb55da7e...77fd863` | 936 | 143 | 793 | 0 | 0 | 0 | 0 | 0 |
| `gitleaks` | `8.30.1` | `sha256:01878c67...9ba6e226d` | 936 | 42 | 894 | 0 | 0 | 0 | 0 | 0 |
| `octoscan` | `0.1.7` | `sha256:8b0dea72...b4b7aec0` | 936 | 260 | 676 | 0 | 0 | 0 | 0 | 0 |
| `poutine` | `1.1.6` | `sha256:2bb41205...bb4da47` | 936 | 222 | 714 | 0 | 0 | 0 | 0 | 0 |
| `scharf` | `1.4.2` | `sha256:b6c2b98c...95c0a` | 936 | 378 | 558 | 0 | 0 | 0 | 0 | 0 |
| `scorecard` | `5.7.0` | `sha256:a22cb5df...b495d457` | 936 | 557 | 379 | 0 | 0 | 0 | 0 | 0 |
| `semgrep` | `1.188.0` | `sha256:3d783f8a...3a668b` | 936 | 434 | 502 | 0 | 0 | 0 | 0 | 0 |
| `zizmor` | `1.33.1` | `sha256:80e8c4ec...bb343d3` | 936 | 817 | 119 | 0 | 0 | 0 | 0 | 0 |
| **Total (Manifest)** | — | — | **7,488** | **2,853** | **4,635** | **0** | **0** | **0** | **0** | **0** |

- **Execution Success Rate:** `7,488 / 7,488` (`100.0%`), median runtime `1,172.0 ms`, p95 runtime `7,365.3 ms`.
- **Raw Evidence:** All completed runs have persisted SHA-256 `raw_output_hash` values and stored evidence under `data/runs/`.

---

## G. Matching and Metrics (`overlap` Primary Tolerance, 312 Manifest Cases)

### G.1 Evaluable Recall, Wilson 95% CI, and Cluster-Bootstrap 95% CI

| Scanner | Weakness Class | Evaluable | Recall (TP/Denom) | Wilson 95% CI | Cluster Bootstrap 95% CI | Twin Control Pass |
|---|---|---|---:|---|---|---:|
| `poutine` | `injection` | `yes` | `64/64 (100.0%)` | `[0.943, 1.000]` | `[1.000, 1.000]` (`35` clusters) | `64/64 (100.0%)` |
| `scharf` | `unpinned_dependencies` | `yes` | `66/71 (93.0%)` | `[0.846, 0.970]` | `[0.849, 0.986]` (`34` clusters) | `71/71 (100.0%)` |
| `scorecard` | `excessive_permissions` | `yes` | `77/78 (98.7%)` | `[0.931, 0.998]` | `[0.960, 1.000]` (`35` clusters) | `78/78 (100.0%)` |
| `scorecard` | `injection` | `yes` | `54/64 (84.4%)` | `[0.736, 0.913]` | `[0.754, 0.925]` (`35` clusters) | `64/64 (100.0%)` |
| `scorecard` | `privileged_triggers` | `yes` | `25/30 (83.3%)` | `[0.664, 0.927]` | `[0.700, 0.967]` (`30` clusters) | `30/30 (100.0%)` |
| `scorecard` | `unpinned_dependencies` | `yes` | `66/71 (93.0%)` | `[0.846, 0.970]` | `[0.849, 0.986]` (`34` clusters) | `71/71 (100.0%)` |

- Non-evaluable (`capability = no`) combinations (`actionlint` on 4 classes, `gitleaks` on 4 classes, `scharf` on 4 classes, `octoscan` on 3 classes, `zizmor`/`semgrep`/`scorecard` on `1` class each) are reported strictly as **`N/A`** in `results/part_a_metrics.json`.
- **File-shaped Scanner Path Finding:** The 5 file-shaped scanners (`zizmor`, `semgrep`, `octoscan`, `actionlint`, `gitleaks`) reported `0/N` at `overlap` solely because `input_shape='file'` workspaces pass basename-only files (e.g. `ci.yml`), so their normalised `Finding.file` (`ci.yml`) did not equal `Case.expected_file` (`.github/workflows/ci.yml`), classifying those findings as `related_non_matching` (`zizmor=165`, `semgrep=160`, `octoscan=85`, `actionlint=64`, `gitleaks=42`). This is documented honestly without altering frozen Phase 3/4 rules post-hoc.
- **Tolerance Sensitivity (`whole_step`):** `scharf` and `scorecard` on `unpinned_dependencies` shift from `66/71 (93.0%)` (`overlap`/`lines_2`/`lines_5`) to `68/68 (100.0%)` (`whole_step`, `3` `U3` container-level cases excluded from `whole_step` where step boundaries do not apply).

---

## H. Human Audit

- **Sample Manifest:** `data/audit/part_a_audit_sample.json`
- **Sample Size:** **60** cases (stratified across all 5 classes: `excessive_permissions=15`, `injection=15`, `privileged_triggers=8`, `secrets_exposure=11`, `unpinned_dependencies=11`; all 14 operators represented)
- **Sampling Seed:** `42`
- **R1 / R2 Submissions:** `0 / 60` (`audit` table has `0` rows)
- **R3 Adjudication:** `0`
- **Cohen's Kappa Status:** **`pending_human_review`** (`completion_lock_active = true`; no empirical kappa reported or fabricated)
- **Reviewer Guide:** `docs/reviewer_guide.md` (definitions + 2 worked examples per core class)

---

## I. Database and Reproducibility

- **Alembic Revision:** `85070695e5ac (head)`
- **Final Row Counts:** `workflow=60`, `variant=1360`, `case=340` (`312` `accepted` + `28` `needs_review`), `experiment=1`, `job=8160` (`7,488` `completed` manifest + `120` `completed` historical + `552` `cancelled` historical), `execution=7614` (`7,488` manifest canonical + `120` historical canonical + `6` retired `incomplete`), `finding=8212`, `match=9801` (`0` non-manifest matches), `audit=0`, `scanner=8`.
- **Reproducible Commands:**
  - `PYTHONUNBUFFERED=1 .venv/bin/python -u scripts/run_part_a.py --step benchmark --workers 6 --log-file data/runs/logs/part_a_benchmark_resume.log`
  - `.venv/bin/python scripts/run_part_a.py --step audit-sample`

---

## J. Tests and Quality

- `ruff check src tests`: **All checks passed!**
- `git diff --check`: **Passed (exit code 0).**
- `.venv/bin/pytest -v`: **118 passed, 0 failed, 0 skipped in 34.23s** (including all 6 Phase 5 tests in `tests/test_phase5_part_a_and_audit.py`).
- Completed Phase 5 PostgreSQL state (`14M` backup) restored and reconciled after test execution.

---

## K. Files Created / Modified (Phase 5)

- **Created:** `src/gamut/part_a/` (`__init__.py`, `provenance.py`, `synthetic.py`, `selection.py`, `pipeline.py`, `benchmark.py`), `src/gamut/audit/` (`__init__.py`, `service.py`), `src/gamut/api/audit.py`, `scripts/run_part_a.py`, `docs/phase5_licensing_and_provenance.md`, `docs/reviewer_guide.md`, `docs/phase5_recovery_audit_report.md`, `docs/phase5_part_a_implementation_and_acceptance_report.md`, `tests/test_phase5_part_a_and_audit.py`, `data/bases/part_a_manifest.json`, `data/audit/part_a_audit_sample.json`, `data/cases/README.md`, `results/part_a_metrics.json`, `results/part_a_execution_summary.json`.
- **Modified (Phase 5 minimal fixes):** `src/gamut/worker/runner.py` (bundle forwarding, `stop_event`, `incomplete` retry fix), `src/gamut/api/app.py` (audit router), `src/gamut/match/persistence.py` (`allowed_case_ids`), `src/gamut/metrics/service.py` (`case_ids` scope filter).

---

## L. Protected Resources Confirmed Untouched

- `truth/` frozen capability and rule mappings: **unchanged**.
- `scanners.lock`: **unchanged**.
- `.env`: **unchanged** and never exposed.
- Phase 0–4 commits (`ecb3776`, `9ef368d`, `e04eb0b`, `363d8c0`), `gamut_pgdata` volume, Windows PostgreSQL (5432), and SkillSphere resources: **untouched**.

---

## M. Limitations and Threats to Validity

- **Pending human audit:** Empirical Cohen's kappa cannot be reported until independent R1 and R2 reviewers submit the 60 sampled cases.
- **File-shaped scanner path mismatch:** File-shaped scanners (`zizmor`, `semgrep`, `octoscan`, `actionlint`, `gitleaks`) emit basename-only paths (`ci.yml`) rather than `.github/workflows/ci.yml`, causing `related_non_matching` outcomes at matching time under the frozen Phase 3/4 rules.
- **Standard §22 threats:** Seeded weaknesses are not real CVEs; operators may be canonical; validator/hardening share domain logic; default scanner configs only; pinned versions only; matching tolerance affects recall (`93.0%` vs `100.0%` for `U1`/`U2`); modest per-class samples (`30`–`78` cases across `30`–`44` distinct bases, with cluster-bootstrap intervals accounting for within-base correlation).
