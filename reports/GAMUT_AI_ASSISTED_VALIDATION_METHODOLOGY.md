# GAMuT — AI-Assisted Validation Methodology & Deviation Disclosure

**Date:** 2026-12-15
**Authoritative Plan Reference:** `§6.10`, `§8.3`, `§22`, `§27.1`, `§27.2` of `GAMuT_Final_Implementation_Plan_improved.md`
**Status:** **DOCUMENTED DEVIATION** (Human reviewers `R1`/`R2`/`R3` unavailable)

---

## 1. Original Plan Requirement vs. Why Human Review Was Unavailable

- **Part A (`§6.10`, `§27.1`):** Required two independent human reviewers (`R1`, `R2`) plus a third adjudicator (`R3`) to evaluate a stratified `60`-case sample on three rubric questions (`realistic`, `weakness_present`, `twin_clean`) with Cohen's kappa reported in `audit`.
- **Part B (`§8.3`, `§27.2`):** Required two independent human reviewers (`R1`, `R2`) plus `R3` to label a stratified `180`-finding sample (`~30` per contributing scanner) in `finding_label` (`true_positive`, `false_alarm`, `unclear`) with Cohen's kappa and Wilson 95% precision intervals.
- **Reason for Deviation:** Independent human security reviewers (`R1`, `R2`, `R3`) were unavailable. Neither AI systems nor single-author inspection satisfy the original two-independent-human-reviewer requirement.

---

## 2. Part A — Two-Model AI-Assisted Advisory Review and Single-Author Examination

- **Terminology:** *Two-model AI-assisted advisory review and single-author examination* (never described as independent human review).
- **Sample Origin & Seed:** `60` cases drawn deterministically (`seed = 42`) from `part_a_v2` (`data/audit/part_a_v2_audit_sample.json`, all `60` unique and accepted in `part_a_v2_manifest.json`).
- **v1 Remediation Lineage:** The original `part_a` v1 dataset had `16` documented defects remediated before `part_a_v2` (`data/bases/part_a_manifest.json` preserved separately).
- **Blinded Advisory Bundle:** `/tmp/gamut_v2_ai_review_bundle.zip` (`484` entries, SHA-256 `a8b6f717202140ca114b9c46c37159289bd34638e7d29b3131c5b6a6bbf0c7ed`), stripped of scanner findings, match outcomes, and metrics (two known upstream YAML literal comments disclosed in the blinding report).
- **Two Advisory AI Reviewers:**
  1. Antigravity (Gemini) advisory review report.
  2. ChatGPT (OpenAI GPT-6, dated 2026-12-13) advisory review report (`GAMuT_Independent_Blinded_AI_Advisory_Review.pdf`).
- **Disagreements & Single-Author Examination:** Disagreements (including cases `035, 037, 128, 186, 242, 246, 251, 256`) were consolidated in the Checkpoint F reconciliation register without choosing a winning AI or computing AI Cohen's kappa. The project owner (sole author) subsequently examined all `60` cases (`60/60` `Yes/Yes/Yes`, documented in `docs/phase5_protocol_addendum_v1.md`).
- **What Cannot Be Claimed:** Human inter-reviewer agreement and human Cohen's kappa were **not** established.

---

## 3. Part B — AI-Assisted Advisory Finding Review (`part_b_amendment_2026_12_15`)

- **Sample Origin & Seed:** `180` deduplicated findings (`seed = 42`, `30` each from the `6` finding-emitting scanners `actionlint, poutine, scharf, scorecard, semgrep, zizmor`; `0` from `gitleaks` and `octoscan`) drawn from `Experiments #7, #15, #16` (`6,860` deduplicated findings across `408` workflows; `data/corpus/manifests/part_b_step5_sampling_register_seed42.json`).
- **Model, Prompt & Protocol:** `gemini` / `gemini-3.5-flash-lite`, `PROMPT_VERSION = part_b_ai_advisory_v1`, `PROTOCOL_VERSION = part_b_amendment_2026_12_15`, stored in dedicated `ai_advisory_assessment` table (strictly isolated from `finding_label`).
- **Outcomes & Failure Breakdown (`180` total):**
  - `completed`: **`99`** (`true_positive`: `72`, `false_alarm`: `26`, `unclear`: `1`)
  - `failed`: **`81`** (`75` `HTTP 429`, `5` `HTTP 503`, `1` request timeout; stored with `review_status = 'failed'` and placeholder `advisory_label = 'unclear'`, excluded from completed counts)
  - `finding_label` (human): **`0`**
- **Failure & Retry Policy:** Failed items were **not** silently discarded or overwritten. No automatic retries were executed without separate authorization, preserving original attempts and exposing non-response bias (`scorecard: 28/30` failed, `poutine: 23/30` failed).
- **Mandatory Non-Equivalence:** **`72/99` (`72.7%`) must NEVER be reported as scanner precision.** AI advisory labels are not human precision labels; human precision and Cohen's kappa remain **not estimable**.

---

## 4. Threats to Validity & Permitted vs. Prohibited Claims

- **Threats:** Non-independence of single-author inspection; non-response bias in the `81/180` failed Gemini calls (`scorecard` `93.3%` failed, `poutine` `76.7%` failed); LLM non-determinism even at `temperature = 0.0`.
- **Permitted Claims:** Descriptive reporting of the `60`-case single-author + two-model advisory check (`Part A`) and the `99/180` completed Gemini advisory assessments (`Part B`) with explicit failure counts.
- **Prohibited Claims:** Two-reviewer human consensus, human Cohen's kappa, or human-validated Part B scanner precision.
