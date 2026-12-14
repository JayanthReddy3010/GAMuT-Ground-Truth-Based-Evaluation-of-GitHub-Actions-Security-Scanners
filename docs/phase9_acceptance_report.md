# GAMuT — Phase 9 Acceptance Report (Part C: AI-Assisted Analysis)

**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (§10, §15, §16, §17, §18, §21, §23, §26).  
**Executive Verdict:** **`PHASE 9 ACCEPTED WITH DOCUMENTED LIMITATIONS`**

*(All 7 independent audit findings are remediated and verified via `146 passed` pytest tests on `gamut_test`, `npm run build`, and `PHASE9_PLAYWRIGHT_PASS`. Live external LLM / Ollama / Gemini API integration was not executed because no live model server or Gemini provider is configured.)*

---

## 1. Audit Remediation Verification Matrix

| Audit Finding | Status | Verification Evidence |
|---|---|---|
| 1. Complete `why-missed` evidence (ground truth, rule docs, raw output, diff) | **PASS** | `explain_why_missed` passes `ground_truth_record`, `rule_mappings`, `scanner_rule_documentation`, `raw_scanner_findings` (`Finding.raw`), and `hardened_to_mutant_diff`; verified in `pytest`. |
| 2. Every structured filter field validated and applied in SQL | **PASS** | `POST /api/v1/workflows/filter` applies all 13 §23.3 fields in SQLAlchemy SQL; wired in `AiInsightsTab.tsx`; verified in `pytest` (`422` on unknown key) and `PHASE9_PLAYWRIGHT_PASS`. |
| 3. Redact sensitive info in all `AiCall` audit metadata | **PASS** | `_redact_obj` redacts `input_evidence_refs`, `validation_result`, and `error`; verified in `pytest`. |
| 4. Declare `httpx` as direct runtime dependency | **PASS** | Added `"httpx>=0.27,<1.0"` to `[project].dependencies` in `pyproject.toml` and updated `uv.lock`. |
| 5. Record failed AI provider attempts without leaking credentials | **PASS** | `_invoke_provider` & `_parse_json_object` record `AiCall` on `502` errors with `call_id` and no credentials; verified in `pytest`. |
| 6. Consistent untrusted-data framing | **PASS** | `sanitize_untrusted_text` applied across all external inputs in `ai.py`; verified in `pytest`. |
| 7. Gemini compatibility verified separately (do not claim without real test) | **PASS (Explicitly Disclosed)** | Gemini is **not** implemented or verified; only `ollama` and `openai_compatible` are implemented and tested via deterministic fake providers. |
| Preservation (`gamut` DB & protected hashes) | **PASS** | `read_only_audit.py` confirmed all counts (`workflow=57`, `case=300`, `variant=1200`, `experiment=1`, `execution=7200`, `finding=7877`, `match=9284`, `audit=0`, `finding_label=0`, `job=7200`) and SHA-256 hashes unchanged. |
