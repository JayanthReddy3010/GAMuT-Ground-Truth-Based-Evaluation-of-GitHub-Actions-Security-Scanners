# GAMuT Environment Variables & Configuration

**Purpose:** Authoritative reference for environment variables loaded by `src/gamut/config.py`, `src/gamut/ai/`, `src/gamut/worker/manager.py`, `src/gamut/api/`, and `docker-compose.yml`.

> **Security Warning:** Never commit `.env` or real credentials to Git. Always start from [`.env.example`](../.env.example). Setup (`./gamut.sh setup` / `.\gamut.ps1 setup`) generates local `.env` credentials automatically when missing and preserves existing `.env` files.

---

## 1. PostgreSQL & Database Roles

| Variable | Required | Default / Example | Component | Notes |
|---|---|---|---|---|
| `POSTGRES_HOST` | No | `127.0.0.1` | Backend, CLI, Alembic | Host running `gamut-postgres` |
| `POSTGRES_PORT` | No | `5433` | Backend, CLI, Alembic | Host port mapped to container `:5432` |
| `POSTGRES_DB` | No | `gamut` | Backend, CLI, Alembic | Target database (`tests/conftest.py` forces `gamut_test`) |
| `POSTGRES_USER` | No | `gamut` | Alembic, Setup, Admin | Superuser/migration role |
| `POSTGRES_PASSWORD` | **Yes** | *(generated locally)* | PostgreSQL, Admin | Required by `docker-compose.yml` and `get_database_settings()`; restart required if changed |
| `GAMUT_APP_USER` | No | `gamut_app` | FastAPI, Worker | Restricted runtime role (non-superuser) |
| `GAMUT_APP_PASSWORD` | Recommended | *(generated locally)* | FastAPI, Worker | Falls back to `POSTGRES_PASSWORD` if unset; setup configures the role automatically |

---

## 2. Backend, Worker & Upload Sandbox

| Variable | Required | Default / Example | Component | Notes |
|---|---|---|---|---|
| `GAMUT_AUTO_WORKER` | No | `1` | `src/gamut/worker/manager.py` | Starts embedded worker thread in FastAPI lifespan; set `0`, `false`, `no`, or `off` to disable (e.g., when running external `gamut worker`). Restart required. |
| `GAMUT_CORS_ORIGINS` | No | `http://127.0.0.1:5173,http://localhost:5173` | `src/gamut/api/app.py` | Comma-separated allowed CORS origins. |
| `GAMUT_UPLOAD_DIR` | No | `.gamut_run/ai_uploads` (AI session uploads) | `src/gamut/ai/uploads/` | Directory for isolated AI upload session files; workflow uploads use `data/uploads/`. |

---

## 3. Optional Advisory AI Configuration (`Part C` & Dashboard Assistant)

Leaving `GAMUT_AI_PROVIDER` empty disables external AI calls cleanly while preserving all deterministic benchmark, scanner, and dashboard functionality.

| Variable | Required | Default / Example | Component | Notes |
|---|---|---|---|---|
| `GAMUT_AI_PROVIDER` | No | *(empty = disabled)* | `src/gamut/ai/service.py` | Supported values: `ollama`, `openai_compatible`, `gemini` |
| `GAMUT_AI_MODEL` | Conditional | `gemini-2.5-flash` / `qwen2.5:7b-instruct` | `src/gamut/ai/service.py` | Primary model name when provider is enabled |
| `GAMUT_AI_MODEL_VERSION` | No | `latest` | `src/gamut/ai/service.py` | Recorded in `ai_call` provenance metadata |
| `GAMUT_AI_BASE_URL` | No | `http://127.0.0.1:11434` | `src/gamut/ai/service.py` | Base URL for `ollama` / `openai_compatible` (`gemini` defaults to Google Generative Language API) |
| `GAMUT_AI_API_KEY` | Conditional | *(empty)* | `src/gamut/ai/service.py` | API key for hosted providers (`gemini` / `openai_compatible`); never logged or returned by `/api/v1/ai/status` |
| `GAMUT_AI_TEMPERATURE` | No | `0.0` | `src/gamut/ai/service.py` | Sampling temperature |
| `GAMUT_AI_TIMEOUT_SECONDS` | No | `30` | `src/gamut/ai/service.py` | HTTP request timeout in seconds |
| `GAMUT_AI_RATE_LIMIT_PER_MIN` | No | `20` | `src/gamut/ai/service.py` | Per-minute AI request throttle |
| `GAMUT_AI_FALLBACK_PROVIDER` | No | *(empty)* | `src/gamut/ai/service.py` | Optional secondary provider (e.g., `ollama` fallback) |
| `GAMUT_AI_FALLBACK_MODEL` | No | *(empty)* | `src/gamut/ai/service.py` | Fallback model identifier |
| `GAMUT_AI_FALLBACK_BASE_URL` | No | *(empty)* | `src/gamut/ai/service.py` | Fallback provider base URL |
| `GAMUT_AI_OLLAMA_URL` / `OLLAMA_HOST` | No | `http://127.0.0.1:11434` | `src/gamut/ai/` | Alternate local Ollama endpoint overrides |
| `GAMUT_AI_EMBED_PROVIDER` | No | *(empty)* | `src/gamut/ai/embeddings.py` | Optional embedding provider for pgvector semantic retrieval (`ollama` / `bge-m3` or disabled) |
| `GAMUT_AI_EMBED_MODEL` | No | `bge-m3` | `src/gamut/ai/embeddings.py` | Embedding model identifier |
| `GAMUT_AI_EMBED_TIMEOUT` | No | `15` | `src/gamut/ai/embeddings.py` | Embedding HTTP timeout in seconds |
