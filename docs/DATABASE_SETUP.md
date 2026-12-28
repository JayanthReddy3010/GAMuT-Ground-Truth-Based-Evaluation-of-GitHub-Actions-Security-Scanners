# PostgreSQL Database Setup

GAMuT uses **PostgreSQL 16** with **`pgvector`** (`pgvector/pgvector:pg16` in `docker-compose.yml`, mapped to `127.0.0.1:5433`) so it does not conflict with any host PostgreSQL service on port `5432`. `pgvector` is required by Stage D semantic retrieval (`public.ai_retrieval_chunk.embedding`).

> **Important:** Do not stop, remove, or modify any host PostgreSQL service on port `5432`. Always target `127.0.0.1:5433`.

## 1. Start PostgreSQL and Check Health

```bash
docker compose up -d
docker ps --filter name=gamut-postgres
docker exec gamut-postgres pg_isready -U gamut -d gamut
```

## 2. Create `gamut` and `gamut_test` Databases

`docker-compose.yml` creates the `gamut` database automatically on first initialization. Create `gamut_test` for isolated integration tests:

```bash
docker exec -i gamut-postgres psql -U gamut -d gamut -c "CREATE DATABASE gamut_test;"
```

## 3. Connect and Verify

```bash
docker exec -it gamut-postgres psql -U gamut -d gamut
```

Verify application connectivity from Python:

```bash
.venv/bin/gamut db-ping
```

## 4. Apply and Verify Alembic Migrations

```bash
.venv/bin/alembic upgrade head
.venv/bin/alembic current
```

Current expected head revision: `a7b8c9d0e1f2` (adds `CREATE EXTENSION IF NOT EXISTS vector`, `public.ai_retrieval_chunk` with generated `search_tsv`, GIN index `ix_ai_retrieval_chunk_tsv`, `embedding vector`, and `gamut_app` grants on top of `f1a2b3c4d5e6`).

Verify `pgvector`, the retrieval table, and the GIN index:

```bash
docker exec -i gamut-postgres psql -U gamut -d gamut -Atc "SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';"
docker exec -i gamut-postgres psql -U gamut -d gamut -c "\d+ public.ai_retrieval_chunk"
```

### Existing-Volume Compatibility (`postgres:16` $\rightarrow$ `pgvector/pgvector:pg16`)

If you already have an existing `gamut_pgdata` volume created under `postgres:16`, **do not delete `gamut_pgdata` or run `docker compose down -v`** to enable `pgvector`. Both images use PostgreSQL 16 and share the same data-directory format. Recreate only the stateless container and apply the migration:

```bash
docker stop gamut-postgres && docker rm gamut-postgres
docker compose up -d
.venv/bin/alembic upgrade head
```

For a **fresh bootstrap** on an empty volume, `docker compose up -d` followed by `.venv/bin/alembic upgrade head` creates the `vector` extension and all tables automatically.

## 5. Stop PostgreSQL Safely

```bash
docker compose stop
```

*(Avoid `docker compose down -v`, which deletes the named `gamut_pgdata` volume.)*

## 6. Troubleshooting Connection Errors

- **`connection refused` on `127.0.0.1:5433`:** Ensure Docker Desktop is running and `docker compose up -d` succeeded.
- **`password authentication failed for user "gamut_app"`:** Ensure `GAMUT_APP_PASSWORD` in `.env` matches the `gamut_app` role password in PostgreSQL, or leave `GAMUT_APP_PASSWORD` aligned with your local role setup.
- **`POSTGRES_PASSWORD must be set in environment or .env`:** Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD`.
