# GAMuT

**GAMuT (GitHub Actions Mutation Testing)** is a reproducible benchmark and interactive analysis platform for evaluating static and security scanners targeting GitHub Actions workflows. It pairs deterministic mutation-based ground-truth evaluation (**Part A**) with real-world workflow corpus analysis (**Part B**), an interactive mutation and upload sandbox (**Interactive Lab**), and optional AI-assisted advisory analysis (**Part C**).

> **Scope:** GAMuT is a scanner evaluation and benchmarking platform—not a new security scanner—and does not perform live repository monitoring.

---

## A. Project Overview & Motivation

Static security analyzers for GitHub Actions workflows (`pull_request`, `pull_request_target`, `issue_comment`, `workflow_dispatch`, `push`) differ widely in rule coverage, YAML/expression parsing, repository-context requirements, and finding granularity. Evaluating scanners solely on unlabelled open-source workflows cannot separate true positives from false alarms without manual auditing, whereas isolated toy snippets miss realistic workflow structure.

**Target Audience:** Security researchers, CI/CD tool authors, and software engineering teams evaluating GitHub Actions static analyzers.

**What GAMuT Evaluates:**
- **Capability-scoped detection & localization (Part A):** Measures whether a scanner detects a deliberately seeded weakness within its declared capability scope (`truth/capability.yaml`) across four location tolerances (`overlap`, `lines_2`, `lines_5`, `whole_step`), while remaining silent on paired hardened and safe-twin controls.
- **Cross-scanner agreement & execution reliability (Part B):** Measures native finding counts, pairwise Jaccard agreement, runtime, and execution reliability on open-source workflows without claiming precision or recall where exhaustive ground truth is absent.

---

## B. Research Workflow Overview

1. **Ground-Truth Benchmark & Mutations (Part A):** Base workflows are deterministically hardened (`src/gamut/harden/`) and mutated via 14 operators across 5 weakness classes (`I1–I3` injection, `P1–P3` excessive permissions, `U1–U3` unpinned dependencies, `T1–T2` privileged triggers, `S1–S3` secret exposure) in `src/gamut/mutate/`. Each case pairs a `hardened`, `mutant`, and `safe_twin` workflow variant.
2. **Independent Validation (`src/gamut/validate/`):** Safe-YAML parsing, JSON Schema validation (`data/schemas/github-workflow.json`), and operator-specific predicate checks verify each `(hardened, mutant, safe_twin)` triplet before scanning.
3. **Offline Scanner Execution (`src/gamut/scanners/`, `src/gamut/worker/`):** Jobs are queued in PostgreSQL (`SELECT ... FOR UPDATE SKIP LOCKED`) and executed inside pinned, network-isolated (`--network=none`) Docker containers.
4. **Finding Normalization & Differential Matching (`src/gamut/match/`):** Raw scanner outputs are normalized into a unified schema (with secret redaction) and matched differentially against ground truth—requiring mutant detection and absence of spurious matches on paired controls. Scanners never establish ground truth.
5. **Statistical Evaluation (`src/gamut/metrics/`):** Computes capability-scoped recall, Wilson 95% confidence intervals, base-workflow cluster-bootstrap 95% confidence intervals, twin false-positive behavior, and Jaccard agreement.

---

## C. Architecture

```mermaid
flowchart LR
  UI["React 18 + TypeScript UI<br/>Vite dev (:5173, /api proxy)"] -->|HTTP /api/v1/*| API["FastAPI Backend (:8000)<br/>src/gamut/api/"]
  API -->|SQLAlchemy 2 + psycopg| DB[("PostgreSQL 16 (:5433)<br/>alembic/ migrations")]
  API -->|Lifespan GAMUT_AUTO_WORKER=1| WRK["WorkerManager / SKIP LOCKED Queue<br/>src/gamut/worker/, src/gamut/jobs/"]
  WRK -->|Reads & writes| DB
  WRK -->|docker run --network=none| SCN["8 Pinned Scanner Containers<br/>scanners.lock + docker/"]
  SCN -.->|Frozen rules & truth| TRUTH["truth/ + data/schemas/ + fetched Semgrep rules"]
  SETUP["Setup Automation<br/>./gamut.sh / .\gamut.ps1"] -->|Provisions| DB
  SETUP -->|Builds & verifies| SCN
```

---

## D. Implemented Features & Capabilities

| Component | Status | Implementation Location | Notes |
|---|---|---|---|
| **Part A Mutation & Validation Engine** | Implemented | `src/gamut/harden/`, `mutate/`, `validate/`, `part_a/` | 14 operators (`I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, `S1–S3`) |
| **8-Scanner Offline Docker Harness** | Implemented | `src/gamut/scanners/`, `scanners.lock`, `docker/` | `--network=none`, `--cap-drop=ALL`, resource/timeout limits |
| **PostgreSQL `SKIP LOCKED` Queue & Auto-Worker** | Implemented | `src/gamut/jobs/`, `src/gamut/worker/` | Supervised thread via `GAMUT_AUTO_WORKER=1` or CLI `gamut worker` |
| **Differential Matcher & Metrics** | Implemented | `src/gamut/match/`, `src/gamut/metrics/` | 4 tolerances, Wilson & cluster-bootstrap CIs, Jaccard |
| **Part B Corpus Ingestion & Metrics** | Implemented | `src/gamut/part_b/`, `src/gamut/api/corpus.py` | Raw third-party corpora excluded from public repo |
| **Interactive Lab & Upload Sandbox** | Implemented | `src/gamut/api/lab.py`, `uploads.py`, `frontend/src/components/lab/` | Live target discovery, diff preview, upload sandbox |
| **Part C Optional AI Advisory Insights** | Optional | `src/gamut/ai/`, `src/gamut/api/ai.py` | Disabled unless `GAMUT_AI_PROVIDER` is set (`ollama`, `openai_compatible`, `gemini`); strictly advisory |
| **Multi-Reviewer Human Validation (κ)** | Future / Pending | `src/gamut/audit/` | Single-author review implemented; two-reviewer Cohen's κ pending |

---

## E. Technology Stack

| Layer | Technologies & Pinned Versions (`pyproject.toml`, `frontend/package.json`, `docker-compose.yml`) |
|---|---|
| **Python Runtime** | `>=3.13,<3.14` (`.python-version`: `3.13`, verified `3.13.18`), managed via `uv` (`uv.lock`) |
| **Backend** | `fastapi>=0.115,<1.0`, `uvicorn>=0.32,<1.0`, `pydantic>=2.9,<3.0`, `pydantic-settings>=2.6,<3.0`, `sqlalchemy>=2.0,<3.0`, `alembic>=1.14,<2.0`, `psycopg[binary]>=3.2,<4.0`, `ruamel.yaml>=0.18,<1.0`, `pyyaml>=6.0,<7.0`, `jsonschema>=4.23,<5.0`, `httpx>=0.27,<1.0` |
| **Database** | PostgreSQL 16 (`postgres:16` in `docker-compose.yml`, mapped to `127.0.0.1:5433`) |
| **Frontend** | `react ^18.3.1`, `react-dom ^18.3.1`, `typescript ^5.6.3`, `vite ^5.4.11`, `@playwright/test ^1.66.0` (Node.js `v22.x` verified) |

---

## F. Installation & Quick Start

**Supported Platform:** **Windows 10/11 with WSL2 Ubuntu** (clone inside the WSL2 Linux filesystem, e.g., `~/gamut`) and **Docker Desktop with WSL2 integration**, or **native Linux (`linux/amd64`)**. Native Windows without WSL2 is **not supported** or verified for Vite's Linux Rollup binary and Linux scanner containers.

```bash
# 1. Clone into the WSL2 Ubuntu filesystem (from WSL2 terminal)
git clone <REPOSITORY_URL> gamut
cd gamut

# 2. Check prerequisites
./gamut.sh doctor

# 3. Single-command idempotent setup + start (backend :8000, frontend :5173)
./gamut.sh start
```

From **Windows PowerShell**, you can delegate into WSL2 Ubuntu using:
```powershell
.\gamut.ps1 doctor
.\gamut.ps1 start
```

Available launcher subcommands: `doctor`, `setup [--rebuild-scanners] [--skip-scanners]`, `start [--skip-scanners]`, `stop [--with-db]`, `status`, `verify-scanners`, and `reset --yes-destroy-data` (explicit confirmation required).

- **Dashboard UI:** `http://127.0.0.1:5173`
- **Backend API Docs:** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/api/v1/health`

---

## G. Database, Dataset & Scanner Setup

- **PostgreSQL 16 (`docker-compose.yml`):** Starts `gamut-postgres` on `127.0.0.1:5433` with persistent volume `gamut_pgdata`. `./gamut.sh setup` creates `.env` (if missing, `chmod 600`), waits for `pg_isready`, creates `gamut_test` if absent, ensures `GAMUT_APP_USER` exists, runs `.venv/bin/gamut db-ping` and `.venv/bin/alembic upgrade head` (7 migrations to `f1a2b3c4d5e6`), automatically restores `data/seed/gamut_seed.sql.gz` if the `workflow` table is empty (`711` workflows, `1,902` variants, `315` cases, `24` experiments, `16,136` executions, `25,563` findings, `9,284` matches, `180` AI advisory assessments), and runs `.venv/bin/gamut sync-scanners`.
- **Included Benchmark Datasets & Evidence:**
  - `data/bases/` (`2` files): Part A v1 & v2 base workflow manifests.
  - `data/cases/` (`1,361` files) & `data/cases_v2/` (`1,201` files): Part A v1 & v2 `(original, hardened, mutant, twin)` workflow cases.
  - `data/corpus/` (`1,001` files): Part B real-world GitHub Actions workflow corpus & provenance manifests.
  - `data/audit/` (`2` files) & `data/lab/` (`57` files): Stratified audit samples & lab experiment artifacts.
  - `data/runs/` (`32,737` files; `8,091` `metadata.json` records): Raw scanner execution evidence (`stdout`, `stderr`, `result.json`, `metadata.json`).
  - `data/probes/` (`90` files) & `data/schemas/` (`1` file): Synthetic scanner probes (including 81 historical probe JSONs) and workflow JSON schema.
  - `results/` (`11` files): Exported Part A / Part A v2 metrics, validation, and review summaries.
- **Eight Active Scanners (`scanners.lock`):** `zizmor` (`1.33.1`), `poutine` (`1.1.6`), `actionlint` (`1.7.12`), `semgrep` (`1.188.0`), `scharf` (`1.4.2`, replacing retired `frizbee` `0.1.12`), `gitleaks` (`8.30.1`), `scorecard` (`5.7.0`), and `octoscan` (`0.1.7`). All images are built from `docker/<name>/Dockerfile` without `latest` tags and verified via `./gamut.sh verify-scanners` (`exact_lock_digest` or `local_build_verified` via `org.gamut.build_input_hash`).
- **Semgrep Rules (`scripts/fetch_semgrep_rules.py`):** The 27 Semgrep GitHub Actions rules (`Semgrep Rules License v1.0`, commit `8eb1ac1eaf0926a8b0434a68552f74edcda40db4`) are excluded from Git and automatically downloaded and SHA-256 verified into `data/semgrep_rules/github-actions/` during `setup`.

---

## H. Configuration

GAMuT loads settings from `.env` (never commit `.env`) via `src/gamut/config.py`. Copy `.env.example` or let `./gamut.sh setup` generate `.env` with randomized local database passwords. Key variables: `POSTGRES_HOST`, `POSTGRES_PORT` (`5433`), `POSTGRES_DB` (`gamut`), `POSTGRES_USER` (`gamut`), `POSTGRES_PASSWORD`, `GAMUT_APP_USER` (`gamut_app`), `GAMUT_APP_PASSWORD`, `GAMUT_AUTO_WORKER` (`1`), and optional `GAMUT_AI_*` settings. See [docs/ENVIRONMENT_VARIABLES.md](docs/ENVIRONMENT_VARIABLES.md).

---

## I. Usage & CLI Workflows

Core CLI subcommands (`src/gamut/cli.py`, invoked via `.venv/bin/gamut <cmd>`):

```bash
.venv/bin/gamut version
.venv/bin/gamut db-ping
.venv/bin/gamut sync-scanners
.venv/bin/gamut worker --once
.venv/bin/gamut worker --experiment-id <ID>
.venv/bin/gamut jobs
.venv/bin/gamut executions
```

Additional subcommands: `enqueue`, `evidence`, `match`, and `metrics`. See [docs/DEVELOPMENT_WORKFLOW.md](docs/DEVELOPMENT_WORKFLOW.md).

---

## J. Testing & Verification

Integration tests in `tests/conftest.py` isolate all writes to `gamut_test` and revoke access to `gamut` and `postgres`:

```bash
# Safe backend unit, integration & probe hash tests (excludes live Docker scanner runs)
.venv/bin/pytest tests/ --ignore=tests/test_phase3_real_scanners.py -q

# Setup automation unit tests
.venv/bin/pytest tests/test_stage4d_setup_automation.py -v

# Backend lint
.venv/bin/ruff check src tests

# Frontend typecheck, build, and Playwright E2E (requires backend on :8000)
cd frontend
npm run typecheck
npm run build
npm run test:e2e
```

*Note:* `tests/test_gap02_licence_verification.py::test_gap02_register_reconciliation_and_no_duplicates` automatically skips when the excluded real-world corpus manifest (`data/corpus/manifests/`) is absent from the public repository.

---

## K. Documentation Navigation

- [Setup Guide](docs/SETUP_GUIDE.md) — Single-command launcher (`./gamut.sh`, `.\gamut.ps1`) and manual prerequisites.
- [Database Setup](docs/DATABASE_SETUP.md) — PostgreSQL 16 Docker setup, `gamut_test` creation, and Alembic migrations.
- [Environment Variables](docs/ENVIRONMENT_VARIABLES.md) — Complete `.env` variable reference and optional AI provider setup.
- [Scanner Setup](docs/SCANNER_SETUP.md) — Pinned versions, Dockerfiles, `./gamut.sh verify-scanners`, and Semgrep rule verification.
- [Development Workflow](docs/DEVELOPMENT_WORKFLOW.md) — Branching, pre-commit checks, and schema change rules.

---

## L. Research Integrity & Limitations

- **Complete Benchmark Data & Sanitization:** All Part A (`data/cases/`), Part A v2 (`data/cases_v2/`), Part B (`data/corpus/`), `data/runs/`, `data/audit/`, `data/lab/`, `results/`, and the portable PostgreSQL seed (`data/seed/gamut_seed.sql.gz`) are included. Hardcoded original-machine prefixes in `data/runs/` `metadata.json`, `data/corpus/manifests/`, and `variant.storage_path` were normalized to portable relative paths (`resolve_storage_path` in `src/gamut/config.py`) without altering any scanner findings, hashes, or metrics.
- **Ground Truth & AI Separation:** Part C AI outputs are strictly advisory and never substitute for ground truth; Part A multi-reviewer human inter-rater agreement (Cohen's κ) remains future work.
- **No Unverified Accuracy Claims:** Scanner results depend on declared capability scope (`truth/capability.yaml`) and matching tolerance (`overlap`, `lines_2`, `lines_5`, `whole_step`).

---

## M. Licensing & Attribution

- **Intended Project License:** **MIT** (to be selected during GitHub repository creation, pending formal owner and contributor authorization; no root `LICENSE` file is currently included).
- **Third-Party Components:** Pinned scanners in `scanners.lock` retain their upstream licenses (`MIT`, `Apache-2.0`, `LGPL-2.1`, `GPL-3.0`). The 27 Semgrep rules retrieved by `scripts/fetch_semgrep_rules.py` are governed by the **Semgrep Rules License v1.0** (`https://semgrep.dev/legal/rules-license`).
