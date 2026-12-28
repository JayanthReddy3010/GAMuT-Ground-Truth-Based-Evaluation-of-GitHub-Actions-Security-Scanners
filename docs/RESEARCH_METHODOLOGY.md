# GAMuT Research Methodology

**Purpose:** Explains GAMuT's scientific evaluation design across **Part A** (controlled mutation ground-truth benchmark) and **Part B** (real-world workflow corpus observation), together with the implemented matching rules, statistical metrics, and methodological boundaries.

---

## 1. Evaluation Philosophy & Part A vs. Part B

GAMuT separates controlled ground-truth measurement from unlabelled real-world observation:

| Dimension | Part A — Controlled Mutation Benchmark | Part B — Real-World Corpus Observation |
|---|---|---|
| **Primary Question** | How accurately do scanners detect and localize known injected weaknesses without spurious alarms on paired safe twins? | What native signal density, pairwise agreement, runtime, and reliability do scanners exhibit on real-world workflows? |
| **Ground Truth** | Deterministic `(hardened, mutant, safe_twin)` triplets with human-reviewed labels and capability scoping | No exhaustive ground truth; never used for recall or precision |
| **Canonical Experiment** | `Experiment #3` (`300` accepted cases, `7,200` canonical executions) | `Experiment #21` (`650` eligible workflows from `30` repos, `5,200` executions) |
| **Primary Metrics** | Capability-scoped Recall, Wilson 95% CI, Cluster-bootstrap 95% CI, Twin-control pass rate, Tolerance sensitivity | Native signal rate, Pairwise Jaccard agreement, Execution runtime & reliability |

- **Part B Corpus (`Experiment #21`):** Evaluates `650` eligible real-world workflows (`5,200` executions across `8` scanners). Because real-world workflows lack exhaustive ground truth, Part B reports native signal density, pairwise Jaccard agreement, and execution reliability—never recall or precision.

---

## 2. Population and Counting Conventions

Canonical restored-seed database counts (`data/seed/gamut_seed.sql.gz`) reflect the union of all project scopes, whereas published Part A and Part B metrics report specific experiment populations:

| Entity | Canonical Seed Count | Breakdown & Relationship to Scientific Populations |
|---|---:|---|
| `workflow` | `711` | `37` Part A base workflows (`part='A'`) + `653` Part B corpus workflows (`part='B'`, of which `650` eligible workflows executed in `Experiment #21`) + `20` `synthetic` probe/test workflows + `1` baseline `upload` workflow |
| `case` | `315` | `300` canonical Part A v2 benchmark cases (`id 1..300`, `Experiment #3`) + `15` Interactive Lab cases (`id 301..315`, `source='interactive'`) |
| `execution` | `16,136` | Includes `7,200` Part A canonical executions (`Experiment #3`: `300` cases × `3` triplet variants × `8` scanners) + `5,200` Part B executions (`Experiment #21`: `650` workflows × `8` scanners) + earlier/interactive/corpus runs |
| `match` | `9,284` | Part A `Experiment #3` 3-way differential match rows across `300` cases × `8` scanners × `4` tolerances (excluding unsupported/excluded pairs; never populated for Part B or Lab) |

---

## 3. Controlled Mutation Engine & Ground Truth (Part A)

- **Workflow Structure:** Each benchmark case derives from a hardened base workflow (`hardened.yml`) into which a single deterministic mutation is injected (`mutant.yml`), paired with a structurally matched safe control (`twin.yml`).
- **14 Mutation Operators (`src/gamut/mutate/`):**
  - `code_injection` (`I1`, `I2`, `I3`): Untrusted expression interpolation in `run:` scripts, dispatch inputs, and step contexts.
  - `excessive_permissions` (`P1`, `P2`, `P3`): Over-broad workflow or job-level `permissions` (`write-all` / elevated scopes).
  - `unpinned_actions` (`U1`, `U2`, `U3`): Unpinned third-party `uses:` references (mutable tags/branches instead of 40-char commit SHAs).
  - `dangerous_triggers` (`T1`, `T2`): High-risk trigger patterns such as `pull_request_target` / `workflow_run` with untrusted checkout/execution.
  - `secret_exposure` (`S1`, `S2`, `S3`): Synthetic fake-token exposure and unsafe secret handling (`src/gamut/mutate/contexts.py`; strictly synthetic test strings, never real credentials).
- **Validation (`src/gamut/validate/`):** Every generated variant passes safe-YAML parsing, GitHub Actions JSON Schema (`data/schemas/`), and semantic predicate evaluation before acceptance.
- **Capability Scoping (`truth/capability.yaml`, `truth/rule_mappings/`):** Scanners are evaluated only on weakness classes within their registered capability scope (`yes` / `partial` vs. `no`); unsupported `(scanner, class)` pairs are excluded from recall denominators and reported as `N/A` (`unsupported`).

---

## 3. Differential Matching & Tolerances (`src/gamut/match/`)

For each `(experiment, case, scanner, tolerance)`, `matcher.py` evaluates the `(hardened, mutant, twin)` execution triplet across **four location tolerances**:
1. `overlap`: Finding line range overlaps the ground-truth target span.
2. `lines_2`: Finding falls within `±2` lines of the target span.
3. `lines_5`: Finding falls within `±5` lines of the target span.
4. `whole_step`: Finding falls anywhere within the same workflow step/job region.

### Match Outcomes (`public.match`)
- `correct_detection`: Mutant has a mapped finding matching `weakness_class`, file, and tolerance, and neither `hardened` nor `twin` has a spurious matching finding.
- `wrong_location`: Mutant has a mapped finding matching `weakness_class` and file, but outside the tolerance span (and controls are clean).
- `related_non_matching`: Mutant has a mapped finding matching `weakness_class` in another file (and controls are clean).
- `missed`: Controls are clean, but no matching finding was reported on the mutant.
- `spurious_on_twin`: Paired safe twin triggered a matching finding in the target region.
- `unsupported`: Scanner capability for that `weakness_class` is `no`.
- `failed_or_timed_out`: One or more triplet executions failed or timed out.

---

## 4. Implemented Statistical Metrics (`src/gamut/metrics/`)

- **Capability-Scoped Recall (`recall.py`):**
  $$\text{Recall} = \frac{\text{TP}}{\text{TP} + \text{FN}}$$
  where `EVALUABLE_OUTCOMES = {correct_detection, wrong_location, related_non_matching, missed, spurious_on_twin}` (excluding `unsupported` and `failed_or_timed_out`). When `evaluable = False` or denominator is `0`, `recall` is `None` (`"N/A"`).
- **Wilson 95% Score Interval (`intervals.py`):** Exact Wilson score bounds for `tp / n` with `z = 1.96`, clamped to `[0.0, 1.0]`; returns `None` bounds when `n == 0`.
- **Cluster-Bootstrap 95% CI (`bootstrap.py`):** Resamples cases grouped by base `workflow_id` (`DEFAULT_BOOTSTRAP_REPLICATES`, `DEFAULT_BOOTSTRAP_SEED`) to account for within-workflow correlation across operators.
- **Twin-Control Pass Rate (`controls.py`):** Fraction of evaluable cases where `outcome != "spurious_on_twin"`; returns `"0/0 (N/A)"` when denominator is `0`.
- **Pairwise Agreement (`overlap.py`, `agreement.py`):** Jaccard overlap (`compute_jaccard_overlap`) and Cohen's kappa (`compute_cohens_kappa`).

---

## 5. Interactive Lab, AI Advisory Distinction & Preserved Deviations

- **Interactive Lab vs. Benchmark:** Lab (`source='interactive'`) and uploaded workflows (`source='upload'`) never enter Part A or Part B benchmark metrics. Custom edits carry `custom_unvalidated_ground_truth`, and uploads carry `native_scanner_findings_no_ground_truth`.
- **AI Advisory Layer vs. Ground Truth:** Optional Part C AI assessments (`finding_sample_item`, `ai_advisory_assessment`, `ai_call`) are strictly advisory and never alter `case`, `match`, or deterministic recall/metrics.
- **Preserved Scientific Deviations & Limitations:**
  - Part A ground-truth review underwent **single-author human review** with advisory AI checks; independent two-reviewer inter-rater validation (Cohen's kappa) remains pending (`docs/phase5_single_author_review_report.md`).
  - Historical `DEF-05` `T1` span sensitivity is preserved in `results/` and `docs/phase5_v2_matching_and_sensitivity_report.md`.
  - In Part B (`Experiment #21`, `650` workflows), `octoscan` (`0.1.7`) and `gitleaks` (`8.30.1`) each recorded `650/650` `completed_zero_findings` executions (`0` raw and normalized findings) under their documented offline configurations; this observation is specific to `Experiment #21` and must not be generalized as universal scanner ineffectiveness.
