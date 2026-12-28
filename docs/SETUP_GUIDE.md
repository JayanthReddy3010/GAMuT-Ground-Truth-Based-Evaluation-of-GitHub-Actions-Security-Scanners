# GAMuT Setup Guide

## Quick Start (Single-Command Launcher)

- **WSL2 Ubuntu / Linux:** `./gamut.sh start` (runs prerequisite checks, `.env` creation, `uv sync`, `npm ci`, PostgreSQL startup + migrations, all 8 scanner image builds/checks, Semgrep rule fetch/verification, and starts backend `:8000` + frontend `:5173`).
- **Windows PowerShell (delegating into WSL2 Ubuntu):** `.\gamut.ps1 start` (native Windows without WSL2 is unsupported).
- **Subcommands:** `./gamut.sh doctor`, `./gamut.sh setup`, `./gamut.sh start`, `./gamut.sh stop [--with-db]`, `./gamut.sh status`, `./gamut.sh verify-scanners`, `./gamut.sh reset --yes-destroy-data`.

## 1. Prerequisites

- **OS:** Windows 11 with **WSL2 Ubuntu** (store the repository on the WSL filesystem, e.g. `~/gamut`, to avoid Windows path/bind-mount issues) or native Linux (`linux/amd64` for scanner images).
- **Python:** `>=3.13,<3.14` (verified on `3.13.18`) + [`uv`](https://docs.astral.sh/uv/).
- **Node.js & npm:** Node `v22.x` (verified on `v22.22.1`) and npm `9.x+`.
- **Docker:** Docker Desktop with WSL2 integration (verified on Docker `29.8.2` + Docker Compose).
- **Git:** `2.x+`.

Verify installed versions:

```bash
python3 --version
uv --version
node --version
npm --version
docker --version
git --version
```

## 2. Clone & Environment Setup

```bash
git clone <REPOSITORY_URL> gamut
cd gamut
cp .env.example .env
chmod 600 .env
# Edit .env and set POSTGRES_PASSWORD and GAMUT_APP_PASSWORD
```

## 3. PostgreSQL & Migrations

See [DATABASE_SETUP.md](DATABASE_SETUP.md) for full details:

```bash
docker compose up -d
docker exec gamut-postgres pg_isready -U gamut -d gamut
docker exec -i gamut-postgres psql -U gamut -d gamut -c "CREATE DATABASE gamut_test;"
```

## 4. Backend Setup

```bash
uv sync --python 3.13.18
.venv/bin/gamut db-ping
.venv/bin/alembic upgrade head
.venv/bin/gamut sync-scanners
# Optional: populate Stage D retrieval index (add --no-embeddings if Ollama is unavailable)
.venv/bin/gamut ai-index --no-embeddings
```

### Stage D Retrieval Indexing & Optional Local Embeddings

- **Allowlisted sources:** `README.md`, `docs/*.md` (excluding internal `STAGE_*.md` reports), UI `FEATURE_REGISTRY`, scanner capabilities, and approved non-upload Part A/Part B/Lab workflow, case, and finding summaries. Upload workflows and unknown provenance are excluded.
- **Idempotency & stale cleanup:** Re-running `.venv/bin/gamut ai-index` skips unchanged chunks (via SHA-256 `content_hash`), updates modified chunks, and marks removed chunks inactive (`active = false`).
- **Lexical-only indexing (no Ollama required):** `.venv/bin/gamut ai-index --no-embeddings` skips embedding calls and populates PostgreSQL native full-text search (`search_tsv` + GIN index).
- **Skipping DB-derived summaries:** `.venv/bin/gamut ai-index --no-db --no-embeddings` skips workflow/case/finding summaries while still writing documentation and feature chunks to PostgreSQL (PostgreSQL connectivity is still required).
- **Optional local Ollama semantic embeddings:** By default, `GAMuT` checks `http://127.0.0.1:11434` for `GAMUT_AI_EMBED_MODEL` (default `nomic-embed-text`; hybrid setup uses `bge-m3` with 1024 dimensions). GAMuT never downloads models automatically and never falls back to external/paid embedding APIs. If you want local vector embeddings, install Ollama manually, pull your embedding/fallback models (e.g., `ollama pull bge-m3` and `ollama pull qwen2.5:3b`), verify `curl -s http://127.0.0.1:11434/api/tags`, and run `.venv/bin/gamut ai-index`. When Ollama is unavailable, retrieval degrades honestly to lexical FTS + exact lookup.

### Stage E Session-Scoped Uploads & Multimodal Analysis

- **Supported formats:** `.yaml`, `.yml`, `.json`, `.sarif`, `.md`, `.markdown`, `.txt`, `.log`, `.pdf` (text extraction via `pypdf`; OCR is not enabled), and `.png`, `.jpg`, `.jpeg`, `.webp` images.
- **Session isolation & lifecycle:** Assistant uploads are stored temporarily under `.gamut_run/ai_uploads/<session_token>` and indexed in `public.ai_upload_chunk` (isolated from `public.ai_retrieval_chunk` and all benchmark tables). Deleting an item or clearing the conversation removes disk bytes, DB chunks, and metadata; closing the tab sends a best-effort `sendBeacon` cleanup to `/api/v1/ai/uploads/sessions/expire`, and any remaining sessions are purged lazily after `GAMUT_UPLOAD_SESSION_TTL_MINUTES` (default 120 minutes).
- **Local-first & external consent:** Local Ollama vision/text models process uploads without external transmission. If an external provider (`gemini` or non-local `openai_compatible`) is configured, the assistant blocks transmission unless `external_consent=true` is explicitly selected in the composer.

Start the FastAPI backend:

```bash
.venv/bin/python -m uvicorn gamut.api.app:app --host 127.0.0.1 --port 8000
```

- Health check: `http://127.0.0.1:8000/api/v1/health`
- Swagger / OpenAPI docs: `http://127.0.0.1:8000/docs`

## 5. Frontend Setup

```bash
cd frontend
npm ci
npm run typecheck
npm run dev
```

- Frontend URL: `http://127.0.0.1:5173`
- Vite proxies `/api` requests to `http://127.0.0.1:8000` (`frontend/vite.config.ts`).
- Production build: `cd frontend && npm run build`

## 6. Background Worker Setup (Automatic by Default)

When the FastAPI backend starts, its lifespan manager automatically runs a single supervised background worker thread (`GAMUT_AUTO_WORKER=1` by default) that claims queued Lab/Upload jobs via `SELECT ... FOR UPDATE SKIP LOCKED`, executes the pinned Docker scanners, and stops gracefully on shutdown.

No manual per-experiment worker command is required in normal local usage.

For dedicated/external worker deployments (e.g., separate worker container or manual CLI execution), set `GAMUT_AUTO_WORKER=0` on the API server and run:

```bash
.venv/bin/gamut worker --experiment-id <ID>
# Or process a single job and exit:
.venv/bin/gamut worker --once
```

Stop an external worker cleanly with `Ctrl+C`.

## 7. Complete Startup Sequence

1. **PostgreSQL:** `docker compose up -d` -> verify with `docker exec gamut-postgres pg_isready -U gamut -d gamut`.
2. **Backend (includes supervised background worker):** `.venv/bin/python -m uvicorn gamut.api.app:app --host 127.0.0.1 --port 8000` -> verify `http://127.0.0.1:8000/api/v1/health` and `http://127.0.0.1:8000/api/v1/worker/status`.
3. **Frontend:** `cd frontend && npm run dev` -> open `http://127.0.0.1:5173`.
