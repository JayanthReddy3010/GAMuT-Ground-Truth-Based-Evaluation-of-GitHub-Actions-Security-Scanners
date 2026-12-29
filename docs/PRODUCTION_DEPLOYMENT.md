# GAMuT Production Deployment & Hardening Guide

> **Current Status:** GAMuT is prepared for containerized production deployment (`docker-compose.prod.yml`) but is **not yet deployed to a live public host**.

## 1. Production Architecture

`docker-compose.prod.yml` separates responsibilities across four services on an internal bridge network (`gamut_internal`):

1. **`frontend` (`docker/frontend.Dockerfile` + `docker/nginx/gamut.conf`):** Serves the compiled React/Vite SPA, adds security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), enforces `client_max_body_size 10m`, and reverse-proxies `/api/` to `api:8000`. Bind to `127.0.0.1:8080` behind a host TLS reverse proxy (Caddy/Nginx + Let's Encrypt) or configure TLS directly in `docker/nginx/gamut.conf`.
2. **`api` (`docker/backend.Dockerfile`):** Runs `uvicorn gamut.api.app:app` as non-root user `gamut` with `GAMUT_AUTO_WORKER=0` and **no Docker socket mount**.
3. **`worker` (`docker/backend.Dockerfile`):** Dedicated `gamut worker` service with isolated `/var/run/docker.sock` access for executing pinned `--network=none` scanner containers (`--cap-drop=ALL`, `--security-opt=no-new-privileges`, CPU/memory/PID/timeout bounds, and `scanners.lock` digest verification).
4. **`postgres` (`pgvector/pgvector:pg16`):** Persistent `gamut_pgdata` volume with **no public host port**.

## 2. Production Configuration & Secrets

1. Copy `.env.prod.example` to `.env` on the production host (`chmod 600 .env`) and set independent strong values for:
   - `GAMUT_ENV=production`
   - `GAMUT_API_TOKEN` (`>= 24` random chars; required at startup when `GAMUT_ENV=production`)
   - `GAMUT_CORS_ORIGINS` (explicit `https://...` origin(s), never `*`)
   - `GAMUT_WRITE_RATE_LIMIT_PER_MIN` (default `60` mutating requests/min per IP)
   - `POSTGRES_PASSWORD` and `GAMUT_APP_PASSWORD`
2. All `POST`/`PUT`/`PATCH`/`DELETE` `/api/*` endpoints require `Authorization: Bearer <GAMUT_API_TOKEN>` or `X-API-Key: <GAMUT_API_TOKEN>` in production, while read-only `GET` dashboard endpoints and `/api/v1/health` + `/api/v1/ready` remain accessible.

## 3. Database Initialization, Backup & Recovery

- `seed_database_if_empty()` restores `data/seed/gamut_seed.sql.gz` **only** when benchmark tables are empty; it never overwrites an existing persistent database.
- Always back up PostgreSQL before upgrades or resets:
  ```bash
  docker compose -f docker-compose.prod.yml exec -T postgres \
    pg_dump -U "${POSTGRES_USER:-gamut}" -d "${POSTGRES_DB:-gamut}" -Fc > gamut_backup_$(date +%F).dump
  ```
