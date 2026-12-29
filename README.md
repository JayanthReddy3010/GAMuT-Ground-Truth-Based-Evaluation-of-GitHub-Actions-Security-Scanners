# GAMuT

**GAMuT (Ground Truth-Based Evaluation of GitHub Actions Security Scanners / GitHub Actions Mutation Testing)** is a reproducible benchmarking platform and interactive analysis environment for evaluating static security analyzers targeting GitHub Actions workflows. GAMuT pairs deterministic mutation-based ground truth (**Part A**) with real-world workflow corpus scanning (**Part B**), an interactive experimentation and upload sandbox (**Interactive Lab**), and an optional, evidence-bounded advisory assistant (**AI Workbench & Assistant**).

> **Scope Note:** GAMuT is a research evaluation and benchmarking platform—not a new security scanner—and does not perform live repository monitoring.

---

## 1. Research Motivation & Problem

Static analyzers for GitHub Actions workflows (`pull_request`, `pull_request_target`, `issue_comment`, `workflow_dispatch`, `push`) differ substantially in rule coverage, YAML/expression parsing, repository-context assumptions, and finding granularity. Evaluating scanners solely on unlabelled open-source workflows cannot separate true positives from false alarms without manual auditing, whereas synthetic toy snippets lack realistic workflow structure.

GAMuT addresses this by combining:
1. **Controlled Ground-Truth Evaluation (Part A):** Injects deterministic vulnerability mutations into hardened real-world workflows alongside paired safe-twin controls (`(hardened, mutant, safe_twin)` triplets) to measure capability-scoped recall, localization sensitivity, and twin-control behavior.
2. **Real-World Corpus Observation (Part B):** Executes the same pinned scanners on licence-verified open-source GitHub Actions workflows to measure cross-scanner signal density, pairwise agreement, runtime, and execution reliability without claiming unverified ground truth.
3. **Offline, Reproducible Execution:** Pins scanner binaries, container digests, and vendored Semgrep rules in [`scanners.lock`](scanners.lock), running containers with `--network=none` and storing content-addressed raw evidence under [`data/runs/`](data/runs/).
4. **Interactive Lab & Advisory AI:** Supports exploratory mutation and YAML-upload scanning plus optional, strictly advisory AI explanations isolated from canonical benchmark ground truth.

---

## 2. Key Implemented Features

- **Eight Pinned Scanners (`scanners.lock`):** `zizmor` (`1.33.1`), `poutine` (`1.1.6`), `actionlint` (`1.7.12`), `semgrep` (`1.188.0`), `scharf` (`1.4.2`, replacing retired `frizbee` `0.1.12`), `gitleaks` (`8.30.1`), `scorecard` (`5.7.0`), and `octoscan` (`0.1.7`).
- **Deterministic Hardening & 14 Mutation Operators (`src/gamut/harden/`, `src/gamut/mutate/`):** Covers 5 weakness classes (`code_injection`, `excessive_permissions`, `unpinned_actions`, `dangerous_triggers`, `secret_exposure`) via `I1–I3`, `P1–P3`, `U1–U3`, `T1–T2`, and `S1–S3`, validated with safe-YAML, JSON Schema, and semantic predicates (`src/gamut/validate/`).
- **Differential Matching & Statistical Metrics (`src/gamut/match/`, `src/gamut/metrics/`):** Evaluates triplets across four tolerances (`overlap`, `lines_2`, `lines_5`, `whole_step`) with Wilson 95% score intervals and base-workflow cluster-bootstrap 95% confidence intervals.
- **PostgreSQL Job Queue & Embedded Worker (`src/gamut/jobs/`, `src/gamut/worker/`):** Uses `SELECT ... FOR UPDATE SKIP LOCKED`, supervised inside FastAPI lifespan (`GAMUT_AUTO_WORKER=1`) or runnable via `gamut worker`.
- **Interactive Lab (`src/gamut/api/lab.py`, `uploads.py`):** Provides Operator Mutation Lab, Custom Free Edit, and Upload Workflow YAML sandboxes isolated from Part A/B benchmark metrics.
- **Optional Advisory AI (`src/gamut/ai/`):** Supports local (`ollama`), `openai_compatible`, and `gemini` providers with deterministic evidence APIs, number/claim validation, and graceful disabled/fallback operation when unconfigured.
- **Multi-View React/TypeScript Dashboard (`frontend/`):** Includes Overview, Controlled Benchmark, Scanner Comparison, Dataset & Quality, Real-World Corpus, Interactive Lab (3 sub-pages), AI Workbench & side-panel Assistant, and About.

---

## 3. High-Level Architecture & Stack

- **Backend:** Python `>=3.13,<3.14` (`uv.lock`), FastAPI (`gamut.api.app:app`, default `127.0.0.1:8000`), SQLAlchemy 2, Alembic (`alembic/`).
- **Database:** PostgreSQL 16 with `pgvector` (`pgvector/pgvector:pg16` in [`docker-compose.yml`](docker-compose.yml), `127.0.0.1:5433`), separating admin migrations (`POSTGRES_USER`) from the restricted runtime role (`GAMUT_APP_USER`).
- **Scanners:** Dockerized Linux/amd64 containers invoked on demand with `--network=none` (`src/gamut/scanners/docker_runner.py`).
- **Frontend:** React `18`, TypeScript `5`, Vite `5` (`127.0.0.1:5173`, proxying `/api` to `127.0.0.1:8000`).

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for component boundaries, lifecycle flows, and trust-boundary diagrams.

---

## 4. Quick Start

GAMuT provides native launchers for **Windows PowerShell** (`x64`, Docker Desktop in Linux-container mode) and **Ubuntu Bash** (`x86_64`, Docker Engine + Compose v2). `ARM64` is currently unsupported due to `linux/amd64` pinned scanner images.

> **Deployment Status:** GAMuT is currently configured for local Docker/Compose development and research execution (not yet deployed as a public hosted web service).

**Clone Repository:**
```bash
git clone https://github.com/JayanthReddy3010/GAMuT-Ground-Truth-Based-Evaluation-of-GitHub-Actions-Security-Scanners.git
cd GAMuT-Ground-Truth-Based-Evaluation-of-GitHub-Actions-Security-Scanners
cp .env.example .env
```

> **Prerequisites for Direct CLI / Tests:** Running `pytest` directly requires `.env` (or `POSTGRES_PASSWORD`) to be configured, and invoking `uv` or `node` directly outside `./gamut.sh` requires their executables on `PATH`. Scanner images are built/provisioned locally from `docker/` and `scanners.lock` during `setup`.

**Windows (Native PowerShell):**
```powershell
.\gamut.ps1 setup
.\gamut.ps1 start
.\gamut.ps1 status
.\gamut.ps1 verify-scanners
.\gamut.ps1 stop
```

**Ubuntu (Native Bash):**
```bash
./gamut.sh setup
./gamut.sh start
./gamut.sh status
./gamut.sh verify-scanners
./gamut.sh stop
```

- **Dashboard UI:** `http://127.0.0.1:5173`
- **Backend API & OpenAPI Docs:** `http://127.0.0.1:8000/docs`
- **Health Endpoint:** `http://127.0.0.1:8000/api/v1/health`

For prerequisites, first-time vs. subsequent setup, optional flags (`--skip-scanners`, `--rebuild-scanners`, `--with-db`), and destructive `reset` warnings, see [`docs/SETUP_GUIDE.md`](docs/SETUP_GUIDE.md).

---

## 5. Reproducibility & Canonical Scientific Seed

A fresh setup applies Alembic migrations (head `b8c9d0e1f2a3`) and restores the canonical seed archive [`data/seed/gamut_seed.sql.gz`](data/seed/gamut_seed.sql.gz) (`SHA-256: 697b817712ca472d94024c1204edac0e091b3f5fad49b8244481d15c48962725`) if benchmark tables are empty:

| Table | Canonical Restored Count | Scope |
|---|---:|---|
| `experiment` | `24` | Part A (`Experiment #3`), Part B (`Experiment #21`), and baseline interactive/corpus runs |
| `workflow` | `711` | Base and corpus workflows |
| `variant` | `1,902` | Hardened, mutant, twin, original, and baseline lab variants |
| `case` | `315` | Ground-truth mutation cases |
| `execution` | `16,136` | Scanner execution records (`raw_output_hash` linked to `data/runs/`) |
| `finding` | `25,563` | Normalized scanner findings |
| `match` | `9,284` | Part A 3-way differential match outcomes |
| `scanner` | `8` | Active pinned scanners |

Interactive Lab or uploaded workflow experiments executed locally will increase `experiment`, `workflow`, `variant`, `execution`, and `finding` counts without altering Part A `match` evaluations. See [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md) and [`docs/DATABASE_SETUP.md`](docs/DATABASE_SETUP.md).

---

## 6. Repository Structure

```text
gamut/
├── README.md                  # Project overview and navigation
├── LICENSE                    # MIT License
├── pyproject.toml / uv.lock   # Python package metadata and locked dependencies
├── scanners.lock              # Pinned scanner versions, hashes, and image digests
├── docker-compose.yml         # PostgreSQL 16 + pgvector service definition
├── .env.example               # Environment configuration template
├── gamut.ps1 / gamut.sh       # Native Windows PowerShell and Ubuntu Bash launchers
├── alembic/                   # Alembic configuration and schema migrations
├── docker/                    # Dockerfiles for the 8 active scanners (+ retired frizbee)
├── src/gamut/                 # Backend application (ai, api, audit, db, harden, jobs, match, metrics, mutate, part_a, part_b, runs, scanners, validate, worker)
├── frontend/                  # React + TypeScript + Vite dashboard and Playwright E2E tests
├── scripts/                   # Lifecycle CLI (gamut_dev.py, setup_lib/) and experiment runners
├── tests/                     # Backend pytest unit and integration suite (isolated to gamut_test)
├── truth/                     # Capability matrix (capability.yaml) and rule mappings
├── data/                      # Bases, cases, cases_v2, corpus, audit, lab, probes, runs, schemas, seed, semgrep_rules
├── results/                   # Exported Part A/B metrics, validation, and provenance JSON artifacts
├── paper/                     # Research paper materials
├── docs/                      # Canonical user, architecture, methodology, API, and operations guides
└── reports/                   # Accepted Part A and Part B scientific reports
```

---

## 7. Documentation Index

- **Installation & Operations:** [`docs/SETUP_GUIDE.md`](docs/SETUP_GUIDE.md) · [`docs/ENVIRONMENT_VARIABLES.md`](docs/ENVIRONMENT_VARIABLES.md) · [`docs/DATABASE_SETUP.md`](docs/DATABASE_SETUP.md) · [`docs/SCANNER_SETUP.md`](docs/SCANNER_SETUP.md) · [`docs/TROUBLESHOOTING.md`](docs/TROUBLESHOOTING.md)
- **Architecture & APIs:** [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/API_GUIDE.md`](docs/API_GUIDE.md) · [`docs/INTERACTIVE_LAB.md`](docs/INTERACTIVE_LAB.md) · [`docs/AI_GUIDE.md`](docs/AI_GUIDE.md) · [`docs/SECURITY.md`](docs/SECURITY.md)
- **Science & Reproducibility:** [`docs/RESEARCH_METHODOLOGY.md`](docs/RESEARCH_METHODOLOGY.md) · [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md) · [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md) · [`docs/README.md`](docs/README.md)
- **Development & Contribution:** [`docs/DEVELOPMENT_WORKFLOW.md`](docs/DEVELOPMENT_WORKFLOW.md) · [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md)

---

## 8. Scientific Limitations, Contribution & Licensing

- **Key Limitations:** Part A ground-truth review was performed by a single reviewer with AI advisory checks (independent two-reviewer Cohen's kappa pending); Part B lacks exhaustive ground truth (reporting signal density and Jaccard overlap rather than recall/precision); AI outputs are strictly advisory; and clean-environment verification has not yet been executed on a pristine OS lacking pre-installed Docker/Node/Python/uv. See [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md).
- **Contributing:** See [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md) for test-database isolation (`gamut_test`), lockfile governance, and scientific evidence rules.
- **Licensing & Provenance:** Code is released under the [MIT License](LICENSE). Third-party scanners and corpus workflows retain their upstream licences as documented in [`scanners.lock`](scanners.lock) and [`docs/phase5_licensing_and_provenance.md`](docs/phase5_licensing_and_provenance.md). Upstream base dataset attribution: Fares et al. (SparKRew), *Systematic Comparison of GitHub Actions Workflow Security Scanners* (Zenodo `10.5281/zenodo.23129389`).
