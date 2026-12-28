# GAMuT AI Advisory & Assistant Guide

**Purpose:** Documents GAMuT's optional advisory AI layer (`src/gamut/ai/`), its deterministic evidence boundaries, provider configuration, and privacy/provenance safeguards.

---

## 1. Strictly Advisory Role

AI features in GAMuT are **optional** and **strictly advisory**:
- AI does **not** replace deterministic scanner execution, ground-truth matching (`src/gamut/match/`), or statistical metrics (`src/gamut/metrics/`).
- AI never writes to `case`, `match`, `execution`, or `finding` benchmark tables.
- Core dashboard, benchmark, corpus, and Interactive Lab features operate normally when no AI provider is configured (`GET /api/v1/ai/status` reports `configured: false`).

---

## 2. Implemented Capabilities (`src/gamut/ai/`, `src/gamut/api/ai.py`, `ai_uploads.py`)

- **Part C Advisory Endpoints:**
  - `POST /api/v1/ai/narrative` — Narrative benchmark summary grounded in stored DB metrics.
  - `POST /api/v1/ai/why-missed` — Advisory hypotheses for why a scanner missed a seeded weakness.
  - `POST /api/v1/ai/filter` — Structured workflow filter validation.
  - `POST /api/v1/ai/cluster` — Finding clustering.
  - `POST /api/v1/ai/mapping-draft` — Advisory rule-mapping drafts (never auto-applied to `truth/`).
- **Dashboard-Aware Conversational Assistant & Workbench:**
  - `POST /api/v1/ai/chat`, `POST /api/v1/ai/explain`, `GET /api/v1/ai/suggestions`.
  - Bounded single-agent orchestrator (`src/gamut/ai/orchestrator.py`) restricted to a closed set of read-only Evidence API tools (`evidence_api.py`, `tool_registry.py`), hybrid FTS + `pgvector` retrieval (`retrieval.py`, `embeddings.py`), and structural/numerical/attribution validators (`number_check.py`, `claim_validator.py`, `attribution_check.py`).
  - Session-isolated upload analysis (`src/gamut/api/ai_uploads.py`) under `.gamut_run/ai_uploads` with explicit session creation/expiration/deletion.

---

## 3. Provider Configuration & Privacy Boundaries

Configure optional providers in `.env` (see [Environment Variables](ENVIRONMENT_VARIABLES.md)):
- **Local (`ollama`):** Runs locally via `GAMUT_AI_BASE_URL=http://127.0.0.1:11434` (plus optional `GAMUT_AI_EMBED_PROVIDER=ollama` / `bge-m3`).
- **Hosted (`gemini`, `openai_compatible`):** Requires `GAMUT_AI_API_KEY`; optional fallback via `GAMUT_AI_FALLBACK_PROVIDER`.
- **Disabled / Fallback:** Leaving `GAMUT_AI_PROVIDER` empty disables external network calls and activates deterministic fallback responses.
- **Data Isolation & Secret Safety:** API keys are never returned by `/api/v1/ai/status` or stored in `ai_call` audit logs. User upload sessions are isolated from benchmark retrieval and cannot alter canonical ground truth. External provider calls were not executed during unconfigured clean-clone verification.
