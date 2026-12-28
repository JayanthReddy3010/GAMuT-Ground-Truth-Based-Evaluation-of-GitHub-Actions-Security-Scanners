# GAMuT

**GAMuT (GitHub Actions Mutation Testing)** is a controlled, reproducible benchmark and interactive analysis platform for evaluating static and security scanners targeting GitHub Actions workflows. GAMuT pairs deterministic mutation-based ground truth (**Part A**) with real-world workflow corpus scanning (**Part B**), an interactive lab and upload sandbox (**Phase 8**), and optional AI-assisted advisory analysis (**Part C**).

> **Scope Note:** GAMuT is an evaluation and benchmarking platform—not a new security scanner—and does not perform live repository monitoring.

---

## 1. Project Overview

### Research Problem
Static security analyzers for GitHub Actions workflows (`pull_request`, `pull_request_target`, `issue_comment`, `workflow_dispatch`, `push`) differ substantially in rule coverage, expression/YAML parsing, repository-context requirements, and finding granularity. Evaluating scanners on unlabelled open-source workflows alone cannot separate true positives from false alarms without manual auditing, whereas synthetic toy examples lack realistic workflow structure.

### Motivation & Objectives
1. **Controlled Ground-Truth Evaluation (Part A):** Measure scanner recall, localization accuracy, and false-positive resistance on realistic workflows using deterministic vulnerability mutations and paired safe-twin controls.
2. **Real-World Corpus Observation (Part B):** Measure cross-scanner signal density, pairwise agreement, runtime, and execution reliability across licence-verified open-source GitHub Actions workflows.
3. **Reproducible Offline Execution:** Pin all scanner binaries, Docker image digests, and vendored Semgrep rules in `scanners.lock`, executing scans under `--network=none`.
4. **Interactive Exploration & Advisory AI (Phase 8 & Part C):** Enable interactive mutation/upload testing and strictly advisory, hallucination-checked AI explanations without conflating AI output with human ground truth.

### Main Contributions
- Offline, network-isolated (`--network=none`) container harness for eight pinned GitHub Actions security scanners.
- Deterministic YAML mutation engine with 14 operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`) producing `(hardened, mutant, safe_twin)` triplets.
- Differential matching engine across four location tolerances (`overlap`, `lines_2`, `lines_5`, `whole_step`) with Wilson 95% and base-workflow cluster-bootstrap 95% confidence intervals.
- PostgreSQL-backed `SKIP LOCKED` job queue, FastAPI REST API, and React/TypeScript analytical dashboard.

---

## 2. Research Scope

- **Part A — Controlled Mutation Benchmark:** Evaluates scanners on `300` accepted `(hardened, mutant, safe_twin)` cases (`7,200` canonical scanner executions in `Experiment #3`, `0` failures) across 5 weakness classes (`code_injection`, `excessive_permissions`, `unpinned_actions`, `dangerous_triggers`, `secret_exposure`). Not every scanner targets all 5 classes; recall is evaluated per scanner capability scope (`truth/capability.yaml`).
- **Part B — Real-World Workflow Corpus:** Evaluates scanners on `650` eligible real-world workflows from `30` repositories (`5,200` canonical executions, `10,158` native findings in `Experiment #21`). Because real-world corpus workflows lack exhaustive ground truth, Part B reports native signal counts, pairwise Jaccard agreement, runtime, and reliability—not recall or precision.
- **Part C — Optional AI-Assisted Advisory Analysis:** Provider-agnostic client (`ollama`, `openai_compatible`, `gemini`) supporting narrative summaries with numerical verification, structured workflow filter validation, "why missed" hypotheses, finding clustering, rule-mapping drafts, and Part B advisory finding review (`180` stratified findings). AI assessments are strictly advisory and never treated as human ground truth.

---

## 3. Main Capabilities

- **Workflow Ingestion & Provenance (`src/gamut/part_b/`):** Licence-verified, commit-pinned ingestion with SHA-256 deduplication and YAML schema validation.
- **Deterministic Hardening & Mutation (`src/gamut/harden/`, `src/gamut/mutate/`):** 14 mutation operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`) with independent safe-YAML, JSON Schema, and predicate validators (`src/gamut/validate/`).
- **Offline Scanner Execution (`src/gamut/scanners/`, `src/gamut/worker/`):** Dockerized execution (`--network=none`) with digest verification, normalized finding schema, and secret redaction.
- **Differential Matching & Statistics (`src/gamut/match/`, `src/gamut/metrics/`):** Twin-aware outcome classification across 4 tolerances (`overlap`, `lines_2`, `lines_5`, `whole_step`), Wilson 95% CIs, cluster bootstrap CIs, and McNemar/Jaccard metrics.
- **Interactive Lab & Upload Sandbox (`src/gamut/api/lab.py`, `uploads.py`):** Live target discovery, diff preview, custom edit labelling (`custom_unvalidated_ground_truth`), upload sandbox (`data/uploads/`), and async worker execution.
- **AI Advisory Insights (`src/gamut/ai/`):** Optional narrative, clustering, and explanation endpoints with number-checking against stored DB metrics.
- **Analytical Dashboard (`frontend/`):** Multi-view React/TypeScript dashboard covering Overview, Controlled Benchmark, Scanner Comparison, Dataset & Quality, Real-World Corpus, Interactive Lab (3 sub-pages), AI Insights, Guide, and About.

---

## 4. Architecture

```text
┌──────────────────────────────┐      HTTP /api/* (Vite proxy in dev)      ┌──────────────────────────────────┐
│  React 18 + TypeScript UI    │ ────────────────────────────────────────▶ │  FastAPI Backend (Uvicorn :8000) │
│  Vite (:5173 dev)            │ ◀──────────────────────────────────────── │  src/gamut/api/                  │
└──────────────────────────────┘                                           └───────┬──────────────────┬───────┘
                                                                                   │                  │
                                                                    SQLAlchemy 2   │                  │ Supervised Thread
                                                                    + psycopg 3    ▼                  ▼ (GAMUT_AUTO_WORKER=1)
┌──────────────────────────────┐                                           ┌───────────────┐  ┌───────────────────┐
│  8 Pinned Scanner Containers │ ◀────── docker run --network=none ─────── │ PostgreSQL 16 │◀─│ WorkerManager /   │
│  (zizmor, poutine, actionlint│                                           │ (:5433)       │  │ SKIP LOCKED Queue │
│   semgrep, scharf, gitleaks, │                                           └───────────────┘  └───────────────────┘
│   scorecard, octoscan)       │
└──────────────────────────────┘
```

- **Backend:** Python `3.13`, FastAPI (`gamut.api.app:app`), Pydantic v2, SQLAlchemy 2, Alembic migrations (`alembic/`).
- **Database:** PostgreSQL 16 in Docker (`gamut-postgres` on `127.0.0.1:5433`), separating admin migrations (`POSTGRES_USER`) from restricted runtime role (`GAMUT_APP_USER`).
- **Worker:** PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` job queue (`src/gamut/jobs/queue.py`), either managed inside FastAPI lifespan (`GAMUT_AUTO_WORKER=1`) or invoked via CLI (`gamut worker`).
- **Frontend:** React 18, TypeScript, Vite (`frontend/`), proxying `/api` to `http://127.0.0.1:8000` in development and preview modes.

---

## 5. Technology Stack

| Layer | Technologies & Pinned Constraints (`pyproject.toml`, `frontend/package.json`) |
|---|---|
| **Python Runtime** | `>=3.13,<3.14` (verified `3.13.18`), managed via `uv` (`uv.lock`) |
| **Backend Web & Validation** | `fastapi>=0.115,<1.0`, `uvicorn>=0.32,<1.0`, `pydantic>=2.9,<3.0`, `pydantic-settings>=2.6,<3.0`, `python-multipart>=0.0.34` |
| **Database & Migrations** | PostgreSQL 16 (`docker-compose.yml`), `sqlalchemy>=2.0,<3.0`, `alembic>=1.14,<2.0`, `psycopg[binary]>=3.2,<4.0` |
| **YAML, Schemas & HTTP** | `ruamel.yaml>=0.18,<1.0`, `pyyaml>=6.0,<7.0`, `jsonschema>=4.23,<5.0`, `httpx>=0.27,<1.0`, `python-dotenv>=1.0,<2.0` |
| **Backend Tooling** | `pytest>=8.3,<9.0`, `ruff>=0.8,<1.0`, `hatchling` |
| **Frontend** | `react ^18.3.1`, `react-dom ^18.3.1`, `typescript ^5.6.3`, `vite ^5.4.11`, `@playwright/test ^1.66.0` |

---

## 6. Repository Structure

```text
gamut/
├── README.md                        # Project overview, setup, and operational guide
├── pyproject.toml / uv.lock         # Python package metadata and locked dependencies
├── scanners.lock                    # Pinned scanner versions, hashes, and image digests
├── docker-compose.yml               # PostgreSQL 16 Docker service definition
├── .env.example                     # Environment variable template (never commit .env)
├── alembic/                         # Alembic configuration and 7 schema migrations
├── docker/                          # Dockerfiles for the 8 active scanners (+ retired frizbee)
├── src/gamut/                       # Backend package (ai, api, audit, db, harden, jobs, match, metrics, mutate, part_a, part_b, runs, scanners, validate, worker)
├── frontend/                        # React + TypeScript + Vite dashboard & Playwright E2E tests
├── tests/                           # Pytest unit and integration suite (isolated to gamut_test)
├── scripts/                         # Experiment execution helper scripts (e.g., run_part_a.py)
├── truth/                           # [PROTECTED] Capability matrix (capability.yaml) & rule mappings
├── data/                            # [PROTECTED] Bases, cases, corpus, probes, schemas, semgrep_rules (data/uploads/ gitignored)
├── results/                         # [PROTECTED] Exported JSON metrics, validation & inventory artifacts
├── paper/                           # Research paper draft, tables, and figures
├── docs/                            # Setup guides, research docs, and indexed phase reports (docs/README.md)
└── reports/                         # Audit, live testing, and UI verification reports
```

- **Source code:** `src/gamut/`, `frontend/src/`, `alembic/`, `docker/`, `tests/`, `scripts/`.
- **Protected research evidence:** `truth/`, `data/` (excluding runtime `data/uploads/`), `results/`, `scanners.lock`. Do not alter these without explicit methodology governance.
- **Generated / local-only (gitignored):** `.venv/`, `.env`, `data/uploads/`, `frontend/node_modules/`, `frontend/dist/`, `frontend/test-results/`, `.pytest_cache/`, `.ruff_cache/`.

---

## 7. Prerequisites & Supported Platforms

- **Supported Platforms:** Ubuntu `x86_64` (native Bash) and Windows `x64` (native PowerShell with Docker Desktop Linux containers). `ARM64` is currently unsupported because pinned scanner images require `x86_64`/`amd64`.
- **Automatically Provisioned (via `setup` / `start`):** Python `3.13` (`>=3.13,<3.14`), `uv`, Node.js `>= 20` (`22.x` LTS on Ubuntu via NodeSource, `OpenJS.NodeJS.LTS` on Windows via `winget`; tested on `v22.22.1` and `v24.18.0`), `npm`, `.venv`, and `frontend/node_modules`. First-run setup requires internet access and may request `sudo` (Ubuntu) or `winget` / admin approval (Windows) for missing system runtimes or Docker Desktop.
- **Container Infrastructure:** Docker Engine + Compose v2 (Ubuntu) or Docker Desktop in Linux-container mode (Windows).

---

## 8. Installation & Quick Start

**Windows (Native PowerShell):**
```powershell
.\gamut.ps1 setup
.\gamut.ps1 start
# Other commands: status, doctor, verify-scanners, stop
```

**Ubuntu (Native Bash):**
```bash
./gamut.sh setup
./gamut.sh start
# Other commands: status, doctor, verify-scanners, stop
```

Manual step-by-step setup (if preferred):

```bash
# 1. Clone the repository
git clone <REPOSITORY_URL> gamut
cd gamut

# 2. Configure local environment variables
cp .env.example .env
chmod 600 .env
# Edit .env to set strong local POSTGRES_PASSWORD and GAMUT_APP_PASSWORD values

# 3. Install Python dependencies into .venv
uv sync --python 3.13.18

# 4. Install frontend dependencies (inside WSL2 Linux / Linux)
cd frontend
npm ci
cd ..
```

---

## 9. Environment Configuration

All runtime configuration is loaded from `.env` / environment variables via `src/gamut/config.py`. See [`docs/ENVIRONMENT_VARIABLES.md`](docs/ENVIRONMENT_VARIABLES.md) and `.env.example`:

| Variable | Example / Default | Purpose |
|---|---|---|
| `POSTGRES_HOST` | `127.0.0.1` | PostgreSQL host |
| `POSTGRES_PORT` | `5433` | Host port mapped to `gamut-postgres` |
| `POSTGRES_DB` | `gamut` | Target database name |
| `POSTGRES_USER` | `gamut` | Superuser/migration role |
| `POSTGRES_PASSWORD` | *(set locally)* | Required PostgreSQL password |
| `GAMUT_APP_USER` | `gamut_app` | Restricted runtime application role |
| `GAMUT_APP_PASSWORD` | *(set locally)* | Password for `GAMUT_APP_USER` |
| `GAMUT_AUTO_WORKER` | `1` | Controls `WorkerManager` in FastAPI lifespan (`src/gamut/worker/manager.py`); any value other than `0`, `false`, `no`, `off` starts the supervised background worker thread automatically |
| `GAMUT_AI_PROVIDER` | *(empty = disabled)* | Optional Part C provider: `ollama`, `openai_compatible`, or `gemini` |
| `GAMUT_AI_MODEL` | *(empty)* | Model identifier for Part C |
| `GAMUT_AI_BASE_URL` | `http://127.0.0.1:11434` | Provider endpoint (Gemini defaults to `https://generativelanguage.googleapis.com`) |
| `GAMUT_AI_API_KEY` | *(empty)* | API key when using hosted providers (never commit) |

---

## 10. Database Setup

For a **fresh development environment** (do **not** run destructive or schema-resetting commands against an existing populated research `gamut` database):

```bash
# Start PostgreSQL 16 container on 127.0.0.1:5433
docker compose up -d
docker exec gamut-postgres pg_isready -U gamut -d gamut

# Verify connectivity, apply Alembic migrations, and sync scanner metadata
.venv/bin/gamut db-ping
.venv/bin/alembic upgrade head
.venv/bin/gamut sync-scanners
```

- **Test Database Isolation:** Integration tests in `tests/conftest.py` explicitly override `POSTGRES_DB=gamut_test` and `GAMUT_APP_USER=gamut_app_test`, revoking access from `gamut` and `postgres` so tests never touch the research database. See [`docs/DATABASE_SETUP.md`](docs/DATABASE_SETUP.md).

---

## 11. Starting the Application

```bash
# Terminal 1 — Start FastAPI backend (localhost:8000)
.venv/bin/python -m uvicorn gamut.api.app:app --host 127.0.0.1 --port 8000

# Terminal 2 — Start React/Vite frontend (localhost:5173, proxies /api -> :8000)
cd frontend
npm run dev
```

- **Dashboard UI:** `http://127.0.0.1:5173`
- **OpenAPI / Swagger:** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/api/v1/health`
- **External Worker (optional, e.g., when `GAMUT_AUTO_WORKER=0`):**
  ```bash
  .venv/bin/gamut worker --once
  .venv/bin/gamut worker --experiment-id <ID>
  ```

---

## 12. Docker Setup

`docker-compose.yml` defines the `postgres` (`postgres:16`) service (`gamut-postgres` on `127.0.0.1:5433` with named volume `gamut_pgdata`).

`docker/` contains Dockerfiles for the **8 active pinned scanners** in `scanners.lock` plus the retired `frizbee` definition:
- **General-purpose:** `zizmor` (`1.33.1`, MIT), `poutine` (`1.1.6`, Apache-2.0), `actionlint` (`1.7.12`, MIT), `semgrep` (`1.188.0`, LGPL-2.1, using vendored rules in `data/semgrep_rules/github-actions`).
- **Specialised:** `scharf` (`1.4.2`, Apache-2.0; replaced retired `frizbee` `0.1.12`), `gitleaks` (`8.30.1`, MIT), `scorecard` (`5.7.0`, Apache-2.0), `octoscan` (`0.1.7`, GPL-3.0).

Starting `docker compose up -d` starts PostgreSQL only; scanner containers are built and invoked on demand with `--network=none` by `src/gamut/scanners/docker_runner.py`. See [`docs/SCANNER_SETUP.md`](docs/SCANNER_SETUP.md).

---

## 13. Testing

```bash
# Backend lint
.venv/bin/ruff check src tests

# Safe backend unit & integration suite (isolated to gamut_test; excludes Docker scanner tests)
.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k "not docker" -q

# Frontend typecheck and production build
cd frontend
npm run typecheck
npm run build

# Frontend Playwright E2E smoke tests (requires backend + frontend or configured server)
npm run test:e2e
```

---

## 14. Benchmark and Evaluation Workflow

- **Controlled Benchmark (Part A):** Uses pinned base workflows (`data/bases/`), 14 deterministic mutation operators (`data/cases/`), and paired safe twins to measure capability-scoped recall, localization sensitivity (`overlap`, `lines_2`, `lines_5`, `whole_step`), and twin control behavior.
- **Real-World Corpus (Part B):** Evaluates the 8 scanners across `650` eligible open-source workflows (`Experiment #21`) without ground truth, reporting native signal rates, pairwise Jaccard overlap, and runtime reliability.
- **Synthetic Scanner Probes:** Standalone probe inputs (`data/probes/`) verify offline scanner behavior and output parsing (`docs/probe_report.md`).
- **AI Advisory Assessments:** Optional Part C outputs and the 180-finding Part B advisory review are stored separately from human ground truth (`ai_advisory_assessment` / `ai_call`) and labelled as advisory.
- **Independent Human Validation Status:** Part A ground truth underwent single-author human review with advisory AI checks; independent two-reviewer inter-rater validation (Cohen's kappa) remains pending.

---

## 15. Deployment

GAMuT is currently configured for **local / single-host research execution** (`127.0.0.1:8000` backend, `127.0.0.1:5173` Vite dev/preview proxy, local Docker socket for `--network=none` scanner containers, and `127.0.0.1:5433` PostgreSQL). Production hosting requires provider-specific configuration for TLS termination, restricted `CORS` origins in `src/gamut/api/app.py`, authentication/access control (not built into the local research API), persistent volume management for PostgreSQL and `data/uploads/`, and worker isolation.

---

## 16. Limitations

- **Single-author ground-truth audit:** Part A validation was completed by a single reviewer with AI advisory checks rather than two independent human reviewers (no Cohen's kappa yet).
- **Historical `DEF-05` `T1` span sensitivity:** Documented in Part A reports (`results/` and `docs/`).
- **Scanner capability & input-path scope:** `octoscan` and `gitleaks` reported zero findings on the 650-workflow Part B corpus (documented in the external research-integrity archive), and scanners are evaluated strictly within their declared capability matrix (`truth/capability.yaml`).
- **Part B ground truth:** Real-world corpus workflows have no exhaustive ground truth; therefore recall, precision, and F1 are not computed on Part B.
- **Local research deployment:** No multi-tenant auth or HTTPS termination is bundled in the FastAPI app.

---

## 17. Citation, Licensing & Documentation Index

- **Repository License:** MIT License (see [`LICENSE`](LICENSE)); benchmark workflow corpora and third-party scanners retain their respective upstream licences (see `scanners.lock` and `docs/phase5_licensing_and_provenance.md`).
- **Upstream Dataset Citation:** Fares et al. (SparKRew), *Systematic Comparison of GitHub Actions Workflow Security Scanners* (Zenodo `10.5281/zenodo.23129389`).
- **Documentation Index:** See [`docs/README.md`](docs/README.md) for setup guides, methodology specs, research documentation, and audit reports.
