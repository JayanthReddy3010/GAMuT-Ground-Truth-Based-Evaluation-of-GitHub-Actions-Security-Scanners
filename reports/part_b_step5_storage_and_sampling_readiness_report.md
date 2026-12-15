# GAMuT — Step 5 Storage Prerequisite, Multi-Experiment Sampling & Live Migration Review Package

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Status:** **STORAGE PREREQUISITE & SAMPLING IMPLEMENTED AND VERIFIED ON `gamut_test` — STOPPED BEFORE LIVE `gamut` MIGRATION & GEMINI REVIEW EXECUTION**

---

## 1. ORM Implementation (`AiAdvisoryAssessment`)

- **Files:** `src/gamut/db/models/audit.py`, `src/gamut/db/models/__init__.py`
- **Table:** `public.ai_advisory_assessment` (strictly separate from `finding` and `finding_label`).
- **Columns:** `id` (`BIGINT GENERATED ALWAYS AS IDENTITY`), `sample_id`, `sampling_seed`, `experiment_id` (`FK -> experiment.id`), `finding_id` (`FK -> finding.id`), `workflow_id` (`FK -> workflow.id`), `scanner_id` (`FK -> scanner.id`), `weakness_class`, `provider`, `model`, `model_version`, `prompt_version`, `protocol_version`, `advisory_label`, `explanation`, `evidence_refs` (`JSONB`), `review_status`, `error`, `assessment_timestamp`.
- **Constraints & Indexes:**
  - `uq_ai_advisory_finding_run` (`UNIQUE (finding_id, prompt_version, protocol_version, provider, model)`)
  - `ck_ai_advisory_label` (`advisory_label IN ('true_positive', 'false_alarm', 'unclear')`)
  - `ck_ai_advisory_review_status` (`review_status IN ('completed', 'failed')`)
  - `ix_ai_advisory_sample_id`, `ix_ai_advisory_workflow_id`, `ix_ai_advisory_scanner_label`

---

## 2. Alembic Migration & `gamut_test` Verification

- **Migration File:** `alembic/versions/e5f6a7b8c9d0_part_b_ai_advisory_assessment.py`
- **Revision Chain:** `d4a1b2c3e5f6` -> `e5f6a7b8c9d0` (`head`)
- **`gamut_test` Verification Executed:**
  - `POSTGRES_DB=gamut_test .venv/bin/alembic upgrade head` -> **PASS**
  - `POSTGRES_DB=gamut_test .venv/bin/alembic downgrade -1` -> **PASS**
  - `POSTGRES_DB=gamut_test .venv/bin/alembic upgrade head` -> **PASS** (`e5f6a7b8c9d0 (head)`)
  - `psql -U gamut -d gamut_test -c '\d ai_advisory_assessment'` -> confirmed all 19 columns, 4 foreign keys, 2 check constraints, unique constraint, and 3 indexes.
- **Live `gamut` Database:** **NOT MIGRATED** (remains at `b2e4c19a7f01`).

---

## 3. Multi-Experiment Sampling & Review Module (`src/gamut/part_b/ai_review.py`)

- **Population:** Combined Part B Experiments **`#7, #15, #16`** (`408` eligible workflows, `7,045` raw findings -> **`6,860`** deduplicated findings on `(scanner_id, rule_id, file, line_start)`).
- **Read-Only Sample Preview on `gamut` (`seed = 42`, `target_per_scanner = 30`):**
  - `total_selected`: **`180`** (`actionlint: 30`, `poutine: 30`, `scharf: 30`, `scorecard: 30`, `semgrep: 30`, `zizmor: 30`, `gitleaks: 0`, `octoscan: 0`).
  - `strata_counts`:
    - `actionlint`: `{'injection': 15, 'unmapped': 15}`
    - `poutine`: `{'injection': 15, 'unmapped': 15}`
    - `scharf`: `{'unpinned_dependencies': 30}`
    - `scorecard`: `{'excessive_permissions': 12, 'privileged_triggers': 7, 'unpinned_dependencies': 11}`
    - `semgrep`: `{'injection': 6, 'privileged_triggers': 6, 'secrets_exposure': 6, 'unmapped': 6, 'unpinned_dependencies': 6}`
    - `zizmor`: `{'injection': 6, 'privileged_triggers': 6, 'secrets_exposure': 6, 'unmapped': 6, 'unpinned_dependencies': 6}`
  - `shortages`: `gitleaks` (`0` available, shortfall `30`), `octoscan` (`0` available, shortfall `30`).
- **AI Review Protocol (`review_finding_item`):** Uses `sanitize_untrusted_text("finding_evidence", ...)` and `redact_secrets(...)`, `PROMPT_VERSION = "part_b_ai_advisory_v1"`, `PROTOCOL_VERSION = "part_b_amendment_2026_12_15"`, idempotent uniqueness check, and transparent `review_status = "failed"` + `advisory_label = "unclear"` recording on provider errors.

---

## 4. Test & Preservation Results

- **Targeted Tests (`gamut_test`):** `.venv/bin/pytest tests/test_step5_ai_advisory_storage_and_sampling.py -v` — **`1 passed, 1 warning in 0.52s`** (verified `SELECT current_database() == 'gamut_test'`, table schema, multi-exp sampling, mocked Gemini review, idempotent replay, failure recording, check constraint, and `finding_label == 0`).
- **Ruff Check:** **`All checks passed!`**
- **Preservation (`audit_preservation.py`):** `5/5` protected SHA-256 hashes `MATCH`; `gamut` DB counts untouched (`workflow=710`, `case=312`, `variant=1891`, `experiment=19`, `execution=16047`, `finding=25429`, `match=9284`); `/home/gjaya/gamut_github_publication` clean and untouched; `0` findings sent to live Gemini.

---

## 5. Live `gamut` Migration Review Package (For Owner Approval — NOT Applied)

Note that live `gamut` is currently at Alembic revision `b2e4c19a7f01` (Phase 8 migrations `c3f9a12d4e80` and `d4a1b2c3e5f6` were intentionally never applied to live `gamut`). Applying `e5f6a7b8c9d0` directly to live `gamut` can be done either:
1. **Recommended (minimal, isolated DDL):** Execute only the `ai_advisory_assessment` `CREATE TABLE` + `CREATE INDEX` + `GRANT SELECT, INSERT ON public.ai_advisory_assessment TO gamut_app` DDL from `alembic/versions/e5f6a7b8c9d0_part_b_ai_advisory_assessment.py` (or adjust `down_revision` / stamp if Phase 8 tables are not desired on `gamut`), OR
2. **Full Alembic chain:** Run `alembic upgrade head` against `gamut` (which would also apply Phase 8 `c3f9a12d4e80` and `d4a1b2c3e5f6`).

**Stopped here per Section G/I:** Awaiting explicit owner authorization for the live `gamut` DDL/migration approach before executing the `180`-finding Gemini advisory review.
