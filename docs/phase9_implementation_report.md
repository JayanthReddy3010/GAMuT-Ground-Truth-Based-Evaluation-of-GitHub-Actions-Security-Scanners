# GAMuT — Phase 9 Implementation Report (Part C: AI-Assisted Analysis)

**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (§10, §15, §16, §17, §21, §23.2–23.4, §26).  
**Status:** Implemented, Audit-Remediated, and Verified (Phase 10 not started; `gamut` schema untouched).

---

## 1. Files Created and Changed

| File | Action | Purpose |
|---|---|---|
| `pyproject.toml` / `uv.lock` | Modified | Declared `httpx>=0.27,<1.0` directly in `[project].dependencies` (runtime dependency, not dev-only). |
| `src/gamut/ai/__init__.py` | Created | Part C AI package marker. |
| `src/gamut/ai/number_check.py` | Created | `collect_allowed_numbers`, `extract_numbers_from_text`, `verify_narrative_numbers`. |
| `src/gamut/ai/service.py` | Created & Hardened | `OllamaProvider` (local) and `OpenAICompatibleProvider` (env `GAMUT_AI_API_KEY`); HTTP `503` when unconfigured; `SlidingWindowRateLimiter` (`429`); `redact_secrets`, `_redact_obj` (recursive redaction across `input_evidence_refs`, `validation_result`, and `error`), `sanitize_untrusted_text`, and `record_ai_call` (`AiCall` persistence). |
| `src/gamut/api/schemas.py` | Modified | Added shared closed §23.3 `StructuredWorkflowFilter` (`ConfigDict(extra="forbid")`). |
| `src/gamut/api/lab.py` | Modified | Added `POST /api/v1/workflows/filter` executing every `StructuredWorkflowFilter` field (`part`, `triggers_any`, `classes_eligible_any`, `archetypes_any`, `min_jobs`, `max_jobs`, `source_orgs_any`, `licence_in`, `has_reusable_workflow`, `has_matrix`, `text`, `limit`, `offset`) in parameterized SQLAlchemy SQL. |
| `src/gamut/api/ai.py` | Created & Hardened | `GET /api/v1/ai/status`, `POST /api/v1/ai/narrative`, `POST /api/v1/ai/why-missed` (includes full ground-truth record, `RuleMapping`/`Capability`/YAML rule docs, raw `Finding.raw` output, and case diff with `<untrusted_data>` framing), `POST /api/v1/ai/filter`, `POST /api/v1/ai/cluster`, `POST /api/v1/ai/mapping-draft`, `GET /api/v1/ai/calls/{call_id}`; records failed provider attempts (`502`) and invalid JSON in `ai_call`. |
| `src/gamut/api/app.py` | Modified | Registered `ai_router`. |
| `frontend/src/components/AiInsightsTab.tsx` | Created & Updated | `AI Insights` tab; executes user-confirmed filters via `POST /api/v1/workflows/filter`. |
| `frontend/src/App.tsx` | Modified | Added `AI Insights` top-level navigation tab preserving all 7 existing tabs. |
| `tests/test_phase9_ai_insights.py` | Created & Expanded | Isolated `gamut_test` suite testing all 7 audit remediation items. |

---

## 2. Provider Support Boundary

Only `ollama` (local HTTP) and `openai_compatible` (env-configured `GAMUT_AI_API_KEY`) are implemented. **Gemini is not implemented or verified** in this codebase (no live Gemini API integration test was executed).
