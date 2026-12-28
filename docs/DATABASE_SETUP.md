# GAMuT Database Setup & Canonical Seed

**Purpose:** Documents PostgreSQL 16 (`pgvector/pgvector:pg16`), role separation, Alembic migrations, canonical seed restoration, idempotency, and test-database isolation.

---

## 1. PostgreSQL Service & Role Separation

- **Container (`docker-compose.yml`):** `pgvector/pgvector:pg16` (`container_name: gamut-postgres`), bound to `127.0.0.1:5433` with persistent volume `gamut_pgdata`.
- **Two-Role Security Model (`src/gamut/config.py`, `src/gamut/db/engine.py`):**
  - `POSTGRES_USER` (default `gamut`): Admin/migration role used by `alembic upgrade head` and `scripts/setup_lib/services.py` (`initialize_database`).
  - `GAMUT_APP_USER` (default `gamut_app`): Non-superuser runtime role used by FastAPI and `WorkerManager`.

---

## 2. Schema Migrations & Canonical Seed Checkpoint

- **Alembic Head Revision:** `b8c9d0e1f2a3` (`stage_e_ai_upload_sessions`).
- **Canonical Seed Archive:** [`data/seed/gamut_seed.sql.gz`](../data/seed/gamut_seed.sql.gz) (`SHA-256: 697b817712ca472d94024c1204edac0e091b3f5fad49b8244481d15c48962725`).
- **Restoration & Idempotency (`scripts/setup_lib/services.py`):**
  - `seed_database_if_empty()` inspects `public.workflow` first. If `workflow` already contains rows, restoration is skipped (`return False`) so repeat `./gamut.sh setup` or `.\gamut.ps1 setup` runs never overwrite or duplicate data.
  - On a blank database (`0` rows), setup runs `alembic upgrade head`, syncs the `8` scanners from `scanners.lock`, and streams `gamut_seed.sql.gz` into PostgreSQL.

### Canonical Restored-Seed Counts (Verified in R5)

| Table | Restored Count | Purpose |
|---|---:|---|
| `experiment` | `24` | Benchmark, corpus, and baseline interactive manifests (`source IN ('benchmark', 'interactive', 'upload')`) |
| `workflow` | `711` | Base and corpus workflows |
| `variant` | `1,902` | Hardened, mutant, twin, original, and baseline lab variants |
| `case` | `315` | Ground-truth mutation cases |
| `execution` | `16,136` | Scanner execution records (`raw_output_hash` / `batch_raw_output_hash`) |
| `finding` | `25,563` | Normalized scanner findings (`(execution_id, scanner_id)` FK) |
| `match` | `9,284` | Part A 3-way differential outcomes (NOT raw scanner output) |
| `scanner` | `8` | Active pinned scanners |
| `finding_sample_item` | `180` | Stratified Part B advisory sample |
| `ai_advisory_assessment` | `180` | Part B advisory assessments |

> **Note:** Running new Interactive Lab or upload experiments increases `experiment`, `workflow`, `variant`, `execution`, and `finding` counts locally without modifying Part A `match` evaluations.

---

## 3. Test Database Isolation (`gamut_test`)

Integration tests in `tests/conftest.py` explicitly target `POSTGRES_DB=gamut_test` and `GAMUT_APP_USER=gamut_app_test` (with a fail-closed guard refusing to truncate any non-test database). Never run `pytest` against the production/development `gamut` database.

---

## 4. Safe Shutdown vs. Destructive Reset

- **Preserve Data:** `./gamut.sh stop --with-db` (or `.\gamut.ps1 stop --with-db`) stops `gamut-postgres` while preserving `gamut_pgdata`.
- **Backup Before Changes:** `docker exec gamut-postgres pg_dump -U gamut -d gamut | gzip > gamut_backup.sql.gz`
- **Destructive Reset:** `./gamut.sh reset --yes-destroy-data` (or `.\gamut.ps1 reset --yes-destroy-data`) runs `docker compose down -v` and **permanently deletes** `gamut_pgdata`. Do not run this if you have local experiments or custom data you want to retain.
