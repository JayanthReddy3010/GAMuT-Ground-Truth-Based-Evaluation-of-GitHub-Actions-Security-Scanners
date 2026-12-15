# GAMuT — Final Consolidated Research Report (Parts A, B & C)

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Implementation Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md` (unmodified)
**Overall Project Status:** **COMPLETE WITH DOCUMENTED LIMITATIONS** (Phase 10 optional extensions `RQ3`, extra classes, and `LLM-baseline` explicitly deferred per §21)

---

## 1. Executive Summary & Scope

**GAMuT** is a controlled benchmark and real-world corpus analysis platform for **8 pinned GitHub Actions security scanners** (`actionlint 1.7.12`, `gitleaks 8.30.1`, `octoscan 0.1.7`, `poutine 1.1.6`, `scharf 1.4.2`, `scorecard 5.7.0`, `semgrep 1.188.0`, `zizmor 1.33.1`) across **5 core weakness classes** (`injection`, `excessive_permissions`, `unpinned_dependencies`, `privileged_triggers`, `secrets_exposure`).

- **Part A (Controlled Ground-Truth Evaluation):** `part_a_v2` (`57` base workflows, `300` accepted cases, `12` excluded, `1,200` variants, `Experiment #3` with `7,200` canonical executions) — **ACCEPTED WITH DOCUMENTED LIMITATIONS** (`reports/part_a_final_acceptance_report.md`).
- **Part B (Real-World Corpus Evaluation & AI Advisory Review):** `653` imported Part B rows (`650` eligible, `3` invalid, `159` `has_unresolved_local_refs`), `Experiment #21` (`5,200` canonical executions, `10,158` native findings, `84/84` raw SHA-256 hashes verified), plus `180`-finding Gemini advisory sample (`99` completed, `81` failed `HTTP 429`/`503`, `finding_label = 0`) — **ACCEPTED WITH DOCUMENTED LIMITATIONS** (`reports/part_b_final_report.md`).
- **Part C (Interactive Lab, Uploads & AI Insights):** Interactive Lab with supervised automatic background worker (`WorkerManager`), sandboxed upload workflow, and optional provider-agnostic AI Insights (`ollama`, `openai_compatible`, `gemini`) with strict number checking and untrusted-data JSON framing.

---

## 2. Part A — Controlled Ground-Truth Evaluation

- **Methodology:** Deterministic hardening -> `14` mutation operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`) producing `(hardened, mutant, safe_twin)` triplets -> independent safe-YAML/schema/predicate validation -> offline Docker execution (`network = "none"`) -> differential matching (`correct_detection` requires mutant match and no corresponding match on hardened or safe twin) across `overlap`, `lines_2`, `lines_5`, and `whole_step` -> Wilson 95% CIs and cluster-bootstrap CIs (`replicates = 1000`).
- **Ground-Truth Audit Deviation (§6.10, §27.1):** Independent human reviewers (`R1`, `R2`, `R3`) were unavailable. A 60-case blinded AI advisory review (`seed = 42`, Gemini + GPT-6) and single-author human examination (`60/60` `Yes/Yes/Yes`) were conducted and disclosed (`docs/phase5_protocol_addendum_v1.md`). No human Cohen's kappa is claimed.
- **Preserved Sensitivity Disclosure (`DEF-05`):** `_changed_line_span` was fixed for future mutations, while `25/25` historical `Experiment #3` `T1` cases retain frozen spans (`105` simulated mutant match changes in read-only sensitivity analysis; historical records unchanged).

---

## 3. Part B — Real-World Corpus & AI Advisory Review

- **Corpus & Licensing (`GAP-02` Partially Closed):** `650` eligible real-world workflows (`MIT` / `Apache-2.0` verified at pinned `40`-char commits, `0` duplicates; `cand-0065` quarantined for `original_yaml_hash_mismatch`). Out of `388` catalog repos (`2,722` rows), `49` are verified eligible, `12` rejected, `7` retrieval failures, and `320` unverified due to unauthenticated GitHub API rate limits (`850`-workflow shortfall to ~`1,500`).
- **`Experiment #21` (`5,200` Canonical Executions = `650 × 8`):** `3,264` reused from `#7, #15, #16` + `1,936` new; `2,414` completed with findings, `2,786` completed with zero findings, `0` failed, `0` timed out, `0` unsupported, `0` duplicates; `10,158` native findings (`zizmor 3,879`, `scorecard 2,185`, `semgrep 1,604`, `scharf 1,361`, `poutine 613`, `actionlint 516`, `gitleaks 0`, `octoscan 0`).
- **AI Advisory Review (Step 5, §27.2 Deviation):** `180` deduplicated findings (`seed = 42`, `Experiments #7, #15, #16`) assessed with `gemini-3.5-flash-lite` (`PROMPT_VERSION = part_b_ai_advisory_v1`, `PROTOCOL_VERSION = part_b_amendment_2026_12_15`) in dedicated table `ai_advisory_assessment`: **`99` completed** (`72` `true_positive`, `26` `false_alarm`, `1` `unclear`) and **`81` failed** (`HTTP 429`/`503`, `review_status = 'failed'`, excluded from completed judgments).
- **Mandatory Non-Equivalence:** `finding_label = 0`. Human precision, Cohen's kappa, and scanner accuracy are **not** estimable from Part B data, and AI advisory labels are never presented as human ground truth.

---

## 4. Part C — Interactive Lab, Uploads & AI Insights

- **Lab & Uploads:** Supports case/operator preview, custom unvalidated edits (`custom_unvalidated_ground_truth`), sandboxed YAML uploads, and automatic background scanning via FastAPI `lifespan` `WorkerManager` (`GAMUT_AUTO_WORKER=1`).
- **AI Insights (`src/gamut/api/ai.py`, `src/gamut/ai/service.py`):** Supports `POST /api/v1/ai/{filter,narrative,why-missed,cluster,rule-mapping}` with `json.dumps` untrusted-data framing, secret redaction, deterministic number checking, and `ai_call` audit logging.

---

## 5. Threats to Validity (§22 — Complete Mandatory List)

1. **Seeded weaknesses are not real vulnerabilities:** Part A mutants are synthetic injections into hardened bases, not discovered CVEs.
2. **Canonical operator ceiling effect:** Operators may be overly canonical or unrealistic, inflating recall on textbook patterns.
3. **Validator or hardening circularity:** Hardening/validation predicates may share assumptions with the evaluated scanners.
4. **Repository selection bias:** Both Part A and Part B draw heavily from high-profile big-tech repositories (`microsoft`, `aws`, `google`, `Azure`, `IBM`, `NVIDIA`, `apple`, `Tencent`), limiting generalizability to smaller/private projects.
5. **Default scanner configurations only:** Scanners ran with frozen default/vendored configurations (`scanners.lock`), not per-org custom tuning.
6. **Results apply only to pinned versions:** Findings reflect exact pinned image digests (e.g., `zizmor 1.33.1`, `scharf 1.4.2` replacing retired `frizbee 0.1.12`) and vendored Semgrep rules.
7. **Matching tolerance sensitivity:** Part A recall varies across `overlap`, `lines_2`, `lines_5`, and `whole_step` (amplified by historical `DEF-05` `T1` span width).
8. **Modest per-class sample sizes:** Part A class strata and Part B `30`/scanner advisory samples limit statistical power.
9. **Non-independence of mutants from the same base:** Multiple cases derived from the same base workflow are correlated (mitigated via cluster bootstrap, not eliminated).
10. **Thin evaluator coverage for permissions and secrets:** `gitleaks` and `octoscan` emitted `0` findings across all `650` Part B workflows, and `excessive_permissions` / `secrets_exposure` semantics depend heavily on context.
11. **Semgrep rule selection:** Semgrep results depend on the vendored ruleset hash in `scanners.lock`.
12. **LLM non-determinism:** AI advisory assessments (`gemini-3.5-flash-lite`) and Part C narratives are non-deterministic even at `temperature = 0.0` and suffered `81/180` transient `HTTP 429`/`503` failures.

---

## 6. Claims Explicitly Avoided (§22) & Ethics / Licensing (§26)

- **Claims Avoided:** No claims of *"first benchmark"*, *"accuracy"*, *"false-positive rate"*, single combined scanner rankings, *"statistically significant"* on small samples, *"real-world vulnerabilities"* for Part A mutants, `100%` without denominators, or *"live monitoring"*.
- **Ethics & Licensing (§26):** Only permissive-licensed workflows (`MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`) are retained with provenance; secrets are redacted before persistence; workflow YAML is never executed; raw corpus redistribution is restricted (`/home/gjaya/gamut_github_publication` excludes restricted files).

---

## 7. Reproducibility & Source Evidence Index

- Part A: `reports/part_a_final_acceptance_report.md`, `data/bases/part_a_v2_manifest.json`, `results/part_a_v2_metrics_e2.json`
- Part B: `reports/part_b_final_report.md`, `reports/step6_final_part_b_verification_report.md`, `data/corpus/manifests/part_b_step4_exp21_execution_manifest.json`, `data/corpus/manifests/part_b_step5_ai_assessments.json`
- Reproducibility & Demo: `docs/REPRODUCIBILITY.md`, `docs/DEMO_GUIDE.md`
