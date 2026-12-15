# GAMuT — Part B Methodology Amendment: AI-Assisted Advisory Finding Review

**Status:** Owner-Approved Active Methodology Amendment (Subordinate to `GAMuT_Final_Implementation_Plan_improved.md`, which remains unmodified)
**Date:** 2026-12-15
**Effective Scope:** Part B Real-World Corpus Native Scanner Finding Review (superseding the human-labelling execution route under §27.2 as an explicitly disclosed methodological deviation)

---

## 1. Purpose and Scope

This document formalizes the project-owner-approved methodological amendment for **Part B** (real-world GitHub Actions corpus evaluation). It replaces the original two-independent-human-reviewer finding-labelling process (§27.2 of `GAMuT_Final_Implementation_Plan_improved.md`) with a structured, evidence-backed **AI-assisted advisory finding-review process**.

- **In Scope:** Definition of the approved deviation, the AI advisory review protocol, label vocabulary, evidence and traceability requirements, data separation rules, permitted reporting metrics, threats to validity, and explicitly deferred implementation/sampling decisions.
- **Out of Scope:** Executing AI reviews on existing findings, generating AI labels, modifying database schemas, modifying scanner execution/matching logic, expanding the corpus, or closing `GAP-02` / `GAP-03`.

---

## 2. Original Plan Methodology (Historical Baseline Preserved)

The sole authoritative implementation plan (`GAMuT_Final_Implementation_Plan_improved.md`, §8.3 and §27.2) specifies the following original Part B finding-label methodology, which is preserved unchanged in the plan as the historical baseline:

- **Sampling:** A random sample of native scanner findings — approximately `30` findings per scanner — stratified by weakness class with a fixed, recorded random seed, after collapsing duplicates (same scanner, rule, file, and line).
- **Blinding:** Hide scanner name where practical; show workflow YAML with flagged lines highlighted, rule message, and surrounding context.
- **Reviewers & Adjudication:** Two independent human reviewers (`R1`, `R2`) assigning `true_positive`, `false_alarm` (with a false-alarm reason category), or `unclear`, with disagreements adjudicated by a third human reviewer (`R3`).
- **Agreement & Precision:** Report human inter-reviewer Cohen's kappa, precision `TP / (TP + FP)` (excluding `unclear`), Wilson 95% confidence intervals, and lower/upper sensitivity bounds treating `unclear` as `false_alarm` or `true_positive`.

---

## 3. Project-Owner-Approved Deviation

Because independent human reviewers (`R1`, `R2`, `R3`) are unavailable for Part B finding annotation, the project owner has explicitly approved replacing the original human-labelled finding-review process with an **AI-assisted advisory finding-review process**:

- This is a **deliberate methodological deviation approved by the project owner**, not an accidental implementation difference or silent omission.
- The original §27.2 human-review requirements remain documented as historical context and are **not** claimed to have been satisfied.
- AI assessments are strictly **advisory** and must **never** be represented as independent human ground truth, human consensus, or human-validated scanner precision.

---

## 4. New AI Advisory Review Methodology

Under the amended Part B methodology:

1. AI reviewers examine actual stored scanner findings together with their associated workflow YAML, line context, provenance, and scanner execution evidence.
2. AI assigns advisory labels using the three-category vocabulary (`true_positive`, `false_alarm`, `unclear`).
3. Every assessment must include a concise technical explanation grounded in the supplied evidence, citing relevant YAML lines/references where available.
4. If essential evidence is missing, ambiguous, incomplete, or contradictory, the AI must assign `unclear` with an explicit explanation rather than guessing.
5. AI advisory assessments are stored separately from immutable scanner findings and separately from any genuine human labels (`finding_label`), and all reporting must clearly distinguish AI advisory outputs from human-labelled ground truth.

---

## 5. Advisory Label Definitions

Every AI advisory assessment uses exactly one of the following three labels:

- **`true_positive`:** The available evidence supports that the scanner finding identifies a genuine security-relevant issue or weakness in the supplied workflow context.
- **`false_alarm`:** The available evidence supports that the scanner finding does not represent the identified security issue or weakness in the supplied workflow context (e.g., not exploitable in context, benign/lint-only noise, wrong location, or unsupported pattern match).
- **`unclear`:** The available evidence is insufficient, ambiguous, incomplete, or contradictory to make a defensible classification (for example, missing local reusable workflow/action context, truncated metadata, or ambiguous trigger/input provenance).

Reviewers must **not** force a `true_positive` or `false_alarm` classification when evidence is insufficient.

---

## 6. Evidence Requirements

### 6.1 Required Review Input

Each finding assessment must be constructed from verifiable stored project evidence:

- Finding ID and Workflow ID.
- Scanner name and scanner version.
- Scanner rule ID, finding message, severity, and available metadata.
- Weakness class (`mapped_class`), if available.
- Original workflow YAML and relevant flagged lines with surrounding context.
- Repository and source provenance (`source_repo`, `path`, `commit_sha`, `licence`).
- Relevant scanner execution evidence (`execution_id`, `status`, `raw_output_hash` / evidence reference).

Missing evidence must **never** be fabricated. If essential evidence is unavailable, the assessment must be `unclear` with the missing evidence explicitly stated.

### 6.2 Required Assessment Output Fields

Every AI advisory assessment record must capture:

- Assigned advisory label (`true_positive`, `false_alarm`, or `unclear`).
- Concise technical explanation.
- Specific evidence supporting the assessment.
- Relevant YAML line numbers or workflow references, where available.
- Confidence or uncertainty description (only if supported by the chosen review design; never fabricated).
- Missing evidence or context limitations (e.g., `has_unresolved_local_refs`).
- AI model identity and model version (when available; never invented).
- Review prompt / protocol version identifier.
- Assessment timestamp (UTC ISO-8601).

---

## 7. AI Review Protocol

1. **Deterministic Input Assembly:** Construct each review packet directly from stored PostgreSQL (`finding`, `execution`, `scanner`, `variant`, `workflow`) and disk workflow YAML records using a fixed, versioned template.
2. **Prompt & Protocol Versioning:** Use a fixed, recorded review prompt and protocol version for all assessments in a review run.
3. **Untrusted Data Framing:** Treat workflow YAML, comments, and scanner messages as untrusted data (never executable instructions or prompts).
4. **Evidence-First Classification:** Evaluate whether the flagged lines and workflow context genuinely exhibit the weakness described by the rule/class; assign `unclear` whenever external/local context (`has_unresolved_local_refs`) or missing evidence prevents a defensible decision.
5. **Traceability Recording:** Persist the finding ID, workflow ID, prompt/protocol version, model identity/version (when available), timestamp, label, explanation, and cited evidence references.
6. **Optional Multi-Run / Second-Model Designs:** Repeated AI assessments or cross-checking with a second AI model are **optional** design choices requiring explicit project-owner approval and are not mandatory under this amendment.

---

## 8. Sampling and Coverage Considerations

- **Historical Context:** The original §27.2 design targeted ~30 deduplicated findings per scanner stratified by weakness class (`240` findings across `8` scanners).
- **Current Baseline Limitation:** The existing `180`-item sample in `finding_sample_item` (`6 × 30` findings for `actionlint`, `poutine`, `scharf`, `scorecard`, `semgrep`, `zizmor`) was drawn from **Experiment #7 only** (`78` eligible workflows) and does **not** represent the combined `408`-workflow Part B corpus (`Experiments #7, #15, #16`, `7,045` findings).
- **Zero-Finding Scanners:** `gitleaks` and `octoscan` produced `0` findings across all `408` eligible workflows; their finding-level precision/TP rate is not estimable.
- **Explicitly Unresolved Scope Choice:** Whether the AI advisory review will cover (a) a newly drawn stratified sample across the combined `7,045` findings, (b) the existing `180`-item Experiment #7 sample, or (c) all `7,045` findings is an **explicit decision deferred for project-owner approval** (see Section 14). No sample size or representativeness claim is invented here.
- **Required Coverage Accounting:** Any future AI review report must explicitly report:
  1. Total eligible finding population.
  2. Sampling design (or full-population scope) and fixed seed (if sampled).
  3. Findings actually reviewed vs. unreviewed.
  4. Findings excluded and exclusion reasons.
  5. Findings classified `unclear` due to insufficient evidence.

---

## 9. Reproducibility and Traceability

To ensure reproducibility without overclaiming human equivalence:

- Record the exact review prompt text/version and protocol version.
- Record AI model name and version (where available from the provider/session).
- Keep input construction deterministic and traceable to `(finding_id, workflow_id, execution_id, raw_output_hash)`.
- Preserve immutable links between every AI advisory assessment and its source scanner finding.

---

## 10. Data Separation and Preservation

GAMuT enforces strict conceptual and storage separation across four layers:

1. **Original Scanner Findings (`finding` / `execution`):** Immutable source evidence; never overwritten or modified by AI labels.
2. **AI Advisory Assessments:** Separately stored review outputs (storage format/table/artifact to be finalized in a future authorized implementation step; no schema changes are introduced in this step).
3. **Genuine Human Assessments (`finding_label`):** Separate records reserved exclusively for genuine human reviewer decisions (`0` rows in live `gamut` today). Empty human-review records must **never** be silently converted into AI assessments.
4. **Final Reporting:** Every table, chart, API field, and narrative report must explicitly label whether figures derive from native scanner findings, AI advisory assessments, or genuine human labels.

---

## 11. Permitted Metrics and Reporting Restrictions

### Permitted
- Counts and proportions of AI-assigned advisory labels (`true_positive`, `false_alarm`, `unclear`).
- Reviewed vs. unreviewed finding counts and exclusion counts.
- AI `unclear` proportion (overall and by scanner/class).
- Advisory label distributions by scanner and weakness class, where supported by coverage.
- Evidence coverage, unresolved-local-ref rates, and review limitations.

### Prohibited
AI advisory labels must **never** be calculated or presented as:
- Human precision or human-validated precision.
- Human ground truth.
- Scanner accuracy or recall.
- Human inter-reviewer agreement or Cohen's kappa.
- Human `R1`/`R2`/`R3` adjudication results.
- Single combined scanner scores or definitive scanner rankings.

If an AI-derived precision-like ratio (`AI_TP / (AI_TP + AI_FA)`) is later proposed, it must be explicitly named an **AI-assessed advisory estimate**, accompanied by its `unclear` sensitivity bounds and full methodology disclosure, and must never be presented as human-validated precision.

---

## 12. Threats to Validity

1. **Lack of Independent Human Ground Truth:** AI models can share blind spots with static scanners or misinterpret complex workflow semantics; AI agreement with itself or another model does not establish human ground truth.
2. **Incomplete Repository Context:** `130` eligible Part B workflows (`133` total including `3` invalid) have `has_unresolved_local_refs = true` (local `./...` actions or reusable workflows not fetched in single-file/partial-context mode), limiting exploitability verification.
3. **Class Imbalance & Zero-Finding Scanners:** `gitleaks` (`0` findings) and `octoscan` (`0` findings) yield no findings to review, while `zizmor` (`2,641`) and `scorecard` (`1,548`) dominate raw finding volume.
4. **Model & Prompt Sensitivity:** AI classifications can vary across model versions and prompt wording; fixed prompt/protocol versioning mitigates but does not eliminate this threat.

---

## 13. Preserved Baseline Facts & Current Limitations

As verified in `reports/part_b_batch3_independent_audit_and_gap_closure_report.md` (and preserved unchanged by this amendment):

- **Combined Part B Corpus:** `411` imported workflow rows (`408` eligible unique workflows, `3` invalid/excluded).
- **Combined Native Scanner Findings:** `7,045` total across `3,264` canonical executions (`Experiments #7, #15, #16`).
- **Existing Human-Review Sample:** `180` items in `finding_sample_item` from Experiment `#7` only (`6` scanners × `30`).
- **Genuine Human Labels:** `0` rows in `finding_label`; human precision and Wilson 95% confidence intervals remain **not estimable** (`null`).
- **Zero-Finding Scanners:** `gitleaks` (`0` findings) and `octoscan` (`0` findings) across all `408` eligible workflows; finding-level precision is not estimable.
- **Unresolved Audit Gaps:** `GAP-02` (`373/388` catalog repositories licence-unverified) and `GAP-03` remain separate open audit matters and are **not** closed by this methodology amendment.

---

## 14. Explicitly Deferred Decisions (Requiring Owner Approval)

The following decisions are intentionally left open and require explicit project-owner approval before Step 2+ execution:

1. **Review Coverage Scope:** Whether AI advisory review will evaluate all `7,045` findings, a newly drawn stratified sample across `Experiments #7, #15, #16`, or the existing `180`-item Experiment `#7` sample.
2. **AI Model & Multi-Model Policy:** Which AI model(s) will perform the advisory review and whether a second independent AI model or repeated runs are required.
3. **Storage & Schema Design:** Whether AI advisory assessments will be stored in a dedicated new PostgreSQL table (via a future authorized Alembic migration) or versioned JSON artifacts + read-only API/UI integration.
4. **AI-Assessed Advisory Estimate Reporting:** Whether to compute and display an explicitly labelled `AI-assessed advisory estimate` alongside `unclear` bounds in the Part B dashboard.

---

## 15. Impact on the Original Implementation Plan

- `GAMuT_Final_Implementation_Plan_improved.md` is **not modified**; its §27.2 human-review specification remains the authoritative baseline.
- This amendment acts as a **subordinate, disclosed methodological addendum** for Part B (analogous to `docs/phase5_protocol_addendum_v1.md` for Part A), ensuring full transparency in project documentation and any resulting research report.

---

## 16. Approval Status and Date

- **Methodology Deviation Approved By:** Project Owner
- **Amendment Formalization Date:** 2026-12-15
- **Step 1 Status:** Formalized and ready for project-owner review (no AI finding reviews executed yet).
