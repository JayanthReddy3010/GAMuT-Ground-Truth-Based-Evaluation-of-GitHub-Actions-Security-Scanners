# Environment Variables Reference

GAMuT reads configuration from `.env` (loaded via `python-dotenv` in `src/gamut/config.py`) or process environment variables. Never commit `.env` or real credentials to Git.

## Creating Your Local `.env`

```bash
cp .env.example .env
chmod 600 .env
```

Generate independent local passwords (for example with `openssl rand -base64 24`) and replace every `CHANGE_ME_*` placeholder.

## Variable Reference

| Variable | Required | Default / Placeholder | Component(s) | Purpose |
|---|---|---|---|---|
| `POSTGRES_HOST` | No | `127.0.0.1` | `config.py`, Alembic, CLI, API, Worker | PostgreSQL host address |
| `POSTGRES_PORT` | No | `5433` | `config.py`, `docker-compose.yml` | PostgreSQL port (`gamut-postgres` maps `127.0.0.1:5433:5432`) |
| `POSTGRES_DB` | No | `gamut` | `config.py`, `docker-compose.yml` | Primary database name |
| `POSTGRES_USER` | No | `gamut` | `config.py`, `docker-compose.yml` | Administrative/migration PostgreSQL user |
| `POSTGRES_PASSWORD` | **Yes** | `CHANGE_ME_STRONG_POSTGRES_PASSWORD` | `config.py`, `docker-compose.yml` | Password for `POSTGRES_USER` (required by `docker-compose.yml` and `get_database_settings()`) |
| `GAMUT_APP_USER` | No | `gamut_app` | `config.py` | Restricted runtime PostgreSQL role used by the API and read paths |
| `GAMUT_APP_PASSWORD` | Recommended | `CHANGE_ME_STRONG_APP_PASSWORD` | `config.py` | Dedicated password for `GAMUT_APP_USER` (falls back to `POSTGRES_PASSWORD` if unset) |
| `GAMUT_AUTO_WORKER` | No | `1` | `worker/manager.py` | Supervised background worker in FastAPI lifespan (`1` = enabled, `0`/`false`/`no`/`off` = disabled) |
| `GAMUT_AI_PROVIDER` | No | `""` (disabled) | `src/gamut/ai/service.py` | Optional AI provider (`ollama`, `openai_compatible`, `gemini`, or empty to disable Part C AI) |
| `GAMUT_AI_MODEL` | No | `""` | `src/gamut/ai/service.py` | Model identifier for the configured AI provider |
| `GAMUT_AI_MODEL_VERSION` | No | `latest` | `src/gamut/ai/service.py` | Fallback model version label logged in `ai_call` audit records |
| `GAMUT_AI_BASE_URL` | No | `http://127.0.0.1:11434` | `src/gamut/ai/service.py` | Base URL for Ollama/OpenAI-compatible (Gemini defaults to `https://generativelanguage.googleapis.com`) |
| `GAMUT_AI_API_KEY` | No | `""` | `src/gamut/ai/service.py` | API key for hosted AI providers (`openai_compatible` or `gemini`; never commit real keys) |
| `GAMUT_AI_TEMPERATURE` | No | `0.0` | `src/gamut/ai/service.py` | Sampling temperature for AI calls |
| `GAMUT_AI_TIMEOUT_SECONDS` | No | `30` | `src/gamut/ai/service.py` | HTTP timeout for AI provider requests |
| `GAMUT_AI_RATE_LIMIT_PER_MIN` | No | `20` | `src/gamut/ai/service.py` | Per-minute rate limit for AI endpoints |
| `GAMUT_AI_FALLBACK_PROVIDER` | No | `""` | `src/gamut/ai/service.py` | Optional fallback provider (e.g., `ollama`) used when primary provider fails |
| `GAMUT_AI_FALLBACK_MODEL` | No | `""` | `src/gamut/ai/service.py` | Optional fallback model identifier (e.g., `qwen2.5:3b` for local text fallback) |
| `GAMUT_AI_FALLBACK_BASE_URL` | No | `http://127.0.0.1:11434` | `src/gamut/ai/service.py` | Base URL for the optional fallback provider |
| `GAMUT_AI_EMBED_PROVIDER` | No | `ollama` | `src/gamut/ai/embeddings.py` | Local embedding provider (`ollama`, or `none`/`disabled` to disable embeddings) |
| `GAMUT_AI_EMBED_MODEL` | No | `nomic-embed-text` | `src/gamut/ai/embeddings.py` | Local Ollama embedding model name (e.g., `bge-m3` for 1024-dim embeddings) |
| `GAMUT_AI_OLLAMA_URL` | No | `http://127.0.0.1:11434` | `src/gamut/ai/embeddings.py` | Local Ollama base URL for `/api/embed` and `/api/tags` (falls back to `OLLAMA_HOST`) |
| `GAMUT_AI_EMBED_TIMEOUT` | No | `15.0` | `src/gamut/ai/embeddings.py` | Bounded HTTP timeout in seconds (`1.0`–`60.0`) for local embedding requests |
| `GAMUT_UPLOAD_DIR` | No | `.gamut_run/ai_uploads` | `src/gamut/ai/uploads/config.py` | Session-scoped temporary directory for Stage E uploads |
| `GAMUT_UPLOAD_MAX_FILE_BYTES` | No | `5242880` | `src/gamut/ai/uploads/config.py` | Maximum size per uploaded file/image in bytes (5 MB default) |
| `GAMUT_UPLOAD_MAX_SESSION_BYTES` | No | `20971520` | `src/gamut/ai/uploads/config.py` | Maximum total bytes per upload session (20 MB default) |
| `GAMUT_UPLOAD_MAX_FILES_PER_SESSION` | No | `10` | `src/gamut/ai/uploads/config.py` | Maximum files/images allowed in one active upload session |
| `GAMUT_UPLOAD_MAX_PDF_PAGES` | No | `30` | `src/gamut/ai/uploads/config.py` | Maximum PDF page count accepted by `pypdf` extraction |
| `GAMUT_UPLOAD_MAX_IMAGE_PIXELS` | No | `16000000` | `src/gamut/ai/uploads/config.py` | Maximum image pixel count (`width * height`) for PNG/JPEG/WebP |
| `GAMUT_UPLOAD_SESSION_TTL_MINUTES` | No | `120` | `src/gamut/ai/uploads/config.py` | Session expiration TTL before lazy purge removes disk bytes and DB chunks |

## Configuring Native Google Gemini API (`GAMUT_AI_PROVIDER=gemini`)

1. **Create an API key:** Visit Google AI Studio (`https://aistudio.google.com/apikey`), create an API key, and copy it locally. Never commit the key or share it in logs/reports.
2. **Configure local `.env` (kept Git-ignored with `chmod 600 .env`):**
   ```ini
   GAMUT_AI_PROVIDER=gemini
   GAMUT_AI_MODEL=gemini-3.5-flash-lite
   GAMUT_AI_API_KEY=<YOUR_GEMINI_API_KEY>
   GAMUT_AI_FALLBACK_PROVIDER=ollama
   GAMUT_AI_FALLBACK_MODEL=qwen2.5:3b
   GAMUT_AI_FALLBACK_BASE_URL=http://127.0.0.1:11434
   GAMUT_AI_EMBED_PROVIDER=ollama
   GAMUT_AI_EMBED_MODEL=bge-m3
   GAMUT_AI_EMBED_TIMEOUT=60
   ```
   *(Leave `GAMUT_AI_BASE_URL` unset or at its default so `GeminiProvider` uses `https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent` with the `x-goog-api-key` header. Note: `qwen2.5:3b` is a text-only local fallback; if Gemini fails on an image request, image analysis fails closed as multimodal-unavailable rather than fabricating visual analysis.)*
3. **Start the backend:**
   ```bash
   .venv/bin/uvicorn gamut.api.app:create_app --factory --host 127.0.0.1 --port 8000
   ```
4. **Harmless connection test (no benchmark findings sent):**
   ```bash
   .venv/bin/python -c "from gamut.ai.service import get_ai_provider; r = get_ai_provider().generate('Reply with OK only.', 'Ping'); print(r.provider, r.model, r.model_version, r.text)"
   ```
