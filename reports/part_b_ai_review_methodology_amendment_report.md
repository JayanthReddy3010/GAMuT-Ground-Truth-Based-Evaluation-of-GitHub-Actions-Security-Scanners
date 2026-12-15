# GAMuT — Step 1 Report: Part B AI-Assisted Finding Review Methodology Amendment

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Verdict:** **COMPLETED**

---

## 1. Objective

Formalize the project-owner-approved methodological deviation replacing the original Part B two-independent-human-reviewer finding-labelling process (§27.2) with an **AI-assisted advisory finding-review process**, define the complete review protocol and data-separation rules, and document all preserved baseline facts and deferred decisions without starting any AI finding reviews.

---

## 2. Documents Inspected

1. `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md` (§26.4–26.5, §27.1–27.3).
2. `/home/gjaya/gamut/GAMUT_ANTIGRAVITY_HANDOVER.md`.
3. `reports/part_b_batch3_independent_audit_and_gap_closure_report.md` (combined Part B counts: `411` imported, `408` eligible, `3` excluded, `7,045` findings, `180`-item Exp `#7` sample, `0` human labels, `GAP-02` / `GAP-03`).
4. `reports/part_b_complete_implementation_and_correction_report.md`.
5. `docs/phase5_protocol_addendum_v1.md` and `docs/phase5_part_b_finding_label_sampling.md`.

---

## 3. Documents Created or Modified

- **Created:** `docs/part_b_ai_assisted_finding_review_methodology_amendment.md` (16 sections covering purpose/scope, historical baseline, owner-approved deviation, AI advisory methodology, label definitions, evidence requirements, protocol, sampling/coverage, reproducibility/traceability, data separation, permitted metrics & reporting restrictions, threats to validity, preserved baseline limitations, deferred decisions, impact on the original plan, and approval status).
- **Created:** `reports/part_b_ai_review_methodology_amendment_report.md` (this report).
- **Modified:** None (the authoritative plan, `GAMUT_ANTIGRAVITY_HANDOVER.md`, code, schemas, and historical reports were left unmodified).

---

## 4. Summary of Approved Methodological Change

- **Original §27.2 Methodology (Preserved as Historical Baseline):** Random stratified sample (~`30` findings/scanner after duplicate collapse, fixed seed), two independent human reviewers (`R1`, `R2`), third-person adjudication (`R3`), `true_positive` / `false_alarm` / `unclear`, Cohen's kappa, and human-validated precision + Wilson 95% CIs.
- **Approved Part B Amendment:** Because independent human reviewers are unavailable, the project owner approved replacing the human-labelling execution route with **AI-assisted advisory assessments** using the same three-category vocabulary (`true_positive`, `false_alarm`, `unclear`), strictly grounded in stored workflow YAML, line context, provenance, and scanner evidence, with mandatory `unclear` when evidence is insufficient.
- **Non-Equivalence:** AI assessments are explicitly disclosed as **advisory** and are never represented as independent human ground truth, human consensus, Cohen's kappa, or human-validated scanner precision.

---

## 5. Separation Between AI Assessments and Human Labels

The amendment enforces a four-layer separation:
1. **Original scanner findings (`finding` / `execution`):** Immutable source evidence; never modified or overwritten.
2. **AI advisory assessments:** Stored separately from scanner findings and human-label tables (exact storage design deferred to a future authorized step; no schema changes made here).
3. **Genuine human assessments (`finding_label`):** Reserved exclusively for genuine human reviewer decisions (`0` rows in live `gamut`); empty human-review records must never be converted into AI assessments.
4. **Reporting:** All metrics, tables, and API/UI outputs must explicitly distinguish native findings, AI advisory assessments, and genuine human labels.

---

## 6. Sampling Decisions Resolved & Deferred

- **Resolved / Preserved Facts:**
  - The existing `180`-item `finding_sample_item` sample covers Experiment `#7` only (`6` scanners × `30`) and does **not** represent the combined `408`-workflow / `7,045`-finding Part B corpus (`Experiments #7, #15, #16`).
  - `gitleaks` (`0` findings) and `octoscan` (`0` findings) across all `408` eligible workflows have non-estimable finding-level precision.
  - `GAP-02` (`373/388` catalog repos licence-unverified) and `GAP-03` remain open and are **not** closed by this amendment.
- **Deferred Decisions Requiring Owner Approval (Before Step 2+):**
  1. **Review Coverage Scope:** Whether to review all `7,045` findings, a new stratified sample across `Experiments #7, #15, #16`, or the existing `180`-item Experiment `#7` sample.
  2. **AI Model & Multi-Model Policy:** Which model(s) to use and whether a second model or repeated runs are required.
  3. **Storage & Schema Design:** Dedicated PostgreSQL table (future migration) vs. versioned JSON artifacts + API/UI integration.
  4. **Advisory Estimate Reporting:** Whether to compute/display an explicitly named `AI-assessed advisory estimate` alongside `unclear` bounds.

---

## 7. Targeted Verification Performed

| Check | Result | Notes |
| --- | --- | --- |
| Amendment reflects approved deviation & preserves §27.2 baseline | **PASS** | Verified in `docs/part_b_ai_assisted_finding_review_methodology_amendment.md` §§2–4, §15 |
| AI assessments consistently framed as advisory, not human ground truth | **PASS** | Verified across §§3–5, §§10–12 |
| `GAP-02` / `GAP-03` not claimed closed | **PASS** | Explicitly preserved as open in §13 |
| Referenced filenames and paths exist | **PASS** | Verified `GAMuT_Final_Implementation_Plan_improved.md`, `docs/phase5_protocol_addendum_v1.md`, `reports/part_b_batch3_independent_audit_and_gap_closure_report.md` |
| Main repo `git status --short docs/` | **PASS** | Only `docs/part_b_ai_assisted_finding_review_methodology_amendment.md` added in `docs/` |
| Sanitized publication repo (`/home/gjaya/gamut_github_publication`) | **PASS** | `git status --short` clean (unmodified) |
| Backend tests / Docker / frontend build / DB preservation audit | **NOT REQUIRED** | Documentation-only change; no code, config, schema, or data modified |

---

## 8. Explicit Scope & Non-Execution Confirmations

- **No findings reviewed & no AI labels generated:** `0` findings were reviewed and `0` AI labels were generated.
- **No corpus, scanner, database, Part A, or publication-repository changes:** No workflows imported, no scanners run, no database schemas or records modified, no Part A results altered, and `/home/gjaya/gamut_github_publication` untouched.

---

## 9. Final Verdict

**COMPLETED**
