# GAMuT: Implemented System Documentation for Academic Research Paper Preparation

**System:** GAMuT (GitHub Actions Mutation Testing)  
**Repository:** `/home/gjaya/gamut` (branch `master`, baseline commit `d410309`)  
**Scope:** Complete technical, methodological, and experimental documentation of the implemented GAMuT system for IEEE/academic conference paper preparation.

**Evidence Status Legend:**
- **Verified implementation fact:** Directly supported by source code, schemas, manifests, or read-only database inspection.
- **Documented experiment result:** Supported by stored experiment records (`Experiment #3`, `Experiment #21`, archived JSON results).
- **Published research fact:** Supported by a verified external academic publication.
- **Interpretation:** Explicit analytical synthesis of observed evidence.
- **Pending validation:** Work requiring an independent human reviewer or unexecuted protocol.
- **Unverified:** Claim lacking sufficient supporting evidence.

---

## Table of Contents

1. [Research Problem, Motivation, and Contributions](#1-research-problem-motivation-and-contributions)
2. [Related Work and Academic Positioning](#2-related-work-and-academic-positioning)
3. [Datasets, Provenance, Licensing, and Exact Workflow Counts](#3-datasets-provenance-licensing-and-exact-workflow-counts)
4. [Security Scanner Integrations](#4-security-scanner-integrations)
5. [Workflow Mutation Methodology](#5-workflow-mutation-methodology)
6. [Ground-Truth Construction, Validation, and Independent Review Protocol](#6-ground-truth-construction-validation-and-independent-review-protocol)
7. [Finding Normalization and Differential Matching Methodology](#7-finding-normalization-and-differential-matching-methodology)
8. [Mathematical Formulas, Evaluation Metrics, and Bootstrap Configuration](#8-mathematical-formulas-evaluation-metrics-and-bootstrap-configuration)
9. [Experimental Results and Research Insights](#9-experimental-results-and-research-insights)
10. [System Architecture and Implementation](#10-system-architecture-and-implementation)
11. [Dashboard Documentation and Result Acquisition Guide](#11-dashboard-documentation-and-result-acquisition-guide)
12. [Research References](#12-research-references)
13. [Research Limitations and Threats to Validity](#13-research-limitations-and-threats-to-validity)
14. [Recommendations for Research Paper Preparation](#14-recommendations-for-research-paper-preparation)

---

## 1. Research Problem, Motivation, and Contributions

### 1.1 Security Problem in GitHub Actions Workflows
Continuous Integration and Continuous Delivery (CI/CD) pipelines orchestrated by GitHub Actions execute privileged build, test, and release automation on repository events (`pull_request`, `pull_request_target`, `issue_comment`, `workflow_dispatch`, `push`). Misconfigurations in YAML workflow definitions—such as interpolating untrusted event payloads into shell `run:` blocks, granting `permissions: write-all`, referencing third-party actions via mutable tags instead of 40-character commit SHAs, combining `pull_request_target` with PR-head checkouts, or exposing secrets—create direct supply-chain and remote-code-execution vectors (**Published research fact** [1]–[5]).

### 1.2 Why Comparative Scanner Evaluation Is Difficult
Static analyzers for GitHub Actions differ substantially in rule coverage, YAML/expression parsing, repository-context requirements, and alert granularity (**Published research fact** [6]). Evaluating scanners solely on unlabelled open-source workflows cannot separate true positives from false alarms without exhaustive manual auditing, whereas synthetic toy examples miss realistic workflow structure. Moreover, upstream scanner updates and online lookups threaten reproducibility if containers are not version-pinned and network-isolated.

### 1.3 Verified Contributions
- **Engineering Contributions (Verified implementation fact):**
  - Offline, network-isolated (`--network=none`) container harness for eight pinned GitHub Actions security scanners (`scanners.lock`, `src/gamut/scanners/docker_runner.py`).
  - Deterministic YAML mutation engine with 14 operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`) generating `(hardened, mutant, safe_twin)` triplets (`src/gamut/mutate/registry.py`, `engine.py`).
  - PostgreSQL-backed `SKIP LOCKED` job queue, FastAPI REST backend, and 9-view React/TypeScript analytical dashboard (`src/gamut/api/`, `frontend/src/`).
- **Experimental Contributions (Documented experiment result):**
  - Controlled benchmark evaluation across `300` accepted cases (`7,200` canonical scanner executions, `0` failures) with Wilson 95% and base-workflow cluster-bootstrap 95% confidence intervals (`Experiment #3`).
  - Large-scale corpus scan across `650` eligible real-world workflows (`5,200` canonical executions, `10,158` native findings) from `30` repositories (`Experiment #21`).
- **Research Contributions (Verified implementation fact / Interpretation):**
  - Differential matching formulation requiring both mutant detection and absence of spurious matches on paired hardened and safe-twin controls (`src/gamut/match/matcher.py`).
  - Empirical separation between capability-scoped evaluable recall (controlled benchmark) and native signal/agreement (open-source corpus).

---

## 2. Related Work and Academic Positioning

### 2.1 Comparison of Prior Academic Studies

| Study | Year | Research Problem | Dataset / Benchmark | Evaluation Methodology | Tools / Techniques Evaluated | Main Contribution | Limitation Relevant to GAMuT | How GAMuT Differs |
|---|---|---|---|---|---|---|---|---|
| **Fares et al. (SparKRew)** [6] | 2025 | Systematic comparison of GHA workflow security scanners | 2,722 real-world workflows + 54 manually labelled workflows (Zenodo `10.5281/zenodo.23129389`) | Empirical execution, CWE taxonomy mapping (10 classes), manual ground-truth subset | 9 GHA scanners (`zizmor`, `actionlint`, `scorecard`, `semgrep`, `poutine`, `ggshield`, `frizbee`, `pinny`, `scharf`) | Taxonomy of 10 GHA weaknesses and cross-scanner discrepancy analysis | Manual ground truth limited to 54 static workflows without paired safe-twin controls | Reuses 37 SparKRew baselines, adds 300 controlled `(hardened, mutant, twin)` triplets + 650-workflow corpus scan |
| **Koishybayev et al.** [1] | 2022 | Systemic CI workflow risks in GitHub Actions | Large-scale public GitHub repositories | Static pattern inspection & empirical measurement | `GWChecker` | Early empirical characterization of `pull_request_target` and unpinned action risks (USENIX Security) | Focuses on single custom checker rather than multi-scanner comparative benchmarking | Evaluates 8 independent pinned scanners offline under unified differential matching |
| **ARGUS** [2] | 2023 | Staged static taint analysis of GHA workflows and actions | Real-world GitHub workflows and actions | Static taint tracking from untrusted event inputs to `run:` sinks | `ARGUS` (USENIX Security) | Tracks attacker-controlled inputs across workflow expressions and actions | Evaluates ARGUS's own taint engine rather than comparing 8 off-the-shelf scanners | Benchmarks 8 off-the-shelf scanners across 5 classes with line-tolerance sensitivity |
| **COSSETER** [3] | 2024 | Least-privilege `GITHUB_TOKEN` permission reduction | GitHub Actions JS actions and workflows | Demand-driven static analysis for minimum permissions | `COSSETER` (IEEE S&P) | Computes minimal token permissions to neutralize code injection impact | Targets permission synthesis rather than multi-class scanner recall benchmarking | Evaluates `excessive_permissions` (`P1–P3`) alongside 4 other weakness classes |
| **Action Required** [4] | 2024 | Adoption and developer friction of GHA security practices | Hundreds of thousands of public repos + developer survey | Mixed-methods empirical measurement & survey (NDSS) | Ecosystem-wide workflow configuration practices | Quantifies low adoption of pinning and least-privilege permissions | Does not benchmark static scanner recall or localization accuracy | Measures scanner recall and runtime across controlled mutations and real-world workflows |
| **SVM Workflow Policies** [5] | 2023 | Security policy and workflow usage in popular GitHub repos | Popular GitHub repositories | Empirical repository analysis (IEEE/ACM SVM) | Static workflow policy checks | Documents gap between repository popularity and CI hardening | No controlled mutation benchmark or multi-scanner comparison | Provides controlled differential benchmark + 650-workflow multi-scanner corpus |
| **Dolan-Gavitt et al. (LAVA)** [7] | 2016 | Scarcity of ground-truth corpora for bug-finding tools | C `coreutils` (`LAVA-M`) | Dynamic taint-guided automated bug injection with trigger inputs (IEEE S&P) | Fuzzers & binary/static analysis tools | Scalable automated ground-truth bug injection | Targets C memory corruption; raises synthetic-vs-organic realism questions | Adapts controlled injection to declarative YAML CI/CD workflows with paired safe twins |
| **Jia & Harman** [8] | 2011 | Mutation testing theory and practice | Software engineering mutation literature | Comprehensive survey (IEEE TSE) | Mutation operators & equivalent-mutant analysis | Formalizes mutation testing principles and oracle problems | Focused on imperative code test-suite adequacy | Applies targeted security-weakness mutation operators to CI/CD YAML with safe-twin controls |

### 2.2 Synthesis and Defensible Novelty
Prior empirical studies ([1], [4], [5]) establish that unpinned actions, over-privileged `GITHUB_TOKEN` scopes, and dangerous triggers are widespread, while specialized analyzers ([2], [3]) advance taint tracking and permission synthesis. Fares et al. [6] demonstrated that off-the-shelf GHA scanners diverge sharply on real-world workflows. Building on mutation-based vulnerability injection [7], [8], GAMuT contributes a reproducible offline evaluation harness pairing controlled `(hardened, mutant, safe_twin)` YAML triplets with real-world corpus scanning. **Defensible novelty:** GAMuT combines differential safe-twin matching, line-tolerance sensitivity, and cluster-bootstrap CIs across 8 pinned offline GHA scanners. **Non-defensible claims:** GAMuT is *not* claimed to be the first GHA scanner comparison (Fares et al. [6] preceded it) nor does it establish precision/F1 on unlabelled real-world workflows.

---

## 3. Datasets, Provenance, Licensing, and Exact Workflow Counts

### 3.1 Controlled Benchmark Baseline Provenance
1. **SparKRew-Derived Baselines (`37` workflows, `dataset_id = 'sparkrew:327c162df95c'`):** (**Verified implementation fact**)
   - **Original Publication & Source:** M. Fares, Y. Gamage, and B. Baudry, *"Unpacking Security Scanners for GitHub Actions Workflows"*, Zenodo DOI `10.5281/zenodo.23129389`, repository `https://github.com/sparkrew/github-actions-security` (**Published research fact** [6]).
   - **Selection & Filtering:** Filtered from the SparKRew catalogue using structural diversity features (`data/corpus/manifests/sparkrew_workflow_diversity_features.csv`, `selection_seed = 42` in `data/bases/part_a_v2_manifest.json`) across `8` archetypes (`pr_automation`: 7, `multi_job`: 6, `release_publish`: 6, `security_code_quality`: 6, `matrix_build`: 4, `simple_ci`: 4, `dispatch_inputs`: 3, `reusable_workflow`: 1).
   - **Independent Recovery:** Each of the `37` baselines in `data/bases/part_a_v2_manifest.json` records `source_repo`, `repo_url`, `workflow_path`, pinned 40-hex `commit_sha`, `original_hash` (SHA-256), `normalised_hash`, `spdx_license`, `license_evidence` (`https://api.github.com/repos/...`), and `collection_date = '2026-12-07'`.
2. **Synthetic Baselines (`20` workflows, `dataset_id = 'gamut-synthetic-v1'`):** (**Verified implementation fact**)
   - **Authorship & Generation:** **Manually authored** (`import_method = 'hand_written_synthetic'`, `commit_sha = 'synthetic-v1'`, `spdx_license = 'MIT'`, `license_evidence = 'author_written_synthetic'`, authored `2026-12-07`), *not* procedurally generated from a random seed.
   - **Relation to Source Baselines:** Created to cover workflow archetypes and mutation targets underrepresented in the `37` SparKRew baselines (`issue_comment_automation`: 4, `docker_build_push`: 3, `simple_ci`: 3, `pr_comment_labeler`: 2, `release_publish`: 2, `cloud_deploy`: 1, `matrix_build`: 1, `multi_job_artifacts`: 1, `reusable_workflow`: 1, `scheduled_cron`: 1, `security_code_quality`: 1).
   - **Combined Baseline Total:** `37 + 20 = 57` baseline workflows (`data/bases/part_a_v2_manifest.json`).

### 3.2 Real-World Corpus Provenance & Per-Repository Licensing Evidence
The real-world corpus comprises **`653`** workflows (`650` YAML-valid/eligible; `3` invalid YAML excluded) across **`30`** repositories (`11` organizations), pinned at 40-character commit SHAs. Licensing evidence distinguishes three layers (**Verified implementation fact**):
1. **GitHub API SPDX Metadata:** Recorded in `data/corpus/manifests/part_b_step2_licence_evidence_register.json` (`15` `MIT`, `15` `Apache-2.0`).
2. **License File Inspected at Pinned Commit:** Every repository's root license file (`LICENSE`, `LICENSE.txt`, or `LICENSE.md`) was fetched and inspected at its exact pinned `commit_sha` (`29/30` matched automated MIT/Apache-2.0 text checks; `microsoft/msquic` was manually confirmed as MIT after markdown asterisks in `THE SOFTWARE IS PROVIDED *AS IS*` bypassed automated string matching).
3. **SHA-256 Integrity Evidence:** Exact SHA-256 digests were computed for all `30` commit-pinned license files. **Scope Limitation:** Root repository license verification does **not** establish the licensing status of every individual workflow file or third-party component embedded in a repository.

| # | Repository & URL | Pinned Commit SHA | SPDX | License File | Verification Method | License File SHA-256 |
|---:|---|---|---|---|---|---|
| 1 | `apple/container` (`https://github.com/apple/container`) | `39fdbe38251a9e8df299772181970c20060bd8c9` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` |
| 2 | `apple/swift-nio` (`https://github.com/apple/swift-nio`) | `28113b988f02d284d4bf79a4f941105f5f336aed` | `Apache-2.0` | `LICENSE.txt` | API + Pinned Commit File | `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30` |
| 3 | `aws/aws-cdk` (`https://github.com/aws/aws-cdk`) | `2b5c370074944b5f199df53ae27f5ee52dc34628` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `da2d5dc9673a26830119841ffe9a3883eb8cf33e3f01a84a7dc5c7a5a0fbd4a2` |
| 4 | `aws/aws-sdk-java-v2` (`https://github.com/aws/aws-sdk-java-v2`) | `04c0ffd3cce44332c7911873c9de2948351d1cec` | `Apache-2.0` | `LICENSE.txt` | API + Pinned Commit File | `14c6a5fbdbd6b87244abeb494712b9922d43f53afb658a42014c66da8e0c4403` |
| 5 | `aws/karpenter-provider-aws` (`https://github.com/aws/karpenter-provider-aws`) | `0d26bcdd78222a419ae64f637ecc016f4258ed17` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30` |
| 6 | `aws/s2n-tls` (`https://github.com/aws/s2n-tls`) | `f1edf61d797e98b04389c2525ed0316f8c4a9e6e` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30` |
| 7 | `awslabs/mcp` (`https://github.com/awslabs/mcp`) | `db0dfd8453bfa9135cf2c6e25395d384bab30d17` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `09e8a9bcec8067104652c168685ab0931e7868f9c8284b66f5ae6edae5f1130b` |
| 8 | `Azure/azure-cli` (`https://github.com/Azure/azure-cli`) | `463b4dacd0fcd89d16e9969a920cd9e629c609ac` | `MIT` | `LICENSE` | API + Pinned Commit File | `a75b3dde1db1d71e10921e81b8698d0796244291939f0c1ade81fc0762c37038` |
| 9 | `Azure/azure-rest-api-specs` (`https://github.com/Azure/azure-rest-api-specs`) | `99aa1b09f5ef59e56dedd40d56a1c76c756afcb5` | `MIT` | `LICENSE` | API + Pinned Commit File | `b37363bf2295aa0acde60ce78a60034a71a0955075fc01aa09cc23eadff44436` |
| 10 | `Azure/Azure-Sentinel` (`https://github.com/Azure/Azure-Sentinel`) | `0309771b45f2d8438867be84061f0a4163aad081` | `MIT` | `LICENSE` | API + Pinned Commit File | `27ebda9d51f0a56b7e281ccd8230a27236dcb51c05f64b07869ecf6e965d68b0` |
| 11 | `Azure/bicep` (`https://github.com/Azure/bicep`) | `c0a174b46faebb09c611b51a2d2f36da2939a821` | `MIT` | `LICENSE` | API + Pinned Commit File | `c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383` |
| 12 | `cisco/ChezScheme` (`https://github.com/cisco/ChezScheme`) | `36fbf6d10706f088a3df82ad22b5ff713bde65fe` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30` |
| 13 | `facebookresearch/faiss` (`https://github.com/facebookresearch/faiss`) | `a1b6ea4607f6a72e8e5e522333f94f4c1d6c5441` | `MIT` | `LICENSE` | API + Pinned Commit File | `52412d7bc7ce4157ea628bbaacb8829e0a9cb3c58f57f99176126bc8cf2bfc85` |
| 14 | `google/adk-python` (`https://github.com/google/adk-python`) | `c8e616b140cdbd3b096571cd01aded3b711797fe` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30` |
| 15 | `google/cpu_features` (`https://github.com/google/cpu_features`) | `4814778e45acc394b37ca0837441ad32a2305bb1` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `af272c1b4dd08dd61d43e001d3134119d03ca7a2b057a64f7355fdf27fbea3dd` |
| 16 | `google/or-tools` (`https://github.com/google/or-tools`) | `c678df2f12bf24f6c9d7a227f207a8f9b9b44c89` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `5dc80eb1dfbfac9e00facc2df15a6a0a9cb01210afb172b1d7a61a0264c3cea2` |
| 17 | `IBM/mcp-context-forge` (`https://github.com/IBM/mcp-context-forge`) | `01be4f861ea5d8de57bd2b3118588ca43533b370` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` |
| 18 | `IBM/sarama` (`https://github.com/IBM/sarama`) | `79f216dfb9353074076aec0f096d740d56d145e5` | `MIT` | `LICENSE.md` | API + Pinned Commit File | `1f1f8d575f61c095eb4d5f0cae1d4e046f06d2fa17d857d5d003122d43d396a8` |
| 19 | `microsoft/agent-lightning` (`https://github.com/microsoft/agent-lightning`) | `6a48944cbf0cc9a466f067d703b525ad66e262cd` | `MIT` | `LICENSE` | API + Pinned Commit File | `8f71659370c5268d9a1dc962a46232540e8fca63462586d8efaa95aab492a208` |
| 20 | `microsoft/genaiscript` (`https://github.com/microsoft/genaiscript`) | `58c3659578fbd9f3fb332a14dd462ae0412880fb` | `MIT` | `LICENSE` | API + Pinned Commit File | `c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383` |
| 21 | `microsoft/msquic` (`https://github.com/microsoft/msquic`) | `52cd4a7521c767edb4f94407e45c4f8db59e017d` | `MIT` | `LICENSE` | API + Manual Pinned File | `fd532481d828e13a0b13ccb598e02338a3617740675a862ee6bdc1541b68e93d` |
| 22 | `microsoft/onnxruntime` (`https://github.com/microsoft/onnxruntime`) | `b416cef17b4ee8f43ecc933c69fbd001a74a6ac1` | `MIT` | `LICENSE` | API + Pinned Commit File | `2f07c72751aed99790b8a4869cf2311df85a860b22ded05fa22803587a48922c` |
| 23 | `microsoft/promptflow` (`https://github.com/microsoft/promptflow`) | `33a68c9d3cf349d7fdfad1f41969af27543c0406` | `MIT` | `LICENSE` | API + Pinned Commit File | `c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383` |
| 24 | `microsoft/react-native-macos` (`https://github.com/microsoft/react-native-macos`) | `08bb337d46844abe24f30178db08b15d12709092` | `MIT` | `LICENSE` | API + Pinned Commit File | `da6d3703ed11cbe42bd212c725957c98da23cbff1998c05fa4b3d976d1a58e93` |
| 25 | `microsoft/retina` (`https://github.com/microsoft/retina`) | `d455860e8247fcb78a2c28dce96b8aa1ae14b451` | `MIT` | `LICENSE` | API + Pinned Commit File | `c2cfccb812fe482101a8f04597dfc5a9991a6b2748266c47ac91b6a5aae15383` |
| 26 | `NVIDIA/cuda-python` (`https://github.com/NVIDIA/cuda-python`) | `bada559327514862c7b2127ad3cb6e247a5f9516` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `dc94465a4d540f776490e4b7a73d717d09fffbb1d5a7a6eaab47a0ca6f6624ab` |
| 27 | `NVIDIA/k8s-device-plugin` (`https://github.com/NVIDIA/k8s-device-plugin`) | `8c0168688f50333f8216c9a878a790ce8c256720` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30` |
| 28 | `Tencent/Hippy` (`https://github.com/Tencent/Hippy`) | `673984dd3890708b83e3a5daa93d738bc7f2ba8a` | `Apache-2.0` | `LICENSE` | API + Pinned Commit File | `65357ce1bff983406a55670955ec195dc22b1a0bae350cb98256653b74c3f38d` |
| 29 | `Tencent/tdesign` (`https://github.com/Tencent/tdesign`) | `1bcc99f19fe6df6c362b589a84c10d4773842465` | `MIT` | `LICENSE` | API + Pinned Commit File | `b3dbcb89dcf4a11abf1b70d043795a3da0c458af16fefd2ff315d9ff5875312f` |
| 30 | `Tencent/tdesign-vue-next` (`https://github.com/Tencent/tdesign-vue-next`) | `0d9ed6a164f5e4575edb99c54e4432e54956ffb2` | `MIT` | `LICENSE` | API + Pinned Commit File | `b3dbcb89dcf4a11abf1b70d043795a3da0c458af16fefd2ff315d9ff5875312f` |

### 3.3 Consolidated Workflow, Variant, Case, and Execution Counts

#### Frozen Research Experiments (Immutable Benchmark & Corpus Samples)

| Entity / Category | Frozen Research Count | Evidence / Database Source |
|---|---:|---|
| Controlled benchmark baseline workflows | `57` | `37` `sparkrew:327c162df95c` + `20` `gamut-synthetic-v1` |
| Controlled benchmark accepted cases (`Experiment #3`) | `300` | `case` (`review_status = 'accepted'`, `12` V1 cases excluded) |
| Controlled benchmark canonical executions (`Experiment #3`) | `7,200` | `300` triplets × `3` variants (`hardened, mutant, twin`) × `8` scanners |
| Controlled benchmark persisted findings (`Experiment #3`) | `7,877` | `finding` joined to `experiment_id = 3` |
| Controlled benchmark differential match rows (`Experiment #3`) | `9,284` | `match` across `overlap`, `lines_2`, `lines_5`, `whole_step` |
| Real-world corpus workflows (total / eligible / excluded) | `653` / `650` / `3` | `workflow` (`part = 'B'`, `valid = true` vs `false`) |
| Corpus workflows with unresolved local references | `159` | `compute_part_b_metrics(db, experiment_id=21)` |
| Real-world corpus canonical executions (`Experiment #21`) | `5,200` | `650` eligible workflows × `8` scanners (`100%` completed) |
| Real-world corpus native findings (`Experiment #21`) | `10,158` | `finding` joined to `experiment_id = 21` (unverified; no ground truth) |
| Advisory AI corpus assessments (`ai_advisory_assessment`) | `180` | Sampled from corpus findings (`99` completed, `81` failed/unclear) |

#### Operational Database Inventory Snapshot (`2026-12-16`)

| Table | Live Operational Count (`2026-12-16`) | Composition (Frozen Research vs. Interactive / Upload Activity) |
|---|---:|---|
| `workflow` | `711` | `57` benchmark + `653` corpus + `1` user upload (`#731`, `sample_test_workflow.yml`) |
| `case` | `314` | `300` `accepted` benchmark + `14` `interactive_unreviewed` lab cases (`#314` added `2026-12-16`) |
| `variant` | `1,899` | `954` `original` + `317` `mutant` + `314` `hardened` + `314` `twin` (includes interactive/upload runs) |
| `experiment` | `23` | `5` benchmark/corpus (`#3, #7, #15, #16, #21`) + `18` interactive/upload lab experiments (`#23–#25` on `2026-12-16`) |
| `execution` | `16,111` | `7,200` (`Exp #3`) + `5,200` (`Exp #21`) + `3,711` earlier & interactive/upload lab executions |
| `finding` | `25,514` | `7,877` (`Exp #3`) + `10,158` (`Exp #21`) + `7,479` earlier & interactive/upload lab findings |
| `match` | `9,284` | `Experiment #3` only (interactive/upload runs do not alter benchmark `match` rows) |

---

## 4. Security Scanner Integrations

All `8` active scanners are pinned in `scanners.lock` (`arch: linux/amd64`), executed inside `--network=none` Docker containers (`src/gamut/scanners/docker_runner.py`), parsed via `src/gamut/scanners/adapters.py`, and evaluated. Candidate `frizbee v0.1.12` was retired (offline panic) and replaced by `scharf v1.4.2` (**Verified implementation fact**).

| Scanner | Version | Licence | Tier / Shape | Official Source URL | Invocation (Offline `--network=none`) | Status |
|---|---|---|---|---|---|---|
| **zizmor** | `1.33.1` | MIT | General / file | `https://github.com/zizmorcore/zizmor` | `zizmor --offline --persona=regular --format json <file>` | Configured, Installed, Executed, Parsed, Evaluated |
| **poutine** | `1.1.6` | Apache-2.0 | General / repo | `https://github.com/boostsecurityio/poutine` | `poutine analyze_local --format json --disable-version-check <repo_dir>` | Configured, Installed, Executed, Parsed, Evaluated |
| **actionlint** | `1.7.12` | MIT | General / file | `https://github.com/rhysd/actionlint` | `actionlint -format '{{json .}}' <file>` | Configured, Installed, Executed, Parsed, Evaluated |
| **semgrep** | `1.188.0` | LGPL-2.1 | General / file | `https://pypi.org/project/semgrep/1.188.0/` | `semgrep --config /rules --json --metrics=off --disable-version-check <file>` (`27` vendored rules at `8eb1ac1`) | Configured, Installed, Executed, Parsed, Evaluated |
| **scharf** | `1.4.2` | Apache-2.0 | Specialised / repo | `https://github.com/cybrota/scharf` | `scharf audit --out json <repo_dir>` | Configured, Installed, Executed, Parsed, Evaluated |
| **gitleaks** | `8.30.1` | MIT | Specialised / file | `https://github.com/gitleaks/gitleaks` | `gitleaks dir --report-format json --report-path - --redact --no-banner <file>` | Configured, Installed, Executed, Parsed, Evaluated |
| **scorecard** | `5.7.0` | Apache-2.0 | Specialised / repo | `https://github.com/ossf/scorecard` | `scorecard --local <repo_dir> --format json --show-details --checks=Dangerous-Workflow,Pinned-Dependencies,Token-Permissions` | Configured, Installed, Executed, Parsed, Evaluated |
| **octoscan** | `0.1.7` | GPL-3.0 | Specialised / file | `https://github.com/synacktiv/octoscan` | `octoscan scan --format json <file>` | Configured, Installed, Executed, Parsed, Evaluated |

### Documented Capability Matrix (`truth/capability.yaml`)

| Scanner | Injection | Excessive Permissions | Unpinned Dependencies | Privileged Triggers | Secrets Exposure |
|---|---|---|---|---|---|
| **zizmor** (`--persona=regular`) | `yes` | `no` | `yes` | `yes` | `partial` |
| **poutine** | `yes` | `partial` | `partial` | `partial` | `partial` |
| **actionlint** | `yes` | `no` | `no` | `no` | `no` |
| **semgrep** (`27` rules) | `yes` | `no` | `partial` | `yes` | `partial` |
| **scharf** | `no` | `no` | `yes` | `no` | `no` |
| **gitleaks** | `no` | `no` | `no` | `no` | `partial` |
| **scorecard** | `yes` | `yes` | `yes` | `yes` | `no` |
| **octoscan** | `yes` | `no` | `no` | `yes` | `no` |

---

## 5. Workflow Mutation Methodology

GAMuT (`src/gamut/mutate/registry.py`, `engine.py`, `transforms.py`, `bundle.py`) first constructs a **hardened** baseline variant and then applies one targeted operator to produce a **(hardened, mutant, safe_twin)** triplet (**Verified implementation fact**).

| Class | Op ID | Mutation Description | Safe-Twin Control | Total Cases (`313`) |
|---|---|---|---|---:|
| **injection** (`61`) | `I1` | PR/Issue context interpolated directly in `run:` | Pass via `env:` and quote `"$VAR"` | `29` |
| | `I2` | `workflow_dispatch` input interpolated in `run:` | Pass input via `env:` and quote `"$VAR"` | `3` |
| | `I3` | Untrusted context written to `GITHUB_ENV`/`GITHUB_OUTPUT` | Pass via `env:` safely without unquoted write | `29` |
| **excessive_permissions** (`84`) | `P1` | Top-level `permissions: write-all` | Least-privilege `permissions: {contents: read}` | `41` |
| | `P2` | Job-level `permissions: {contents: write}` | Job-level `permissions: {contents: read}` | `22` |
| | `P3` | Unneeded `id-token: write` and `packages: write` | Restrict job permissions to `contents: read` | `21` |
| **unpinned_dependencies** (`70`) | `U1` | Replace 40-hex SHA pin with mutable version tag | Restore original 40-hex SHA pin | `34` |
| | `U2` | Replace 40-hex SHA pin with floating `@main` | Restore original 40-hex SHA pin | `34` |
| | `U3` | Replace `@sha256:` container digest with `:latest` | Restore `@sha256:` image digest | `2` |
| **privileged_triggers** (`31`) | `T1` | `pull_request_target` with PR-head checkout | Unprivileged `pull_request` without PR-head checkout | `26` |
| | `T2` | `issue_comment` with PR merge-ref checkout | Remove PR-code checkout from `issue_comment` job | `5` |
| **secrets_exposure** (`67`) | `S1` | Hardcoded synthetic GitHub PAT literal in env | Pass credential via `${{ secrets.GAMUT_TOKEN }}` | `42` |
| | `S2` | `secrets: inherit` to external reusable workflow | Explicit scoped `GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}` | `1` |
| | `S3` | Echo `${{ secrets.GAMUT_TOKEN }}` in `run:` | Pass secret without echoing or writing `GITHUB_ENV` | `24` |

*(Of `313` total cases, `300` are `accepted` controlled benchmark cases in `Experiment #3`, and `13` are `interactive_unreviewed` lab cases.)*

---

## 6. Ground-Truth Construction, Validation, and Independent Review Protocol

### 6.1 Validation Status Across Four Distinct Layers
1. **Automated Validation (Verified implementation fact):** Every generated triplet undergoes safe-YAML parsing, GitHub Actions schema checks, and structural target/span verification (`src/gamut/validate/`).
2. **Author-Reviewed Ground Truth (Documented experiment result):** All `300` accepted cases were authored/examined by the project owner, and the `60`-case stratified sample (`data/audit/part_a_v2_audit_sample.json`, `sampling_seed = 42`) records `60/60` `plausible` / `present` / `clean` single-author decisions (`results/phase5_single_author_review_decisions.json`).
3. **Advisory AI Review — NOT Independent Human Validation (Documented experiment result):** Two blinded AI advisory reviews (`Gemini 4 Hydrogen (Medium)` and `OpenAI GPT-6`, `results/phase5_v2_ai_review_summary.json`) evaluated the `60`-case bundle (`realistic`: `60/60` agreement; `twin_clean`: `60/60` agreement; `weakness_present`: `53/60` agreement, with `7` disagreements on `P1`, `P3`, and `S3` secret masking). AI outputs are strictly advisory.
4. **Independent Human Review — PENDING VALIDATION:** The PostgreSQL `audit` table currently contains **`0` rows** (`audit = 0`). No independent human reviewer has completed validation, and human inter-rater Cohen's $\kappa$ has **not** been established.

### 6.2 Independent Human Reviewer Protocol (`PENDING`)
To establish independent human validation using the existing fixed rubric (`docs/reviewer_guide.md`, `docs/phase5_human_review_handoff.md`):
- **Sampling Strategy & Size:** `60` stratified cases out of `300` accepted cases (`data/audit/part_a_v2_audit_sample.json`, `sampling_seed = 42`), covering all `5` weakness classes (`excessive_permissions=15`, `injection=15`, `privileged_triggers=8`, `secrets_exposure=11`, `unpinned_dependencies=11`) and all `14` operators (`P1–P3`, `I1–I3`, `T1–T2`, `S1–S3`, `U1–U3`).
- **Blinding:** Reviewers `R1` and `R2` (two genuinely independent human security researchers with no conflict of interest, documented prior to review) retrieve randomized queues via `GET /api/v1/audit/queue?reviewer=R1` (and `R2`), seeing only `hardened_yaml`, `mutant_yaml`, `twin_yaml`, unified diffs, and operator descriptions—never scanner IDs, findings, match outcomes, or peer labels.
- **Rubric & Submission:** Each reviewer submits `{realistic: yes|no|unsure, weakness_present: yes|no|unsure, twin_clean: yes|no|unsure, notes}` via `POST /api/v1/audit/labels`.
- **Agreement & Adjudication:** `GET /api/v1/audit/summary` enforces `completion_lock_active = true` until both `R1` and `R2` submit all `60` paired cases, then computes Cohen's $\kappa$ (`with_unsure` and `without_unsure`). Disagreements are adjudicated by an independent third reviewer `R3` via `POST /api/v1/audit/adjudicate`; any case finalized as `no` or `unsure` transitions to `review_status = 'needs_review'` and is excluded from primary metrics.

---

## 7. Finding Normalization and Differential Matching Methodology

1. **Normalization (`src/gamut/scanners/normalise.py`, `matcher.py`):** Raw scanner JSON outputs map to `Finding` rows (`execution_id`, `scanner_id`, `rule_id`, `mapped_class`, `file`, `line_start`, `line_end`, `severity`, `confidence`, `message`, `raw`). `normalise_match_path` strips whitespace, converts `\` to `/`, strips `/work/`, `./`, and leading `/`.
2. **Tolerances (`ALLOWED_TOLERANCES`):** `overlap` (`pad = 0`), `lines_2` (`pad = 2`), `lines_5` (`pad = 5`), and `whole_step` (step YAML boundary `[step_line_start, step_line_end]`, `pad = 0`).
3. **Span Match Predicate (`finding_matches_case`):**
   $$\text{Match}(f, c, \tau) \iff (\text{mapped\_class}(f) = \text{class}(c)) \;\land\; (\text{norm\_path}(f.\text{file}) = \text{norm\_path}(c.\text{expected\_file})) \;\land\; (f.\text{line\_start} \le c.\text{end}_\tau + \text{pad}_\tau) \;\land\; (f.\text{line\_end} \ge c.\text{start}_\tau - \text{pad}_\tau)$$
4. **Differential Outcome Classification (`evaluate_match` in `src/gamut/match/matcher.py`):** Exactly **one** `Match` row is persisted per `(case, scanner, tolerance)` triple (multiple findings on one case do *not* inflate the denominator). The matcher evaluates conditions in the following strict order:
   1. **Scanner capability (`L126-144`):** Capability `no` or status `unsupported` $\rightarrow$ `unsupported`.
   2. **Execution validity (`L147-165`):** Any missing/failed/timed-out/incomplete/skipped status across `(hardened, mutant, twin)` $\rightarrow$ `failed_or_timed_out`.
   3. **Hardened-baseline match (`L175-188`):** `h_match is not None` $\rightarrow$ `missed` with reason `baseline_conflict_hardened_match` (persisting `hardened_matching_finding_id = h_match.id` and also recording `twin_matching_finding_id = t_match.id` if `t_match` is present).
   4. **Twin match (`L191-204`):** With `h_match is None`, `t_match is not None` $\rightarrow$ `spurious_on_twin` (`twin_matched_seeded_class_and_region`).
   5. **Mutant match and remaining outcomes (`L207-266`):**
      - Match on `mutant` (`m_match is not None`) with clean `hardened` and `twin` $\rightarrow$ `correct_detection`
      - Same `mapped_class` in `expected_file` outside tolerance $\rightarrow$ `wrong_location`
      - Same `mapped_class` in a different file $\rightarrow$ `related_non_matching`
      - Otherwise $\rightarrow$ `missed`

   **Methodology Note on Hardened-Baseline Order & Eligibility:** Because `h_match` is checked **before** `t_match`, the `spurious_on_twin` outcome measures *newly introduced* twin alerts relative to the hardened baseline rather than every class-matched alert observed on a twin. When a hardened baseline already triggers a class-matched alert in the target region and the paired twin inherits it (`10/1,262` evaluable pairs at `overlap`), the matcher classifies the pair as `missed` (`baseline_conflict_hardened_match`) rather than `spurious_on_twin` and retains it in the evaluable denominator. Whether such baseline-conflicted cases should instead be excluded under the plan's target-region cleanliness rule requires separate scientific treatment; no cases were removed or re-scored here.

---

## 8. Mathematical Formulas, Evaluation Metrics, and Bootstrap Configuration

### 8.1 Implemented Differential Detection Rate vs. Proposed Separated Metrics (Verified implementation fact)
In `src/gamut/metrics/recall.py` (`compute_class_recall`), the evaluable outcome set is:
$$\mathcal{E} = \{\text{correct\_detection}, \text{wrong\_location}, \text{related\_non\_matching}, \text{missed}, \text{spurious\_on\_twin}\}$$
Outcomes `unsupported` and `failed_or_timed_out` are **excluded** from the denominator and reported separately (`excluded_unsupported`, `excluded_failed_or_timed_out`). For each `(scanner s, weakness_class k, tolerance τ)` cell:
$$TP_{s,k,\tau} = |\{c \in \mathcal{E}_{s,k,\tau} : \text{outcome}(c) = \text{correct\_detection}\}|$$
$$FN_{s,k,\tau} = |\mathcal{E}_{s,k,\tau}| - TP_{s,k,\tau} = |\text{wrong\_location}| + |\text{related\_non\_matching}| + |\text{missed}| + |\text{spurious\_on\_twin}|$$
$$\text{DifferentialDetectionRate}(s, k, \tau) = \frac{TP_{s,k,\tau}}{|\mathcal{E}_{s,k,\tau}|}$$
- **Interpretation & Qualification:** Although the backend function is named `compute_class_recall`, it implements **Differential Detection Rate**, requiring *both* an in-tolerance mutant match (`m_match is not None`) *and* the absence of conflicting hardened/twin matches (`h_match is None`, `t_match is None`). Because `spurious_on_twin` is included in $FN$, non-zero `spurious_on_twin` outcomes would reduce the reported rate even if the mutant was detected. In `Experiment #3`, `spurious_on_twin = 0` across all `9,284` `match` rows, so this denominator treatment does not alter `Experiment #3` numerical values.
- **Aggregation:** Each `(scanner, weakness_class)` cell is **micro-averaged** over all evaluable cases in that class (`1` row per `case × scanner × tolerance`). Multiple findings on one case do not enter the denominator.
- **Worked Example (`octoscan`, `injection`, `tolerance = overlap`, `Experiment #3`):** Across `57` evaluable `injection` cases, `octoscan` achieved `28` `correct_detection`, `24` `wrong_location`, `0` `related_non_matching`, `5` `missed`, and `0` `spurious_on_twin`. Thus $TP = 28$, $FN = 24 + 5 = 29$, $|\mathcal{E}| = 57$, and $\text{DifferentialDetectionRate} = 28/57 = 49.1\%$. Under `lines_5`, `24` of those `wrong_location` cases overlap within $\pm 5$ lines, raising the rate to $52/57 = 91.2\%$.

### 8.2 Safe-Twin Non-Spurious Detection Rate, Derived Analyses, and Metric Comparison
In `src/gamut/metrics/controls.py` (`compute_twin_control_pass`), the implemented twin-control metric is:
$$\text{SafeTwinNonSpuriousRate}(s, k, \tau) = \frac{|\{c \in \mathcal{E}_{s,k,\tau} : \text{outcome}(c) \neq \text{spurious\_on\_twin}\}|}{|\mathcal{E}_{s,k,\tau}|}$$
**Critical Interpretation:** Because `spurious_on_twin` triggers *only* when a finding on `twin` matches the seeded class, expected file, and line tolerance **and** `hardened` has no match (`h_match is None`), **both** a clean twin **and** a `baseline_conflict_hardened_match` (`missed` due to `h_match is not None`) count as passing the differential twin-only check. In `Experiment #3`, `10 / 1,262` (`0.79%`) evaluable pairs at `overlap` had a hardened-baseline match that was also present on the paired twin (`twin_matching_finding_id IS NOT NULL`), and `747 / 2,400` twin executions emitted findings overall (mostly non-matching or out-of-scope). Therefore, a `100.0%` Safe-Twin Non-Spurious Detection Rate does **not** mean safe twins produced zero alerts.

#### Separately Derived Aggregate Analyses (Not API/Dashboard Metrics)
To separate positive mutant sensitivity from safe-twin false-positive behaviour without altering the implemented backend formulas, an independent raw-finding check applied `finding_matches_case(f, gt, "overlap")` directly to raw `finding` rows attached to `mutant`, `hardened`, and `twin` executions across all `1,262` evaluable `(case, scanner)` pairs in `Experiment #3` (`tolerance = overlap`):

| Measure (Separately Derived, `Experiment #3`, `tolerance = overlap`) | Result |
|---|---:|
| Evaluable pairs ($\|\mathcal{E}\|$) | `1,262` |
| Mutant Positive Recall (aggregate) | `804 / 1,262 (63.71%)` |
| Safe-Twin Class-Matched False-Positive Rate (aggregate) | `10 / 1,262 (0.79%)` |
| Correct Differential Detection (`correct_detection`) | `794` |
| Wrong-location outcomes (`wrong_location`) | `30` |
| Unmatched outcomes (`missed` without in-tolerance mutant match) | `428` |
| Twin executions with findings (any rule/class) | `747 / 2,400` |

- **Scope & Interpretation:**
  - **Mutant Positive Recall:** Measures evaluable pairs with an in-tolerance, class-matched finding on `mutant` (`794` `correct_detection` + `10` `baseline_conflict_hardened_match` `missed` rows where `matched_finding_id` was confirmed on `mutant`).
  - **Safe-Twin Class-Matched False-Positive Rate:** Measures evaluable pairs with an in-tolerance, class-matched finding on `twin` (`10 / 1,262 = 0.79%`, occurring on the same `10` `baseline_conflict_hardened_match` rows where `evaluate_match` checked `h_match` before `t_match`). This `0.79%` figure is a case-level, seeded-class-matched safe-twin rate under `Experiment #3` at `tolerance = overlap`—**not** a general false-positive rate across all possible negative examples.
  - **API/UI Availability:** Neither aggregate measure is exposed through the current API or dashboard; per-scanner/per-class implementations remain **proposed future work**.

| Metric | Status | Numerator | Denominator | Exclusions |
|---|---|---|---|---|
| **Differential Detection Rate** (`compute_class_recall`) | **Implemented** (Backend, API, UI) | `correct_detection` | Evaluable $\mathcal{E}$ (`5` outcomes) | `unsupported`, `failed_or_timed_out` |
| **Safe-Twin Non-Spurious Detection Rate** (`compute_twin_control_pass`) | **Implemented** (Backend, API, UI) | `outcome != 'spurious_on_twin'` | Evaluable $\mathcal{E}$ (`5` outcomes) | `unsupported`, `failed_or_timed_out` |
| **Mutant Positive Recall (Sensitivity)** | **Derived Aggregate** (`804/1,262 = 63.71%`); **Proposed** per-cell | In-tolerance `m_match` on `mutant` | Evaluable $\mathcal{E}$ | `unsupported`, `failed_or_timed_out` |
| **Safe-Twin Class-Matched FP Rate** | **Derived Aggregate** (`10/1,262 = 0.79%`); **Proposed** per-cell | In-tolerance `t_match` on `twin` | Evaluable $\mathcal{E}$ | `unsupported`, `failed_or_timed_out` |

### 8.3 Confidence Intervals and Bootstrap Configuration
1. **Wilson 95% Score Interval (`src/gamut/metrics/intervals.py`, $z = 1.96$):**
   $$\text{CI}_{\text{Wilson}} = \frac{\hat{p} + \frac{z^2}{2n} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}, \quad \text{clamped to } [0, 1].$$
   Uses the exact same `(tp, denom)` observations as the point estimate.
2. **Base-Workflow Cluster-Bootstrap 95% CI (`src/gamut/metrics/bootstrap.py`):**
   Resamples **base `workflow_id` clusters** with replacement ($K$ clusters per replicate, $B$ replicates) and computes 2.5th/97.5th linear-interpolated percentiles (`method = "cluster_percentile_95"`).
3. **Configuration Reconciliation (`1,000` vs `200` replicates):**

| Context | Point Estimate | CI Method | Sampling Unit | Replicates | Seed | Source Evidence |
|---|---|---|---|---:|---:|---|
| Archived `Experiment #3` Metrics | `tp / denom` | Wilson 95% + Cluster Percentile 95% | Base `workflow_id` | `1,000` | `42` | `results/part_a_v2_metrics_e2.json` (`bootstrap_config`) |
| Backend Default & Controlled Benchmark UI | `tp / denom` | Wilson 95% + Cluster Percentile 95% | Base `workflow_id` | `1,000` | `42` | `bootstrap.py:11`, `BenchmarkPartATab.tsx:45` |
| Overview Dashboard Summary Fetch | `tp / denom` | Wilson 95% + Cluster Percentile 95% | Base `workflow_id` | `200` | `42` | `GuideTab.tsx` (fast UI summary query) |

4. **Degenerate `[1.000, 1.000]` Bootstrap Intervals:** When all observed cases in a `(scanner, class)` cell are `correct_detection` (e.g., `57/57` or `30/30`), every cluster-bootstrap resample produces $\hat{p}^{(b)} = 1.000$, collapsing the percentile interval to `[1.000, 1.000]`. This reflects zero within-sample variance and **does not** establish generalization to unseen workflows; the analytical Wilson 95% interval (`[0.937, 1.000]` for `57/57`, `[0.886, 1.000]` for `30/30`) provides a non-degenerate finite-sample bound.

---

## 9. Experimental Results and Research Insights

### 9.1 Controlled Benchmark Results (`Experiment #3`, `300` Accepted Cases, `replicates = 1000`, `seed = 42`)
All `7,200` canonical container executions (`300 cases × 3 variants × 8 scanners`) completed (`success_rate = 1.0`, `0` failed, `0` timed out; median runtime `3,344.0 ms`, p95 `9,072.0 ms`).

| Scanner | Weakness Class | TP / Denom | Diff. Detection Rate (`overlap`) | Wilson 95% CI | Cluster-Boot 95% CI (`B=1000`) | `lines_5` Diff. Rate | Safe-Twin Non-Spurious Rate |
|---|---|---:|---:|---|---|---:|---:|
| **zizmor** | `injection` | 57 / 57 | `100.0%` | `[0.937, 1.000]` | `[1.000, 1.000]` | `100.0%` | `100.0%` (57/57) |
| **zizmor** | `privileged_triggers` | 25 / 30 | `83.3%` | `[0.664, 0.927]` | `[0.700, 0.967]` | `83.3%` | `100.0%` (30/30) |
| **zizmor** | `secrets_exposure` | 0 / 67 | `0.0%` | `[0.000, 0.054]` | `[0.000, 0.000]` | `0.0%` | `100.0%` (67/67) |
| **zizmor** | `unpinned_dependencies` | 66 / 70 | `94.3%` | `[0.862, 0.978]` | `[0.870, 1.000]` | `94.3%` | `100.0%` (70/70) |
| **scorecard** | `excessive_permissions` | 75 / 76 | `98.7%` | `[0.929, 0.998]` | `[0.959, 1.000]` | `96.1%` | `100.0%` (76/76) |
| **scorecard** | `injection` | 54 / 57 | `94.7%` | `[0.856, 0.982]` | `[0.889, 1.000]` | `94.7%` | `100.0%` (57/57) |
| **scorecard** | `privileged_triggers` | 25 / 30 | `83.3%` | `[0.664, 0.927]` | `[0.700, 0.967]` | `83.3%` | `100.0%` (30/30) |
| **scorecard** | `unpinned_dependencies` | 66 / 70 | `94.3%` | `[0.862, 0.978]` | `[0.870, 1.000]` | `94.3%` | `100.0%` (70/70) |
| **semgrep** | `injection` | 57 / 57 | `100.0%` | `[0.937, 1.000]` | `[1.000, 1.000]` | `100.0%` | `100.0%` (57/57) |
| **semgrep** | `privileged_triggers` | 25 / 30 | `83.3%` | `[0.664, 0.927]` | `[0.700, 0.967]` | `83.3%` | `100.0%` (30/30) |
| **semgrep** | `secrets_exposure` | 1 / 67 | `1.5%` | `[0.003, 0.080]` | `[0.000, 0.045]` | `1.5%` | `100.0%` (67/67) |
| **semgrep** | `unpinned_dependencies` | 66 / 70 | `94.3%` | `[0.862, 0.978]` | `[0.870, 1.000]` | `94.3%` | `100.0%` (70/70) |
| **actionlint** | `injection` | 54 / 57 | `94.7%` | `[0.856, 0.982]` | `[0.889, 1.000]` | `94.7%` | `100.0%` (57/57) |
| **scharf** | `unpinned_dependencies` | 66 / 70 | `94.3%` | `[0.862, 0.978]` | `[0.870, 1.000]` | `94.3%` | `100.0%` (70/70) |
| **gitleaks** | `secrets_exposure` | 42 / 67 | `62.7%` | `[0.507, 0.733]` | `[0.568, 0.689]` | `62.7%` | `100.0%` (67/67) |
| **octoscan** | `injection` | 28 / 57 | `49.1%` | `[0.366, 0.617]` | `[0.310, 0.667]` | **`91.2%`** (52/57) | `100.0%` (57/57) |
| **octoscan** | `privileged_triggers` | 30 / 30 | `100.0%` | `[0.886, 1.000]` | `[1.000, 1.000]` | `100.0%` | `100.0%` (30/30) |
| **poutine** | `injection` | 57 / 57 | `100.0%` | `[0.937, 1.000]` | `[1.000, 1.000]` | `100.0%` | `100.0%` (57/57) |
| **poutine** | `excessive_permissions` | 0 / 76 | `0.0%` | `[0.000, 0.048]` | `[0.000, 0.000]` | `0.0%` | `100.0%` (76/76) |
| **poutine** | `privileged_triggers` | 0 / 30 | `0.0%` | `[0.000, 0.114]` | `[0.000, 0.000]` | `0.0%` | `100.0%` (30/30) |
| **poutine** | `secrets_exposure` | 0 / 67 | `0.0%` | `[0.000, 0.054]` | `[0.000, 0.000]` | `0.0%` | `100.0%` (67/67) |
| **poutine** | `unpinned_dependencies` | 0 / 70 | `0.0%` | `[0.000, 0.052]` | `[0.000, 0.000]` | `0.0%` | `100.0%` (70/70) |

#### Hardened-Baseline Conflicts, Twin Alerts, and Multi-Tolerance Reconciliation (`Experiment #3`)

Under the differential definition, no additional class-matched twin alert was observed beyond the hardened baseline at the primary `overlap` tolerance (`0 / 1,262`). However, **`10 / 1,262` evaluable pairs (`0.79%`)** exhibited a class-matched hardened-baseline finding that was **also present on the corresponding safe twin** (`twin_matching_finding_id IS NOT NULL`). These inherited alerts are classified as hardened-baseline conflicts (`missed` with reason `baseline_conflict_hardened_match`) by the current matcher (`src/gamut/match/matcher.py:175-188`) and must be disclosed separately. Therefore, a standalone claim of zero twin alerts would be misleading.

| Metric (`Experiment #3`, `overlap`) | Result |
|---|---:|
| Differential twin-only spurious alerts (`outcome = 'spurious_on_twin'`) | `0 / 1,262` (`0.00%`) |
| Hardened-baseline conflict pairs with inherited twin alerts | `10 / 1,262` (`0.79%`) |
| Combined hardened-baseline-or-twin class-matched alert pairs | `10 / 1,262` (`0.79%`) |

| Tolerance | Evaluable Pairs | Hardened-Baseline Conflict Pairs (All with Inherited Twin Alerts) | Rate |
|---|---:|---:|---:|
| `overlap` | `1,262` | `10` | `0.79%` |
| `lines_2` | `1,262` | `11` | `0.87%` |
| `lines_5` | `1,262` | `16` | `1.27%` |
| `whole_step` | `946` | `2` | `0.21%` |

*(Note: `whole_step` has a smaller evaluable-pair denominator of `946` because step-level YAML boundaries are not defined for non-step/trigger cases and are excluded before matching; it must not be compared directly to `1,262` without noting this denominator difference.)*

**Case-Level Disclosure (`10` Unique `(case_id, scanner_id)` Pairs at `overlap` across `4` Cases `#51, #52, #88, #89` and `2` Workflows `#28, #35`):**

| Case ID | Workflow ID | Class / Op | Scanner | Hardened Finding ID & Lines | Rule ID | Twin Finding ID | Matcher Outcome |
|---:|---:|---|---|---|---:|---:|---|
| `51` | `28` | `unpinned_dependencies` / `U1` | `scharf` | `#1576` (L15) | `SCHARF001` | `#1615` | `missed` |
| `51` | `28` | `unpinned_dependencies` / `U1` | `scorecard` | `#1582` (L15) | `Pinned-Dependencies` | `#1622` | `missed` |
| `51` | `28` | `unpinned_dependencies` / `U1` | `semgrep` | `#1647` (L15) | `rules.security.github-actions-mutable-action-tag` | `#1687` | `missed` |
| `51` | `28` | `unpinned_dependencies` / `U1` | `zizmor` | `#1563` (L15–17) | `unpinned-uses` | `#1601` | `missed` |
| `52` | `28` | `unpinned_dependencies` / `U2` | `scharf` | `#1694` (L15) | `SCHARF001` | `#1733` | `missed` |
| `52` | `28` | `unpinned_dependencies` / `U2` | `scorecard` | `#1701` (L15) | `Pinned-Dependencies` | `#1739` | `missed` |
| `52` | `28` | `unpinned_dependencies` / `U2` | `semgrep` | `#1764` (L15) | `rules.security.github-actions-mutable-action-tag` | `#1803` | `missed` |
| `52` | `28` | `unpinned_dependencies` / `U2` | `zizmor` | `#1681` (L15–17) | `unpinned-uses` | `#1719` | `missed` |
| `88` | `35` | `injection` / `I1` | `octoscan` | `#3035` (L23) | `expression-injection` | `#3082` | `missed` |
| `89` | `35` | `injection` / `I3` | `octoscan` | `#3180` (L23) | `expression-injection` | `#3227` | `missed` |

Even beyond these `10` class- and location-matched conflict pairs, **`747 / 2,400`** twin executions in `Experiment #3` emitted non-matching or out-of-scope findings (`1,653 / 2,400` had zero findings; `execution` table):
- `zizmor`: `42` zero-finding twins, `258` with findings
- `scorecard`: `164` zero-finding twins, `136` with findings
- `semgrep`: `200` zero-finding twins, `100` with findings
- `scharf`: `200` zero-finding twins, `100` with findings
- `octoscan`: `223` zero-finding twins, `77` with findings
- `poutine`: `249` zero-finding twins, `51` with findings
- `actionlint`: `275` zero-finding twins, `25` with findings
- `gitleaks`: `300` zero-finding twins, `0` with findings

### 9.2 Real-World Corpus Results (`Experiment #21`, `650` Eligible Workflows)
All `5,200` canonical executions (`650 × 8`) completed (`success_rate = 1.0`, `0` failed, `0` timed out), yielding `10,158` native findings across `30` repositories (`11` organizations):

| Scanner | Completed | With Findings | Zero Findings | Total Findings | Density / 100 Workflows | Median Runtime (ms) | p95 Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| **zizmor** | 650 | 595 | 55 | `3,879` | `596.77` | `589.0` | `825.0` |
| **scorecard** | 650 | 518 | 132 | `2,185` | `336.15` | `403.0` | `549.0` |
| **semgrep** | 650 | 407 | 243 | `1,604` | `246.77` | `4,439.0` | `5,597.0` |
| **scharf** | 650 | 354 | 296 | `1,361` | `209.38` | `375.0` | `684.6` |
| **poutine** | 650 | 310 | 340 | `613` | `94.31` | `533.0` | `654.0` |
| **actionlint** | 650 | 230 | 420 | `516` | `79.38` | `371.0` | `461.0` |
| **gitleaks** | 650 | 0 | 650 | `0` | `0.00` | `764.5` | `881.0` |
| **octoscan** | 650 | 0 | 650 | `0` | `0.00` | `360.0` | `413.0` |

*Advisory AI Triage (`ai_advisory_assessment`):* `180` sampled corpus findings submitted to Gemini (`gemini-3.5-flash-lite`): `99` completed (`72` `true_positive`, `26` `false_alarm`, `1` `unclear`), `81` `failed`/`unclear`.

#### Octoscan and Gitleaks Corpus Interpretation & Controlled Static Input-Path Probes

An independent read-only audit (`docs/RESEARCH_INTEGRITY_ITEMS_1_2_INVESTIGATION.md`) verified why `octoscan` (`v0.1.7`) and `gitleaks` (`v8.30.1`) each reported `0` findings across all `650` corpus executions (`exit_code = 0`, `completed_zero_findings`) in `Experiment #21`:

- **Shared Execution Path:** Both controlled benchmark (`Experiment #3`) and real-world corpus (`Experiment #21`) runs execute via `prepare_workspace(..., input_shape="file")` (`src/gamut/scanners/workspace.py`) and `run_scanner_adapter` (`src/gamut/scanners/adapters.py`) in `src/gamut/worker/runner.py`, preserving the `.github/workflows/<file>` path structure under `/work`.
- **Controlled Static Input-Path Probes (Isolated Validation Only):** To rule out input-path or container-invocation defects without altering benchmark cases, corpus observations, or database records, isolated static probes were executed against synthetic non-production fixtures:
  - **Octoscan (`0.1.7`):** Probes on both `.github/workflows/probe.yml` and `.github/workflows/probe.yaml` completed with `exit_code = 2` and detected `dangerous-checkout` and `expression-injection`. In offline mode (`--network=none`), Octoscan logs `[INFO] Could not connect to Internet, skipping "repo-jacking" rule.` Thus, zero corpus findings are **not** caused by an input-path defect; they reflect Octoscan's narrow rule triggers and corpus characteristics (and do *not* imply the 650 workflows contain no security weaknesses).
  - **Gitleaks (`8.30.1`):** A synthetic non-allowlisted key was detected as `generic-api-key` (`exit_code = 1`, redacted), whereas AWS's official documentation example key (`AKIAIOSFODNN7EXAMPLE`) was ignored by Gitleaks's built-in default allowlist (`exit_code = 0`). Thus, zero corpus findings indicate no hardcoded secrets detectable by the configured Gitleaks rules in these 650 public workflow files (not that the repositories are secret-free elsewhere).
- **Disclosure:** These static probes were isolated validation checks only and were **not** added to `Experiment #3`, `Experiment #21`, or any benchmark/corpus metric.

---

## 10. System Architecture and Implementation

- **Backend:** Python `3.13.18`, FastAPI (`>=0.115`), Pydantic v2 (`>=2.9`), SQLAlchemy 2.0 (`>=2.0`), Alembic (`>=1.14`), PyYAML (`>=6.0`), `ruamel.yaml` (`>=0.18`), `jsonschema` (`>=4.23`), `httpx` (`>=0.27`), Uvicorn (`>=0.32`).
- **Database:** PostgreSQL 16 (`127.0.0.1:5433/gamut`, least-privilege `gamut_app`; isolated `gamut_test` with `gamut_app_test`).
- **Frontend:** React `18.3.1`, TypeScript `5.6.3`, Vite `5.4.11`.
- **Execution & Testing:** Offline Docker (`--network=none`), Pytest (`>=8.3`), Ruff (`>=0.8`), Playwright (`1.66.0`).

```mermaid
flowchart LR
  UI["React 18 + Vite Dashboard\n(9 Views, Light/Dark)"] -->|/api/v1/*| API["FastAPI Backend\n(Evaluation, Corpus, Lab, AI)"]
  API --> DB[("PostgreSQL 16\n16 Tables + SKIP LOCKED Queue")]
  API --> MUT["Mutation & Validation Engine\n(ruamel.yaml + jsonschema)"]
  WRK["Background Worker\n(gamut worker / auto-worker)"] -->|Claim Jobs| DB
  WRK -->|Mount Read-Only| DKR["8 Pinned Docker Scanners\n(--network=none)"]
  DKR -->|Raw JSON| NORM["Normalizer & Matcher\n(Overlap / Tolerance / Twin)"]
  NORM --> DB
  API -->|Optional Advisory| LLM["AI Providers\n(Gemini / Ollama / OpenAI-compat)"]
```

---

## 11. Dashboard Documentation and Result Acquisition Guide

| Dashboard | Research Purpose | Primary API Endpoints & Parameters | Retrieval / Export |
|---|---|---|---|
| **Overview** (`GuideTab.tsx`) | Platform identity, live KPIs, 8-scanner capability matrix, evaluable recall summary | `GET /api/v1/part-a/guide-summary`, `GET /api/v1/corpus/capabilities`, `GET /api/v1/metrics/benchmark?tolerance=overlap&replicates=200`, `GET /api/v1/corpus/overview`, `GET /api/v1/scanners?limit=50` | Live UI + JSON endpoints |
| **Controlled Benchmark** (`BenchmarkPartATab.tsx`) | Recall matrix, Wilson & cluster-bootstrap CIs (`replicates=1000`), twin controls, YAML diffs | `GET /api/v1/metrics/benchmark?tolerance={overlap\|lines_2\|lines_5\|whole_step}&replicates=1000`, `GET /api/v1/part-a/workflows`, `GET /api/v1/part-a/cases/{case_id}/detail`, `GET /api/v1/cases/{case_id}/evaluation` | `GET /api/v1/part-a/exports/json`, `GET /api/v1/part-a/exports/csv` |
| **Scanner Comparison** (`ScannersTab.tsx`) | Cross-scanner recall, pairwise Jaccard overlap, runtime stats, disagreements | `GET /api/v1/part-a/disagreements`, `GET /api/v1/part-a/scanner-execution-stats`, `GET /api/v1/metrics/benchmark` | Export via `/part-a/exports/{json\|csv}` |
| **Validation & Quality** (`AuditQualityTab.tsx`) | Ground-truth review decisions, audit summary, tolerance sensitivity | `GET /api/v1/part-a/audit-quality`, `GET /api/v1/audit/summary`, `GET /api/v1/audit/queue` | Read-only JSON + SQL `audit` / `case` |
| **Dataset Lineage** (`V1VsV2Tab.tsx`) | Baseline dataset versioning and reproducibility manifest verification | `GET /api/v1/part-a/v1-vs-v2`, `GET /api/v1/part-a/reproducibility-manifest` | JSON manifest & SHA-256 verification |
| **Real-World Corpus** (`CorpusPartBTab.tsx`) | Native findings, density, coverage, runtime, reliability, unresolved local refs | `GET /api/v1/corpus/overview`, `GET /api/v1/corpus/workflows`, `GET /api/v1/corpus/workflows/{id}/findings`, `GET /api/v1/metrics/corpus/{coverage\|agreement\|runtime\|reliability}` | `GET /api/v1/corpus/exports/json`, `GET /api/v1/corpus/exports/csv` |
| **Interactive Lab** (`LabTab.tsx`) | Custom mutations, YAML uploads, live async queued scanning | `GET /api/v1/lab/workflows`, `POST /api/v1/mutations/preview`, `POST /api/v1/uploads`, `POST /api/v1/experiments`, `GET /api/v1/experiments/{id}/results` | `GET /api/v1/experiments/{id}/export` |
| **AI Analysis** (`AiInsightsTab.tsx`) | Advisory narrative, why-missed explanation, filter drafting, finding clustering | `GET /api/v1/ai/status`, `POST /api/v1/ai/{narrative\|why-missed\|filter\|cluster\|mapping-draft}` | JSON responses (`ai_call` audit log) |
| **About this Project** (`AboutTab.tsx`) | Methodology summary, disclosures, reproducibility manifest | `GET /api/v1/part-a/reproducibility-manifest` | Read-only documentation & manifest |

---

## 12. Research References

[1] I. Koishybayev, A. Nahapetyan, R. Zachariah, S. Muralee, B. Reaves, A. Kapravelos, and A. Machiry, "Characterizing the security of GitHub CI workflows," in *Proc. 31st USENIX Security Symposium (USENIX Security 22)*, 2022. [Online]. Available: `https://www.usenix.org/conference/usenixsecurity22`  
[2] S. Muralee, I. Koishybayev, A. Nahapetyan, G. Tziantzioulis, A. Machiry, and A. Kapravelos, "ARGUS: A framework for staged static taint analysis of GitHub workflows and actions," in *Proc. 32nd USENIX Security Symposium (USENIX Security 23)*, 2023.  
[3] A. Nahapetyan, S. Muralee, et al., "COSSETER: GitHub Actions permission reduction using demand-driven static analysis," in *Proc. IEEE Symposium on Security and Privacy (S&P)*, 2024.  
[4] S. Muralee et al., "Action Required: A mixed-methods study of security practices in GitHub Actions," in *Proc. Network and Distributed System Security Symposium (NDSS)*, 2024.  
[5] "An empirical study on workflows and security policies in popular GitHub repositories," in *Proc. IEEE/ACM 1st International Workshop on Software Vulnerability (SVM)*, 2023.  
[6] M. Fares, Y. Gamage, and B. Baudry, "Unpacking security scanners for GitHub Actions workflows," Université de Montréal & KTH Royal Institute of Technology, 2025. Dataset DOI: `10.5281/zenodo.23129389`, Code: `https://github.com/sparkrew/github-actions-security`.  
[7] B. Dolan-Gavitt, P. Hulin, E. Kirda, T. Leek, A. Mambretti, W. K. Robertson, F. Ulrich, and R. Whelan, "LAVA: Large-scale automated vulnerability addition," in *Proc. IEEE Symposium on Security and Privacy (S&P)*, 2016.  
[8] Y. Jia and M. Harman, "An analysis and survey of the development of mutation testing," *IEEE Transactions on Software Engineering*, vol. 37, no. 5, pp. 649–678, Sept.–Oct. 2011, doi: `10.1109/TSE.2010.62`.  
[9] E. B. Wilson, "Probable inference, the law of succession, and statistical inference," *Journal of the American Statistical Association*, vol. 22, no. 158, pp. 209–212, 1927.  
[10] B. Efron and R. J. Tibshirani, *An Introduction to the Bootstrap*. New York, NY, USA: Chapman & Hall, 1993.  
[11] OASIS Standard, "Static Analysis Results Interchange Format (SARIF) Version 2.1.0," 2020. [Online]. Available: `https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html`  
[12] GitHub, "Security hardening for GitHub Actions," GitHub Docs. [Online]. Available: `https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions`  
[13] Pinned Scanner Releases (`scanners.lock`): `zizmor v1.33.1` (`zizmorcore/zizmor`), `poutine v1.1.6` (`boostsecurityio/poutine`), `actionlint v1.7.12` (`rhysd/actionlint`), `semgrep v1.188.0` (`semgrep/semgrep-rules@8eb1ac1`), `scharf v1.4.2` (`cybrota/scharf`), `gitleaks v8.30.1` (`gitleaks/gitleaks`), `scorecard v5.7.0` (`ossf/scorecard`), `octoscan v0.1.7` (`synacktiv/octoscan`).

---

## 13. Research Limitations and Threats to Validity

1. **Pending Independent Human Validation (`audit = 0`):** Ground-truth cases (`300`) were reviewed by a single author; independent `R1`/`R2` human review and Cohen's $\kappa$ remain **pending**. Automated matching does not substitute for independent human review.
2. **Hardened-Baseline Conflicts & Safe-Twin Metric Scope:** While differential twin-only spurious alerts were `0/1,262` at `overlap`, `10/1,262` (`0.79%`) evaluable pairs (`11` at `lines_2`, `16` at `lines_5`, `2/946` at `whole_step`) had a class-matched hardened-baseline finding that was also inherited by the paired twin (`baseline_conflict_hardened_match`), and `747/2,400` twin runs emitted non-matching/out-of-scope findings. These `10` pairs raise a target-region cleanliness eligibility concern requiring explicit scientific disclosure; no cases were silently removed or re-scored.
3. **Smaller `whole_step` Denominator (`946` vs `1,262`):** Step-level YAML boundaries apply only to step-scoped cases, so `whole_step` metrics (`946` evaluable pairs) are not directly comparable to line-tolerance denominators (`1,262`) without accounting for scope differences.
4. **Octoscan Offline Rule Scope:** Under `--network=none`, `octoscan v0.1.7` skips its online `repo-jacking` check, and its narrow static rules produced `0/650` corpus findings despite detecting weaknesses in controlled probes.
5. **Gitleaks Rule Scope & Allowlist:** `gitleaks v8.30.1` inspects only the standalone workflow files with its built-in default rules and example-key allowlist; `0/650` corpus findings do not establish absence of secrets elsewhere in those repositories.
6. **No Corpus Precision / F1:** Real-world corpus workflows (`650`) lack exhaustive negative ground truth.
7. **Partial AI Advisory Coverage:** `81/180` sampled corpus AI triage calls failed due to provider/quota limits.
8. **Legacy Multi-Hunk Spans (`25` `T1` Cases):** Twenty-five early `T1` cases retain legacy multi-hunk line spans.
9. **Single-File Context Boundary (`159` Corpus Workflows):** `159` corpus workflows have unresolved local references.
10. **Small Sample Sizes for Rare Operators:** `I2` (`3`), `S2` (`1`), and `U3` (`2`) have low counts due to target rarity in the 57 baselines.
11. **License Verification Scope:** All `30` corpus repositories' root license files (`15` MIT, `15` Apache-2.0) were verified and SHA-256-hashed at their exact pinned commits (`LICENSE`, `LICENSE.txt`, `LICENSE.md`, including manual MIT confirmation for `microsoft/msquic`). However, root repository license verification does not establish the licensing status of every individual workflow file or embedded third-party component.

---

## 14. Recommendations for Research Paper Preparation

1. **Defensible Core Contributions:** Differential `(hardened, mutant, safe_twin)` benchmarking across 8 offline pinned scanners (`7,200` runs, `0` failures), line-tolerance sensitivity (`octoscan` `49.1%` -> `91.2%`), validated static-input contrast with real-world corpus findings (`5,200` runs, `10,158` findings, including `octoscan`/`gitleaks` `0`-finding corpus behavior), and transparent disclosure of `0/1,262` differential twin-only spurious alerts alongside `10/1,262 (0.79%)` hardened-baseline conflict pairs.
2. **Claims to Avoid:** Do not claim independent human inter-rater $\kappa$ (pending), corpus precision/F1, that `100.0%` twin non-spurious rate proves all twins are globally clean, or that `octoscan`/`gitleaks` zero corpus findings prove scanner failure or secret-free repositories.
3. **Required Pre-Submission Action:** Execute the blinded 60-case `R1`/`R2`/`R3` human review protocol (`/api/v1/audit/queue`, `/api/v1/audit/labels`, `/api/v1/audit/adjudicate`) to populate `audit` and compute Cohen's $\kappa$.
