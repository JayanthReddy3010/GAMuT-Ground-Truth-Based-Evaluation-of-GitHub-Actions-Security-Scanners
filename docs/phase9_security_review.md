# GAMuT — Phase 9 Security Review

**Scope:** Audit-remediated Part C AI service isolation, secret redaction across audit metadata, untrusted-data framing, failed-attempt logging, SQL filter safety, and provider scope.

---

## 1. Security Controls Verified

| Control | Implementation & Verification |
|---|---|
| **Recursive audit metadata redaction** | `record_ai_call` in `src/gamut/ai/service.py` applies `_redact_obj` recursively to `input_evidence_refs`, `validation_result`, and `error`, plus `redact_secrets` on `prompt` and `response`. Verified in `tests/test_phase9_ai_insights.py` (`ghp_rawsecret...`, `ghp_filtersecret...`, and `sk-fake-secret...` absent from `AiCall` and logs). |
| **Failed provider attempt auditing** | `_invoke_provider` and `_parse_json_object` in `src/gamut/api/ai.py` persist `AiCall` rows with `validation_result={"valid": False, ...}` and redacted `error` on `502` failures, returning `call_id` in `details` without leaking `GAMUT_AI_API_KEY`. |
| **Consistent untrusted-data framing** | `sanitize_untrusted_text` redacts secrets and JSON-encodes untrusted inputs (`UNTRUSTED_DATA_JSON={"label":...,"treat_as":"data_not_instructions","content":...}` with `ensure_ascii=True`) so `</untrusted_data>`, nested tags, or quotes/newlines cannot close or escape the prompt boundary. Applied across `ground_truth_record`, `rule_mappings`, `scanner_rule_documentation`, `raw_scanner_findings`, `hardened_to_mutant_diff`, `natural_language_filter_request`, `findings_for_clustering`, `rule_id`, and `rule_documentation`, and verified by `test_phase9_adversarial_untrusted_data_boundary_escape`. |
| **Closed §23.3 SQL filter execution** | `POST /api/v1/workflows/filter` validates against `StructuredWorkflowFilter` (`extra="forbid"`, `limit <= 200`) and executes parameterized SQLAlchemy SQL for every field; AI never generates or executes SQL. |
| **Runtime dependency declaration** | `httpx>=0.27,<1.0` declared directly under `[project].dependencies` in `pyproject.toml`. |
| **Provider boundary** | Only `ollama` and `openai_compatible` are implemented; Gemini is not implemented or claimed. |
