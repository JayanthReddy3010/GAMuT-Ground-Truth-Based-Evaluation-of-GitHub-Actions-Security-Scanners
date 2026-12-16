# PostgreSQL Database Setup

GAMuT uses **PostgreSQL 16** running in Docker (`gamut-postgres`, mapped to `127.0.0.1:5433`) so it does not conflict with any host PostgreSQL service on port `5432`.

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

Current expected head revision: `f1a2b3c4d5e6` (merging Part B `b2e4c19a7f01`, Phase 8 `c3f9a12d4e80` $\rightarrow$ `d4a1b2c3e5f6`, and AI advisory `e5f6a7b8c9d0`).

## 5. Stop PostgreSQL Safely

```bash
docker compose stop
```

*(Avoid `docker compose down -v`, which deletes the named `gamut_pgdata` volume.)*

## 6. Troubleshooting Connection Errors

- **`connection refused` on `127.0.0.1:5433`:** Ensure Docker Desktop is running and `docker compose up -d` succeeded.
- **`password authentication failed for user "gamut_app"`:** Ensure `GAMUT_APP_PASSWORD` in `.env` matches the `gamut_app` role password in PostgreSQL, or leave `GAMUT_APP_PASSWORD` aligned with your local role setup.
- **`POSTGRES_PASSWORD must be set in environment or .env`:** Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD`.
