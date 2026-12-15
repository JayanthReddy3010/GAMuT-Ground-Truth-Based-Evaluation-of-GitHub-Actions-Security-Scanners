# GAMuT — Step 5: Part B AI Advisory Finding Review Execution & Acceptance Report

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Methodology & Decisions:** `docs/part_b_ai_assisted_finding_review_methodology_amendment.md`, `docs/part_b_ai_review_owner_decisions.md`
**Verdict:** **ACCEPTED WITH DOCUMENTED LIMITATIONS**

---

## 1. Executive Summary

Step 5 executed the owner-approved Option A Alembic migration (`b2e4c19a7f01 -> e5f6a7b8c9d0`) on live `gamut` without applying Phase 8 migrations, drew the reproducible `180`-finding stratified sample (`seed = 42` across `Experiments #7, #15, #16`), and executed the Gemini (`gemini-3.5-flash-lite`) advisory review across all `180` sampled findings:

- **Completed AI Advisory Judgments:** **`99`** (`72` `true_positive`, `26` `false_alarm`, `1` `unclear`)
- **Failed API Calls (Not Counted as Completed Judgments):** **`81`** (`review_status = 'failed'`, `advisory_label = 'unclear'`, due to Gemini `HTTP 429` rate-limit / `HTTP 503` transient errors)
- **Human `finding_label` Rows:** **`0`** (unchanged)
- **Protected Hashes & Historical Evidence:** `5/5` `MATCH`, historical findings & benchmark metrics completely untouched.

---

## 2. Option A Alembic Migration Graph & Live Migration Evidence

- **Migration Graph:**
  - `b2e4c19a7f01` (`part_b_corpus_and_finding_sample`)
    - Branch 1 (Phase 8): `c3f9a12d4e80` -> `d4a1b2c3e5f6`
    - Branch 2 (Step 5 AI Advisory): `e5f6a7b8c9d0` (`part_b_ai_advisory_assessment`)
    - Merge (for `gamut_test`/full upgrades): `f1a2b3c4d5e6` (`down_revision = ("d4a1b2c3e5f6", "e5f6a7b8c9d0")`)
- **`gamut_test` Verification:** `alembic upgrade e5f6a7b8c9d0` -> `alembic upgrade head` -> `f1a2b3c4d5e6 (head) (mergepoint)`; `\d ai_advisory_assessment` verified.
- **Live `gamut` Migration:** Executed `POSTGRES_DB=gamut .venv/bin/alembic upgrade e5f6a7b8c9d0` (never `head`, never `stamp`):
  - `alembic_version` on `gamut`: **`e5f6a7b8c9d0`**
  - `to_regclass('public.ai_advisory_assessment')`: **`ai_advisory_assessment`**
  - `to_regclass('public.promotion_audit_log')`: **`NULL`** (Phase 8 migrations remain unapplied).

---

## 3. Sampling Register (`part_b_step5_sampling_register_seed42.json`)

- **Population:** `Experiments #7, #15, #16` (`408` eligible Part B workflows, `7,045` raw findings -> **`6,860`** deduplicated findings on `(scanner_id, rule_id, file, line_start)`).
- **Fixed Seed:** `42` | **Target:** `30` per scanner (`180` max across `6` contributing scanners).
- **Selected Counts:** `actionlint: 30`, `poutine: 30`, `scharf: 30`, `scorecard: 30`, `semgrep: 30`, `zizmor: 30`, `gitleaks: 0` (`zero_findings_in_population`), `octoscan: 0` (`zero_findings_in_population`). Total = **`180`**.

---

## 4. Assessment Summary (`part_b_step5_ai_assessments.json` & `gamut.ai_advisory_assessment`)

- **Provider / Model / Protocol:** `gemini` / `gemini-3.5-flash-lite` (returned `modelVersion`: `gemini-3.5-flash-lite` for `99` completed rows, `unknown` for `81` failed rows) / `PROMPT_VERSION = part_b_ai_advisory_v1` / `PROTOCOL_VERSION = part_b_amendment_2026_12_15`.
- **Overall Status Breakdown (`180` rows):**
  - `completed`: **`99`** (`true_positive`: `72`, `false_alarm`: `26`, `unclear`: `1`)
  - `failed`: **`81`** (`advisory_label = 'unclear'`, `review_status = 'failed'`; **not** counted as completed advisory judgments)

### Per-Scanner Breakdown (Distinguishing Completed Judgments vs. Failed API Attempts)

| Scanner | Selected | Completed `true_positive` | Completed `false_alarm` | Completed `unclear` | Failed API Calls (`failed:unclear`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `actionlint` | 30 | 22 | 7 | 0 | 1 |
| `poutine` | 30 | 6 | 1 | 0 | 23 |
| `scharf` | 30 | 14 | 1 | 0 | 15 |
| `scorecard` | 30 | 2 | 0 | 0 | 28 |
| `semgrep` | 30 | 13 | 9 | 0 | 8 |
| `zizmor` | 30 | 15 | 8 | 1 | 6 |
| `gitleaks` | 0 | 0 | 0 | 0 | 0 |
| `octoscan` | 0 | 0 | 0 | 0 | 0 |
| **Total** | **180** | **72** | **26** | **1** | **81** |

> **Mandatory Disclosure:** All AI labels are **advisory only** and must **never** be represented as human ground truth, human precision, Cohen's kappa, or scanner accuracy.

---

## 5. Failure & Limitation Register

1. **Gemini API Rate-Limit / Transient Errors (`81/180`):** `81` findings failed with `AiProviderError` (`HTTP 429` rate limit / `HTTP 503` service unavailable) under the `0.15s` inter-request pacing. Each failed attempt is preserved transparently with `review_status = 'failed'`, `advisory_label = 'unclear'`, and exact `error`.
2. **Zero-Finding Scanners (`gitleaks`, `octoscan`):** `0` findings in `Experiments #7, #15, #16`; neither scanner contributed to the `180`-finding sample.
3. **Human Labels Remain `0`:** `finding_label` count is `0`; human precision and Cohen's kappa are not established.

---

## 6. Test & Preservation Verification

- **Tests (`gamut_test`):** `.venv/bin/pytest tests/test_step5_ai_advisory_storage_and_sampling.py tests/test_gemini_provider.py -v` — **`11 passed, 1 warning in 2.66s`**.
- **Ruff Check:** **`All checks passed!`**.
- **Preservation (`audit_preservation.py`):**
  - `5/5` protected SHA-256 hashes `MATCH`.
  - `gamut` DB counts unchanged for all historical tables: `workflow=710`, `case=312`, `variant=1891`, `experiment=19`, `execution=16047`, `finding=25429`, `match=9284`, `finding_label=0`, `ai_advisory_assessment=180`.
- **Sanitized Publication Repo (`/home/gjaya/gamut_github_publication`):** Clean and untouched.

---

## 7. Final Verdict

**ACCEPTED WITH DOCUMENTED LIMITATIONS** (`99/180` completed Gemini advisory judgments persisted cleanly with full provenance and zero historical mutations; `81/180` failed cleanly due to Gemini `HTTP 429`/`503` rate limits and are recorded transparently as `failed`).

---

## 8. Correction Addendum (`PBC-04` Resolution — 2026-12-15)

- **Clarification of the `81` Failed API Requests:** Direct SQL inspection of `gamut.ai_advisory_assessment` (`WHERE review_status = 'failed'`) establishes the exact failure breakdown across the `81` failed requests:
  - `AiProviderError: AI provider HTTP 429 error`: **`75`**
  - `AiProviderError: AI provider HTTP 503 error`: **`5`**
  - `AiProviderError: AI provider request timed out`: **`1`**
  - **Total failed API attempts:** **`81`** (superseding the shorthand summary *"HTTP 429/503"* above).
- **Explicit Distinction Preserved:**
  - **Completed AI advisory assessments:** `99` (`72` `true_positive`, `26` `false_alarm`, `1` `unclear`).
  - **Failed API requests:** `81` (`review_status = 'failed'`, stored with placeholder `advisory_label = 'unclear'` to satisfy the `NOT NULL` + `CHECK` constraint and excluded from completed judgments).
  - **Human-verified ground truth (`finding_label`):** `0` rows (AI advisory classifications are never converted into human labels).
- **Preservation:** Sampling seed (`42`), model (`gemini-3.5-flash-lite`), `PROMPT_VERSION = part_b_ai_advisory_v1`, `PROTOCOL_VERSION = part_b_amendment_2026_12_15`, and all `180` DB rows remain unmodified.
