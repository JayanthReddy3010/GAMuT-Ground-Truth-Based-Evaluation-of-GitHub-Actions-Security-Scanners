# GAMuT

**GAMuT** is a benchmark and interactive analysis platform for GitHub Actions security scanners. It evaluates eight pinned static/security scanners across controlled, deliberately seeded ground-truth workflows (**Part A**), a real-world workflow corpus (**Part B**), an interactive lab and upload sandbox (**Phase 8**), and optional AI-assisted result analysis (**Part C**). GAMuT is an evaluation platform, not a new scanner, and live repository monitoring is not implemented.

---

## A. Project Overview & Current Status

- **Part A (Controlled Ground-Truth Evaluation):** Deterministic hardening, 14 mutation operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`), independent safe-YAML/schema/predicate validators, matching across 4 tolerances (`overlap`, `lines_2`, `lines_5`, `whole_step`), recall/Wilson 95% CIs/cluster bootstrap/twin control/Jaccard metrics. **Status:** *Accepted with documented limitations* (single-author human audit with advisory AI reviews instead of two-reviewer human Cohen's kappa; `DEF-05` historical `T1` span sensitivity disclosed; live `gamut` SQL triggers pending separate deployment).
- **Part B (Real-World Corpus Evaluation):** Licence-verified workflow ingestion from `sparkrew/github-actions-security`, directory-batched/repo-shaped scanning, coverage/density/Jaccard/runtime/reliability metrics (no ground truth, no recall/ranking), and stratified finding-label sampling. **Status:** *Partially ready — documented gaps* (`81/2,722` workflows ingested on verified subset; `0` human finding labels submitted yet; `§23.2` `/metrics/corpus/*` & `/capability` routes and DB `Finding` redaction pending).
- **Interactive Lab & Uploads (Phase 8):** Live target discovery, diff preview, custom edit labelling (`custom_unvalidated_ground_truth`), upload sandbox, and experiment promotion.
- **Part C (Optional AI-Assisted Analysis):** Provider-agnostic client (`ollama`, `openai`, `gemini`), narrative number checker, structured workflow filter validation, "why missed" hypotheses, finding clustering, and rule-mapping drafts. Works fully without AI configured.

**Tech Stack:** Python `3.13`, FastAPI + Uvicorn + Pydantic v2, SQLAlchemy 2 + Alembic, PostgreSQL 16 (Docker), `ruamel.yaml`, Dockerized pinned scanners, React 18 + TypeScript + Vite.

---

## B. System Prerequisites

- **OS:** Windows 11 with **WSL2 Ubuntu** (recommended; keep the repo on the WSL filesystem) or native Linux (`linux/amd64`).
- **Python:** `>=3.13,<3.14` (verified `3.13.18`) + [`uv`](https://docs.astral.sh/uv/)
- **Node.js & npm:** Node `v22.x` (verified `v22.22.1`), npm `9.x+`
- **Docker:** Docker Desktop (with WSL2 backend) + Docker Compose
- **Git:** `2.x+`

Verify versions:
```bash
python3 --version && uv --version && node --version && npm --version && docker --version && git --version
```

---

## C. Clone Instructions

1. Obtain access to the private GitHub repository from the project owner.
2. Clone and inspect status:
```bash
git clone <PRIVATE_GITHUB_REPO_URL> gamut
cd gamut
git branch --show-current
git status --short
```

---

## D. Environment Configuration

Copy `.env.example` to `.env` (`chmod 600 .env`) and generate independent local passwords. Never commit `.env` or real credentials. See [docs/ENVIRONMENT_VARIABLES.md](docs/ENVIRONMENT_VARIABLES.md) for the complete table of `POSTGRES_*`, `GAMUT_APP_*`, and optional `GAMUT_AI_*` variables.

---

## E. PostgreSQL Setup

GAMuT runs **PostgreSQL 16** in Docker (`gamut-postgres` mapped to `127.0.0.1:5433`) to avoid conflicting with any host PostgreSQL service on port `5432`. See [docs/DATABASE_SETUP.md](docs/DATABASE_SETUP.md) for step-by-step instructions, health checks, `gamut_test` creation, Alembic migrations (`alembic upgrade head`), and troubleshooting.

---

## F. Backend Setup & Commands

```bash
uv sync --python 3.13.18
.venv/bin/gamut db-ping
.venv/bin/alembic upgrade head
.venv/bin/gamut sync-scanners

# Start FastAPI backend (localhost only)
.venv/bin/python -m uvicorn gamut.api.app:app --host 127.0.0.1 --port 8000
```
- **API Docs (Swagger/OpenAPI):** `http://127.0.0.1:8000/docs`
- **Health Endpoint:** `http://127.0.0.1:8000/api/v1/health`
- **Lint:** `.venv/bin/ruff check src tests`
- **Stop:** `Ctrl+C`

---

## G. Frontend Setup & Commands

```bash
cd frontend
npm ci
npm run typecheck    # tsc --noEmit
npm run build        # tsc --noEmit && vite build
npm run dev          # http://127.0.0.1:5173 (proxies /api -> http://127.0.0.1:8000)
```
- CORS in `src/gamut/api/app.py` allows `http://127.0.0.1:5173` and `http://localhost:5173`.

---

## H. Scanner Setup (8 Plan Entries)

GAMuT pins 8 offline Docker scanners in `scanners.lock`. Note that `frizbee` (`0.1.12`) was retired after an offline `SIGSEGV` probe failure and replaced by **`scharf` (`1.4.2`)**. See [docs/SCANNER_SETUP.md](docs/SCANNER_SETUP.md) for per-scanner versions, Dockerfiles, invocations, network/resource isolation, and probe verification.

---

## I. Worker & Queue Setup

Jobs are stored in PostgreSQL (`job` table) and claimed via `SELECT ... FOR UPDATE SKIP LOCKED` (`src/gamut/jobs/queue.py`).
```bash
# Process a single job and exit
.venv/bin/gamut worker --once

# Process jobs for one experiment ID
.venv/bin/gamut worker --experiment-id <ID>
```
Stop cleanly with `Ctrl+C`.

---

## J. Testing Commands

All integration tests target `gamut_test` (enforced by `tests/conftest.py` fail-closed guard; never run destructive tests against `gamut`):
```bash
# Safe non-Docker backend unit & integration tests (gamut_test)
.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k "not docker" -q

# Scanner adapter & normaliser unit tests (no Docker required)
.venv/bin/pytest tests/test_phase3_adapters_and_normalise.py -v

# Live Docker scanner tests (requires built local scanner images; not run in repo-prep verification)
.venv/bin/pytest tests/test_phase1_probes.py tests/test_phase3_real_scanners.py -v

# Frontend typecheck & build
cd frontend && npm run typecheck && npm run build
```
*Note: A Playwright browser test suite (`frontend/tests/`) is not currently implemented in the repository.*

---

## K. Complete Startup Sequence

1. **PostgreSQL:** `docker compose up -d` -> `docker exec gamut-postgres pg_isready -U gamut -d gamut`
2. **Backend:** `.venv/bin/python -m uvicorn gamut.api.app:app --host 127.0.0.1 --port 8000` -> `http://127.0.0.1:8000/api/v1/health`
3. **Worker (when running scans):** `.venv/bin/gamut worker --experiment-id <ID>`
4. **Frontend:** `cd frontend && npm run dev` -> `http://127.0.0.1:5173`

---

## L. Troubleshooting

- **Port `5433` connection refused:** Start Docker Desktop and run `docker compose up -d`.
- **`password authentication failed for user "gamut_app"`:** Ensure `GAMUT_APP_PASSWORD` in `.env` matches your PostgreSQL `gamut_app` role password.
- **`vite: Permission denied` or missing `@rollup/rollup-linux-x64-gnu`:** Run `npm ci` inside WSL2 Linux (not Windows Node.js).
- **Frontend `/api` 502/ECONNREFUSED:** Confirm Uvicorn is running on `127.0.0.1:8000`.
- **Scanner image digest mismatch:** Rebuild the affected image from `docker/<scanner>/Dockerfile` and run `.venv/bin/gamut sync-scanners`.

---

## Detailed Guides

- [Setup Guide](docs/SETUP_GUIDE.md)
- [Database Setup](docs/DATABASE_SETUP.md)
- [Environment Variables](docs/ENVIRONMENT_VARIABLES.md)
- [Scanner Setup](docs/SCANNER_SETUP.md)
- [Development Workflow](docs/DEVELOPMENT_WORKFLOW.md)
