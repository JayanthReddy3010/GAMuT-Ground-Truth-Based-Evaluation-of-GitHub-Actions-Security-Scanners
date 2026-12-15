# GAMuT: Controlled Differential Ground-Truth Evaluation and Real-World Corpus Analysis of GitHub Actions Security Scanners

> **Draft Status:** Working Research-Paper Draft (Stage 7). **Not yet camera-ready or peer-reviewed.** All empirical counts and intervals are derived exclusively from verified stored evidence in `results/part_a_v2_metrics_e2.json`, `gamut` PostgreSQL (`Experiment #3` and `Experiment #21`), and `paper/tables_and_figures.md`.

---

## 1. Title
GAMuT: Controlled Differential Ground-Truth Evaluation and Real-World Corpus Analysis of GitHub Actions Security Scanners

## 2. Abstract
GitHub Actions workflows increasingly govern build, test, and deployment pipelines, yet comparative evaluation of static workflow security scanners lacks controlled ground truth and separates capability gaps from detection misses poorly. We present **GAMuT**, a reproducible two-part evaluation platform assessing **8 pinned security scanners** (`actionlint 1.7.12`, `gitleaks 8.30.1`, `octoscan 0.1.7`, `poutine 1.1.6`, `scharf 1.4.2`, `scorecard 5.7.0`, `semgrep 1.188.0`, `zizmor 1.33.1`) across **5 core weakness classes** (`injection`, `excessive_permissions`, `unpinned_dependencies`, `privileged_triggers`, `secrets_exposure`). In **Part A** (`part_a_v2`, `Experiment #3`), we construct `300` deterministic `(hardened, mutant, safe_twin)` triplets across `57` permissive-licensed base workflows (`32` repositories) and execute `7,200` offline container runs (`--network=none`). Using a pre-registered `40`-cell capability table (`18/40` unsupported) and differential matching across four tolerances (`overlap`, `lines_2`, `lines_5`, `whole_step`), evaluable recall under primary `overlap` reaches `794/1,262` (`62.9%`, Wilson 95% CI `[0.602, 0.655]`), with `0/1,262` spurious detections on near-identical safe twins. In **Part B** (`Experiment #21`), we scan `650` eligible real-world workflows (`MIT`/`Apache-2.0`, `30` repositories; `5,200` canonical executions; `10,158` native findings) and quantify the impact of unresolved local action references (`156` workflows: `20.81` findings/workflow vs `13.99` on `494` self-contained workflows). We explicitly disclose methodological deviations, including the unavailability of independent human reviewers (`R1`/`R2`), absence of human Cohen's kappa (`finding_label = 0`), frozen historical `T1` span sensitivity (`DEF-05`), and post-hoc `whole_step` remediation (`Checkpoint E.2`).

## 3. Keywords
GitHub Actions, CI/CD Security, Static Analysis Benchmarking, Differential Mutation Testing, Reproducibility

## 4. Introduction
Misconfigured GitHub Actions workflows expose repositories to expression injection, over-privileged `GITHUB_TOKEN` permissions, unpinned third-party actions, unsafe `pull_request_target` triggers, and secret leakage. While multiple open-source scanners target workflow YAML, practitioners and researchers lack an evaluation framework that (1) prevents capability gaps from masquerading as false negatives, (2) controls for pre-existing base-workflow findings via hardened baselines and safe twins, and (3) separates synthetic benchmark recall from real-world corpus finding volume. GAMuT addresses these gaps through an immutable, container-pinned evaluation pipeline.

## 5. Background and Related Work
- **Reference Study (*Unpacking Security Scanners for GitHub Actions Workflows*):** Provides the `2,722`-workflow (`388`-repository) reference diversity catalogue (`sparkrew_workflow_diversity_features.csv`). GAMuT extends this foundation by enforcing strict per-commit SPDX licence verification, deterministic Part A triplet synthesis, and capability-gated differential matching.
- **Mutation-Based Security Evaluator Testing (*μSE*):** Demonstrates injecting security weaknesses into clean codebases to measure detector recall. GAMuT adapts differential mutation to declarative CI/CD YAML with explicit safe-twin negative controls.
- **Static Benchmarks (*OWASP Benchmark*, *NIST Juliet Test Suite*):** Evaluate general-purpose SAST tools on synthetic micro-testcases, but do not model multi-file YAML workflow triggers, action pinning, or CI/CD runner contexts.
- **Workflow Benchmarks (*ActionsBench*):** Focuses on GitHub Actions datasets; GAMuT complements this by pairing deterministic `(hardened, mutant, safe_twin)` ground truth (`Part A`) with native-only corpus telemetry (`Part B`) and constrained AI analysis (`Part C`).

## 6. Problem Statement and Research Questions
- **RQ1 (Controlled Recall & Differential Specificity):** Across the `5` core weakness classes, what recall do `8` pinned scanners achieve on seeded `part_a_v2` mutations (`Experiment #3`) when capability-unsupported cells (`18/40`) are excluded as `N/A`, and how sensitive are results to matching tolerance and safe-twin controls?
- **RQ2 (Real-World Corpus Behaviour):** On a permissive-licensed real-world workflow corpus (`Experiment #21`, `650` workflows), what are per-scanner finding volumes, class coverage, pairwise Jaccard agreement, execution runtime/reliability, and the effect of unresolved local references? *(Human precision is not answered because `finding_label = 0`.)*
- **RQ3 (Robustness Variants & LLM Baseline):** Explicitly **deferred** per §21 scope control.

## 7. Methodology
GAMuT enforces strict separation between **Part A** (synthetic ground truth), **Part B** (native findings only; *never* accuracy or recall), and **Part C** (read-only AI insights with `UNTRUSTED_DATA_JSON=` framing and deterministic number checking). All `8` scanners execute inside pinned offline Docker containers (`--network=none`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `1.0` CPU, `1g` RAM).

## 8. Dataset and Provenance
- **Part A (`part_a_v2`):** `57` valid base workflows across `32` repositories; `300` accepted cases (`excessive_permissions`: `76`, `unpinned_dependencies`: `70`, `secrets_exposure`: `67`, `injection`: `57`, `privileged_triggers`: `30`); `12` excluded during `v2` validation (`data/bases/part_a_v2_manifest.json`).
- **Part B (`Experiment #21`):** From the `2,722`-row (`388`-repo) reference catalogue, `GAP-02` verified `49` repos eligible (`12` rejected, `7` retrieval failures, `320` unverified under unauthenticated GitHub API rate limits). `653` workflows were imported at pinned 40-char commit SHAs: **`650` valid** (`MIT`: `377`, `Apache-2.0`: `273`; `30` repos; `0` duplicates) and `3` invalid (`IDs 137, 141, 153`). `156` valid workflows carry `has_unresolved_local_refs = true`.

## 9. Ground-Truth Generation and Validation
Each base workflow is deterministically hardened (`src/gamut/harden/transforms.py`) and mutated by `14` operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`) to yield a `(hardened, mutant, safe_twin)` triplet (`300` each = `900` scanned variants). Independent safe-YAML, schema, and semantic predicate validators (`src/gamut/validate/predicates.py`) gate case acceptance without consulting evaluated scanners.

## 10. Scanner Selection and Capability Mapping
All `8` scanners are pinned by exact image digest in `scanners.lock` (`actionlint 1.7.12`, `gitleaks 8.30.1`, `octoscan 0.1.7`, `poutine 1.1.6`, `scharf 1.4.2`, `scorecard 5.7.0`, `semgrep 1.188.0`, `zizmor 1.33.1`). `scharf 1.4.2` replaced retired `frizbee` following Phase 1 probe verification (`data/probes/results/frizbee/` vs `scharf/`, Dec 6, prior to `Experiment #3`). `truth/capability.yaml` pre-registers `40` `(scanner, class)` cells (`14` `yes`, `18` `no`, `8` `partial`); `level == 'no'` maps `1:1` to `unsupported` (`1,138` rows/tolerance, `0` mismatches).

## 11. Matching and Statistical Methods
Differential matching requires a mapped finding on `mutant` within tolerance and **no** corresponding finding on `hardened` or `safe_twin`. Primary tolerance is `overlap` (any line overlap with `line_start..line_end`); secondary sensitivity tolerances are `lines_2` (±2 lines), `lines_5` (±5 lines), and `whole_step` (enclosing YAML step boundary via post-hoc Checkpoint E.2 `Approach D` `resolve_whole_step_range`). We report per-scanner × per-class recall with Wilson 95% CIs (`z = 1.96`) and cluster-bootstrap 95% CIs (`seed = 42`, `replicates = 1000`, clustered by base `workflow_id`).

## 12. Part A Results (RQ1)
Across `7,200` canonical executions in `Experiment #3` (`2,737` with findings, `4,463` zero findings, `0` failed/timed out/duplicate; all `3,113/3,113` distinct raw output hashes SHA-256 verified in `data/runs/part_a_v2/`):
- **Tolerance Summary (`paper/tables_and_figures.md` Table 1):**
  - `overlap` (primary): `794` `correct_detection`, `438` `missed`, `30` `wrong_location`, `1,138` `unsupported`, `0` `spurious_on_twin` (`2,400` rows; evaluable `794/1,262 = 0.6292`, Wilson `[0.602, 0.655]`).
  - `lines_2`: `817` `correct_detection`, `439` `missed`, `6` `wrong_location`, `1,138` `unsupported` (`817/1,262 = 0.6474`).
  - `lines_5`: `816` `correct_detection`, `444` `missed`, `2` `wrong_location`, `1,138` `unsupported` (`816/1,262 = 0.6466`).
  - `whole_step` (E.2 post-hoc): `615` `correct_detection`, `301` `missed`, `30` `wrong_location`, `1,138` `unsupported` (`2,084` rows; `316` cross-region/non-step pairs excluded; `615/946 = 0.6501`).
- **Per-Scanner Highlights (`overlap`):** `actionlint` `54/57` (`94.7%`, `3` classes `N/A`), `scorecard` `220/233` (`94.4%`, `1` class `N/A`), `scharf` `66/70` (`94.3%`, `4` classes `N/A`), `octoscan` `58/87` (`66.7%`, `3` classes `N/A`), `semgrep` `149/224` (`66.5%`, `1` class `N/A`), `zizmor` `148/224` (`66.1%`, `1` class `N/A`), `gitleaks` `42/67` (`62.7%`, `4` classes `N/A`), `poutine` `57/300` (`19.0%`, `0` classes `N/A`). Full 40-cell breakdown with CIs is in `paper/tables_and_figures.md` Table 2.
- **Twin Control:** `0` spurious detections across all `1,262` evaluable cases (`overlap`/`lines_2`/`lines_5`) and `946` (`whole_step`).

## 13. Part B Results (RQ2)
In `Experiment #21` (`5,200 = 650 × 8` canonical executions; `256/256` jobs completed; `2,414` with findings, `2,786` zero findings, `0` failed/timed out/unsupported; `358/358` raw `<hash>.json` files SHA-256 verified):
- **Finding Volume (`10,158` total):** `zizmor` `3,879`, `scorecard` `2,185`, `semgrep` `1,604`, `scharf` `1,361`, `poutine` `613`, `actionlint` `516`, `gitleaks` `0`, `octoscan` `0`.
- **Unresolved Local References Split (`paper/tables_and_figures.md` Table 3):** On `494` workflows with `has_unresolved_local_refs = false`, scanners emitted `6,911` findings (`13.99`/workflow; `actionlint` `0.69`/wf, `zizmor` `4.52`/wf). On `156` workflows with `has_unresolved_local_refs = true`, scanners emitted `3,247` findings (`20.81`/workflow; `actionlint` `1.13`/wf, `zizmor` `10.55`/wf).
- **Advisory AI Review (`ai_advisory_assessment`):** `180` sampled findings (`seed = 42`, `gemini-3.5-flash-lite`): `99` completed (`72` `true_positive`, `26` `false_alarm`, `1` `unclear`), `81` failed (`75` HTTP `429`, `5` HTTP `503`, `1` timeout). **`finding_label = 0` (human precision not estimable).**

## 14. Discussion
Capability heterogeneity dominates raw scanner comparison: `18/40` Part A cells are `N/A` (`6/8` scanners unsupported for `excessive_permissions`, `4/8` for `secrets_exposure`). Unresolved local references materially inflate real-world finding density (`+48.7%` overall findings/workflow), underscoring why corpus datasets lacking full repository bundles must stratify unresolved workflows rather than silently discarding or conflating them.

## 15. Threats to Validity
1. Synthetic mutations are not discovered CVEs; canonical operators may inflate recall.
2. Hardening/validator predicates may share assumptions with scanners.
3. Big-tech/OSS repository selection bias (`32` Part A repos, `30` Part B repos).
4. Default/vendored scanner configs (`scanners.lock`) and pinned versions only.
5. `DEF-05` frozen `25` historical `T1` spans (`<=49` lines; `105` simulated mutant shifts).
6. Post-hoc Checkpoint E.2 `whole_step` remediation (`Approach D`).
7. Near-identical safe twins limit specificity stress-testing (`0` spurious detections).
8. Modest per-class denominators (`30`–`76`) and within-base cluster correlation.
9. `650` vs `~1,500` Part B corpus shortfall (`GAP-02`) and `81/180` non-response bias in Gemini advisory calls.

## 16. Ethical Considerations
Only permissive-licensed workflows (`MIT`, `Apache-2.0`, `BSD-2/3`) are retained with provenance; workflow YAML is never executed; secrets are redacted before raw persistence and AI prompts; raw corpus files are excluded from public redistribution (`/home/gjaya/gamut_github_publication`).

## 17. Limitations and Disclosed Deviations
- **No independent human reviewers (`§6.10`, `§8.3`, `§27.1`, `§27.2`):** Part A used two-model AI-assisted advisory review + single-author `60/60` inspection; Part B has `finding_label = 0`. No human Cohen's kappa or human precision is claimed.
- **Live DB Triggers (`DEF-01`):** Applied to `gamut_test`, pending authorization on `gamut`.

## 18. Conclusion
GAMuT demonstrates that capability-gated differential evaluation (`Part A`) and provenance-stratified native corpus scanning (`Part B`) expose sharp differences across `8` pinned GitHub Actions scanners that pooled scores conceal, while preserving full cryptographic raw-evidence reproducibility (`3,113/3,113` Exp `#3` and `358/358` Exp `#21` hashes).

## 19. References
1. Reference workflow diversity study: *Unpacking Security Scanners for GitHub Actions Workflows* (`data/corpus/manifests/sparkrew_workflow_diversity_features.csv`).
2. Mutation-based security evaluator testing: *μSE* (as referenced in GAMuT Implementation Plan `§1–2`).
3. *OWASP Benchmark Project* (OWASP Foundation).
4. *NIST Juliet Test Suite* (National Institute of Standards and Technology).
5. *ActionsBench* (GitHub Actions workflow benchmark, as referenced in GAMuT Implementation Plan).
