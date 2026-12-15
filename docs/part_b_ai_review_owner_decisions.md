# GAMuT — Part B AI-Assisted Advisory Review: Owner-Approved Decisions

**Status:** Owner-Approved Decision Addendum (Subordinate to `GAMuT_Final_Implementation_Plan_improved.md` and `docs/part_b_ai_assisted_finding_review_methodology_amendment.md`)
**Approval Date:** 2026-12-15
**Approved By:** Project Owner
**Scope:** Resolves the four deferred methodology decisions from Step 1 without modifying `GAMuT_Final_Implementation_Plan_improved.md` (whose §27.2 human-review specification remains preserved as historical baseline).

---

## Decision 1 — AI Review Coverage

- **Approved Choice:** Draw a **new stratified sample** across the combined Part B corpus (`Experiments #7, #15, #16`), targeting approximately `30` deduplicated findings per scanner where findings exist.
- **Scope & Scanner Availability:**
  - `8` configured scanners total; `6` scanners currently have findings across the `408` eligible workflows (`actionlint: 388`, `poutine: 393`, `scharf: 967`, `scorecard: 1,548`, `semgrep: 1,108`, `zizmor: 2,641`; total `7,045` findings).
  - `gitleaks` (`0` findings) and `octoscan` (`0` findings) currently have zero findings and therefore cannot contribute finding-level samples.
  - Expected initial target: **up to `180` deduplicated findings** across the `6` scanners with available findings.
- **Mandatory Sampling Rules:**
  - Do **not** reuse the existing `180`-item Experiment `#7`-only sample (`finding_sample_item`) as representative of the combined corpus.
  - Use a **recorded fixed random seed**.
  - Stratify by weakness class (`mapped_class`) where class mappings exist.
  - Collapse duplicates according to the authoritative plan's duplicate definition (`scanner_id`, `rule_id`, `file`, `line_start`).
  - Record full provenance (`scanner`, `finding_id`, `workflow_id`, `experiment_id`, `mapped_class`), actual sample counts per scanner/class, and explain any strata with insufficient findings without substituting arbitrary findings.
  - Do **not** claim statistical representativeness beyond what the documented sampling design supports.

---

## Decision 2 — AI Model Policy

- **Approved Choice:** Use **one fixed AI model and version** for the initial advisory review run (no mandatory second model or repeated assessment runs).
- **Mandatory Execution Rules:**
  - Record exact model identity, model version (where available), provider, and review execution metadata.
  - Use a fixed, version-controlled review prompt and apply the same protocol to every finding in the run.
  - Preserve all original finding evidence untouched.
  - Never invent a model version or claim a model is pinned when it is not.
- **Current Environment & Capability Inspection (`src/gamut/ai/service.py`):**
  - The existing AI client supports `ollama` (local) and `openai_compatible` (API-key authenticated) via `GAMUT_AI_PROVIDER`, `GAMUT_AI_MODEL`, `GAMUT_AI_MODEL_VERSION`, `GAMUT_AI_BASE_URL`, and `GAMUT_AI_API_KEY`.
  - **Verified Current Limitation:** `get_ai_config()` reports `configured=False` (`GAMUT_AI_PROVIDER=""`, `GAMUT_AI_MODEL=""`, `has_api_key=False`), and no local Ollama service is reachable at `http://127.0.0.1:11434`.
  - **Consequence:** An exact executable model/provider cannot yet be pinned or executed until the project owner provisions credentials (`openai_compatible`) or a local Ollama model. No unexecutable AI integration is implemented in Step 2.

---

## Decision 3 — AI Assessment Storage Architecture

- **Approved Choice:** Store AI advisory assessments in a **dedicated PostgreSQL table**, implemented in a future authorized Alembic migration.
- **Mandatory Schema & Traceability Requirements (for Future Implementation):**
  - Strictly separate from `finding_label` (human annotations) and from `finding` / `execution` (immutable scanner evidence).
  - Foreign-key/traceability links to `finding_id` and `workflow_id`.
  - Record `prompt_version`, `protocol_version`, `model`, `model_version`, `provider`, `assessment_timestamp`, `advisory_label` (`true_positive | false_alarm | unclear`), `explanation`, and `evidence_refs`.
  - Preserve historical records cleanly (no silent overwriting if future re-runs are ever authorized).
- **Step 2 Boundary:** No Alembic migration or database schema change is created in Step 2.

---

## Decision 4 — Reporting Scope

- **Approved Choice:** Initial reporting includes:
  - AI advisory label counts (`true_positive`, `false_alarm`, `unclear`).
  - Reviewed and unreviewed finding counts.
  - `unclear` counts and proportions.
  - Per-scanner and per-weakness-class breakdowns where supported.
  - Evidence coverage and limitations (including `has_unresolved_local_refs` context).
- **Explicitly Deferred:** AI-assessed precision-like estimates (`AI_TP / (AI_TP + AI_FA)`) and their dashboard UI display are **deferred**.
- **Prohibited Representations:** AI assessments must **never** be presented as human ground truth, human-validated precision, scanner accuracy or recall, human inter-reviewer agreement / Cohen's kappa, or definitive scanner rankings.
