# GAMuT Phase 5 — Checkpoint F: Blinded AI Advisory Review Protocol (`part_a_v2`)

## 1. Purpose and Mandatory Disclosure

This protocol governs the **blinded AI advisory technical review** of the 60-case stratified audit sample from `part_a_v2`.

> **Mandatory Disclosure:** Phase 5 uses an AI-assisted technical review process with single-author human examination and adjudication because independent human reviewers are unavailable. This is a documented deviation from the original two-independent-human-reviewer protocol (`GAMuT_Final_Implementation_Plan_improved.md` §6.10 and §27.1). Human inter-reviewer agreement and Cohen's kappa are not established. AI outputs are strictly **advisory technical observations** and must **never** be treated as independent human ground-truth labels, inserted into human reviewer slots (`R1`/`R2`/`R3`), or used to compute Cohen's kappa.

---

## 2. Review Bundle Specification & Integrity

- **Bundle Path:** `/tmp/gamut_v2_ai_review_bundle.zip`
- **SHA-256:** `a8b6f717202140ca114b9c46c37159289bd34638e7d29b3131c5b6a6bbf0c7ed`
- **Size:** `350,083` bytes
- **Total Archive Entries:** `484` (`4` top-level/docs files + `60 × 8` per-case files)
- **Source Sample:** `data/audit/part_a_v2_audit_sample.json` (`sampling_seed = 42`, `actual_sample_size = 60`)
- **Source Manifest:** `data/bases/part_a_v2_manifest.json` (`c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b`)

### 2.1 Sample Stratification (`60` Cases)

| Weakness Class | Count | Operators Included |
|---|---:|---|
| `excessive_permissions` | 15 | `P1`: 5, `P2`: 5, `P3`: 5 |
| `injection` | 13 | `I1`: 5, `I2`: 3, `I3`: 5 |
| `secrets_exposure` | 11 | `S1`: 5, `S2`: 1, `S3`: 5 |
| `unpinned_dependencies` | 11 | `U1`: 5, `U2`: 4, `U3`: 2 |
| `privileged_triggers` | 10 | `T1`: 5, `T2`: 5 |
| **Total** | **60** | **All 14 operators covered** |

### 2.2 Per-Case Contents (`cases/case_<id>_<class>_<op>/`)

1. `original.yml` — Original base workflow (SHA-256 verified against `part_a_v2_manifest.json`).
2. `hardened.yml` — Hardened base workflow (SHA-256 verified).
3. `mutant.yml` — Mutated workflow (SHA-256 verified).
4. `twin.yml` — Safe-twin workflow (SHA-256 verified).
5. `diff_original_to_hardened.patch` — Unified diff from `original.yml` to `hardened.yml`.
6. `diff_hardened_to_mutant.patch` — Unified diff from `hardened.yml` to `mutant.yml`.
7. `diff_mutant_to_twin.patch` — Unified diff from `mutant.yml` to `twin.yml`.
8. `metadata.json` — Case ID, weakness class, operator specification, `target_path`, `region`, `expected_file`, `line_start..line_end`, content hashes, workflow provenance (`source_repo`, `workflow_path`, `commit_sha`, `licence`, `import_method`, `archetype`), `limitation_note` (if applicable), and independent validation check outcomes.

---

## 3. Blinding Verification

Automated scanning of all `484` archive filenames and file contents confirmed:
- **Zero** occurrences of `experiment_id`, `correct_detection`, `spurious_on_twin`, `wrong_location`, `wilson`, `jaccard`, `part_a_v2_metrics`, `execution_summary`, `poutine`, `actionlint`, `semgrep`, `scharf`, `gitleaks`, `octoscan`, or `frizbee`.
- **Two upstream YAML-literal occurrences** (not benchmark leaks):
  - `case_107_injection_I2`: upstream workflow comments `# zizmor: ignore[...]` in `original.yml` (preserved through `hardened.yml`, `mutant.yml`, `twin.yml`).
  - `case_007_unpinned_dependencies_U2`: upstream workflow `.github/workflows/scorecard.yml` referencing `ossf/scorecard-action`.
- No scanner findings, scanner executions, match outcomes, recall figures, or metrics exist anywhere in the bundle.

---

## 4. Fixed 5-Part Review Rubric

Both fresh AI sessions must evaluate all 60 cases using the exact rubric in `fixed_rubric.md` inside the bundle:

1. **`realistic`**: `plausible` | `implausible` | `uncertain`
2. **`weakness_present`**: `present` | `absent` | `uncertain`
3. **`twin_clean`**: `clean` | `not clean` | `uncertain`
4. **`technical_observations`**: Concrete technical notes (trigger/context validity, unreachable code, `GITHUB_ENV` newline-injection safety, validation consistency, diff ambiguities, external trust/provenance limitations).
5. **`evidence`**: Exact file paths, line numbers, YAML snippets, and reasoning.

---

## 5. Fresh-Session Isolation Instructions

1. **AI Reviewer 1 (ChatGPT — Fresh Session):**
   - Start a **brand-new** ChatGPT conversation with no prior GAMuT benchmark/metrics context.
   - Upload `/tmp/gamut_v2_ai_review_bundle.zip`.
   - Instruct it to follow `README.md`, `fixed_rubric.md`, and `docs/reviewer_guide.md` inside the archive, review all 60 cases, and output structured JSON/Markdown with all 5 rubric fields per case.
2. **AI Reviewer 2 (Antigravity — Fresh Session):**
   - Start a **brand-new** Antigravity conversation (the implementation session that built the bundle and saw Experiment 3 metrics is contaminated and **must not** act as AI Reviewer 2).
   - Provide `/tmp/gamut_v2_ai_review_bundle.zip` in that fresh session with read-only access to the bundle only (do not point it at `results/`, `gamut` DB, or `docs/phase5_v2_*` reports).
   - Instruct it to follow `README.md`, `fixed_rubric.md`, and `docs/reviewer_guide.md` and output structured JSON/Markdown with all 5 rubric fields per case.
3. **Preservation of Raw Advisory Outputs:**
   - Record each session's model name/version, date, prompt text, raw response file path, and SHA-256 before proceeding to Checkpoint G (human examination and adjudication).
