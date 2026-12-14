# GAMuT — Phase 9 Readiness Report (Part C: AI-Assisted Analysis)

**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (§10, §15, §16, §17, §21, §23.2–23.4, §26).  
**Pre-Implementation Preservation Baseline:** Verified read-only on `gamut` (`workflow=57`, `case=300`, `variant=1200`, `experiment=1`, `execution=7200`, `finding=7877`, `match=9284`, `audit=0`, `finding_label=0`, `job=7200`; all protected v1/v2/F/G SHA-256 hashes intact).

---

## Stage A — Requirement-to-Existing-Code Matrix

| Requirement | Existing Implementation | Missing Work | Evidence |
|---|---|---|---|
| **AI audit table (`ai_call`) & permissions** (§10, §23.2) | `AiCall` ORM model (`id`, `purpose`, `model`, `model_version`, `prompt`, `prompt_hash`, `response`, `number_check_result`, `created_at`) and `gamut_app` grants | None (reuse `AiCall` with structured JSONB metadata in `number_check_result`; no `gamut` schema migration needed) | `src/gamut/db/models/ops.py`, `src/gamut/db/sql/roles.sql` |
| **Isolated AI service & provider config** (§10, §23.4) | `src/gamut/config.py` env-driven config; `httpx` in `.venv` | `src/gamut/ai/` package: provider abstraction (Ollama local + OpenAI-compatible env-configured), HTTP `503` when unconfigured, in-memory rate limiter, timeout/error handling, prompt-injection framing, secret redaction | `src/gamut/config.py` |
| **Result narrative + number checker** (§10, §23.2) | Precomputed metrics (`compute_benchmark_metrics`, `get_corpus_overview`) | `POST /api/v1/ai/narrative` + numeric-claim extractor/verifier rejecting/flagging invented numbers | `src/gamut/metrics/service.py` |
| **Why did scanner X miss this?** (§10, §23.2) | `Case`, `Execution`, `Finding`, `Match`, `RuleMapping`, `get_part_a_case_detail` | `POST /api/v1/ai/why-missed` retrieving diff, ground truth, rule mapping, execution status, raw output; handling `failed`/`timed_out` separately from detection misses; labelled `Hypothesis, not evidence.` | `src/gamut/api/part_a.py` |
| **AI-assisted workflow selection** (§10, §23.2, §23.3) | `GET /api/v1/workflows` (SQL-filtered & paginated) | `POST /api/v1/ai/filter` converting NL to closed §23.3 `StructuredWorkflowFilter` (unknown keys rejected, never generates SQL, user confirms before executing via `/api/v1/workflows`) | `src/gamut/api/lab.py` |
| **Finding clustering** (§10) | `Finding` rows (`rule_id`, `mapped_class`, `message`) | `POST /api/v1/ai/cluster` grouping findings into `Exploratory AI-assisted cluster`s without altering `Finding` or capability tables | `src/gamut/db/models/execution.py` |
| **Rule-to-class mapping drafts** (§10) | `RuleMapping`, `truth/rule_mappings/*.yaml` | `POST /api/v1/ai/mapping-draft` producing `Unverified mapping draft` with human-verification gate; never mutates `truth/` or `capability` | `src/gamut/db/models/scanner.py` |
| **AI call inspection** (§23.2) | `AiCall` table | `GET /api/v1/ai/calls/{id}` and `GET /api/v1/ai/status` | `src/gamut/db/models/ops.py` |
| **Frontend AI Insights UI** (§10, §15) | 7 existing tabs in `App.tsx` | `AiInsightsTab.tsx` + `AI Insights` tab with graceful `503` unavailable banner and all 5 features + mandatory labels | `frontend/src/App.tsx` |

---

## Implementation Plan

1. **Stage B & H (`src/gamut/ai/`):** Config/provider layer (Ollama + OpenAI-compatible via env vars only, `GAMUT_AI_PROVIDER`, `GAMUT_AI_MODEL`, `GAMUT_AI_BASE_URL`, `GAMUT_AI_API_KEY`), rate limiter, secret redaction (`gamut.part_b.corpus` or dedicated token redactor), prompt-injection-safe wrappers, and `AiCall` persistence helper.
2. **Stage C (`number_check.py` + `POST /api/v1/ai/narrative`):** Extract integers/floats/percentages from generated narrative and verify every number exists in the supplied metric JSON (within rounding tolerance), flagging/rejecting unsupported claims.
3. **Stage D (`POST /api/v1/ai/why-missed`):** Retrieve case diff, ground truth, rule mapping, execution status, and redacted raw output; refuse to label `failed`/`timed_out` as a detection miss; label `Hypothesis, not evidence.`.
4. **Stage E (`POST /api/v1/ai/filter`):** Closed §23.3 `StructuredWorkflowFilter` (`extra="forbid"`), validated against schema, returned for user inspection/editing before execution against `GET /api/v1/workflows`.
5. **Stage F & G (`POST /api/v1/ai/cluster`, `POST /api/v1/ai/mapping-draft`, `GET /api/v1/ai/calls/{id}`, `GET /api/v1/ai/status`):** Read-only exploratory clustering (`Exploratory AI-assisted cluster`) and unverified mapping drafts (`Unverified mapping draft`, `human_verification_required: true`).
6. **Stage I (`frontend/src/components/AiInsightsTab.tsx`, `App.tsx`):** Integrate `AI Insights` tab cleanly while keeping all existing tabs 100% functional when AI is unconfigured (`503`).
7. **Stage K & L:** Full `pytest` suite on `gamut_test` (using deterministic fake provider responses + security/prompt-injection/rate-limit tests), `ruff`, `npm run build`, Playwright E2E, preservation audit, and Phase 9 reports.
