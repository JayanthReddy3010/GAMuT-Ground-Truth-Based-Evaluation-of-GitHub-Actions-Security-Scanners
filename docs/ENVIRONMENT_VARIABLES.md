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

## Configuring Native Google Gemini API (`GAMUT_AI_PROVIDER=gemini`)

1. **Create an API key:** Visit Google AI Studio (`https://aistudio.google.com/apikey`), create an API key, and copy it locally. Never commit the key or share it in logs/reports.
2. **Configure local `.env` (kept Git-ignored with `chmod 600 .env`):**
   ```ini
   GAMUT_AI_PROVIDER=gemini
   GAMUT_AI_MODEL=gemini-2.5-flash
   GAMUT_AI_API_KEY=<YOUR_GEMINI_API_KEY>
   ```
   *(Leave `GAMUT_AI_BASE_URL` unset or at its default so `GeminiProvider` uses `https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent` with the `x-goog-api-key` header.)*
3. **Start the backend:**
   ```bash
   .venv/bin/uvicorn gamut.api.app:create_app --factory --host 127.0.0.1 --port 8000
   ```
4. **Harmless connection test (no benchmark findings sent):**
   ```bash
   .venv/bin/python -c "from gamut.ai.service import get_ai_provider; r = get_ai_provider().generate('Reply with OK only.', 'Ping'); print(r.provider, r.model, r.model_version, r.text)"
   ```
