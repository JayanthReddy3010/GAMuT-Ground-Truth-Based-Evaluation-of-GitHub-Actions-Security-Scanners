# GAMuT

GitHub Actions workflows are an important software supply-chain attack surface, and existing security scanners report potential weaknesses without providing verified ground truth for every real-world workflow. GAMuT is a benchmark and interactive platform designed to evaluate existing GitHub Actions security scanners using controlled, deliberately seeded weaknesses and clean control workflows, alongside a large real-world workflow corpus. Its planned scope comprises controlled ground-truth evaluation (Part A), real-world corpus scanning and comparison (Part B), and optional AI-assisted analysis of stored results (Part C); GAMuT is not a new security scanner, and live repository monitoring is outside the current build.

## Phase 0 Setup (Database & Python Foundation)

### Prerequisites
- Python 3.13.18 managed via `uv`
- Docker + Docker Compose (`gamut-postgres` running PostgreSQL 16 on `127.0.0.1:5433`)
- `.env` containing `POSTGRES_PASSWORD` (mode `600`, Git-ignored)

### Commands
```bash
# 1. Start PostgreSQL 16 container (if not already running)
docker compose up -d

# 2. Install Python dependencies into .venv
uv sync --python 3.13.18

# 3. Verify database connectivity
uv run gamut db-ping

# 4. Apply Alembic migrations
uv run alembic upgrade head

# 5. Run PostgreSQL 16 integration tests and linter
uv run pytest -v
uv run ruff check src tests
```

See [docs/open_items.md](docs/open_items.md) for Section 20 items deferred to Phases 1–10.
