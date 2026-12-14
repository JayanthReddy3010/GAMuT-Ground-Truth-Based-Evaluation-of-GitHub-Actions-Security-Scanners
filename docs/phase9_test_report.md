# GAMuT — Phase 9 Test Report

**Database Used:** `gamut_test` (`SELECT current_database() == 'gamut_test'`). Main `gamut` database was never modified.  
**Provider Evidence Distinction:** All automated backend and Playwright tests used deterministic fake providers (`_FakeProvider`, `DeterministicFakeAi`). No live external LLM, live Ollama daemon, or Gemini API integration test was executed.

---

## 1. Commands Executed & Actual Outputs

1. **Ruff Static Check & Whitespace Check:**
   - Command: `.venv/bin/ruff check src/gamut/ai/ src/gamut/api/ai.py src/gamut/api/lab.py src/gamut/api/schemas.py tests/test_phase9_ai_insights.py && git diff --check`
   - Exit code: `0` (`All checks passed!`)
2. **Full Repository Pytest Regression Suite (`gamut_test`):**
   - Command: `timeout 120s .venv/bin/pytest tests/ -q`
   - Exit code: `0` (**`147 passed, 0 failed, 0 skipped, 2 warnings in 37.68s`**).
   - Verified in `tests/test_phase9_ai_insights.py`:
     - `503` when unconfigured + non-AI dashboard working.
     - Narrative number check (`200` supported, `422` invented numbers).
     - `why-missed` includes full `ground_truth`, `rule_mappings`/`scanner_rule_documentation`, `raw` finding output, and `UNTRUSTED_DATA_JSON` framing; failed run sets `is_detection_miss=False`.
     - `POST /api/v1/workflows/filter` applies all 13 §23.3 fields in SQL and rejects unknown keys (`422`).
     - Recursive redaction in `input_evidence_refs`, `validation_result`, and `error`.
     - Failed provider (`502` `ai_provider_error`) and invalid JSON (`502` `ai_invalid_response`) recorded in `ai_call` without leaking credentials.
     - Rate limiting (`429`).
     - `test_phase9_adversarial_untrusted_data_boundary_escape`: closing `</untrusted_data>`, nested tags, and `"}` JSON-breakout payloads remain safely contained inside `UNTRUSTED_DATA_JSON` `"content"`.
3. **Frontend TypeScript & Vite Build:**
   - Command: `cmd /c "pushd \\wsl$\Ubuntu\home\gjaya\gamut\frontend && npm run build && popd"`
   - Exit code: `0` (`tsc --noEmit && vite build`, `40 modules transformed`, `dist/` built in `690ms`).
4. **Playwright Phase 9 Acceptance (`playwright_phase9_e2e.cjs` on `gamut_test` + `vite preview`):**
   - Output: `PHASE9_PLAYWRIGHT_PASS` (exit code `0`, `0` console/page errors; verified `POST /api/v1/workflows/filter` confirmation flow + all 5 AI Insights tools).
