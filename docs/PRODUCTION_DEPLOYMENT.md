# GAMuT Production Deployment & Hardening Guide

> **Current Status:** GAMuT's production Compose stack (`docker-compose.prod.yml`) has been locally validated end-to-end, but is **not yet deployed to a live public host**.

## 1. Production Architecture

`docker-compose.prod.yml` separates responsibilities across five services on an internal bridge network (`gamut_internal`):

1. **`postgres` (`pgvector/pgvector:pg16`):** Persistent `gamut_pgdata` volume with **no public host port**.
2. **`db-init` (`docker/backend.Dockerfile` -> `scripts/prod_db_init.py`):** One-shot initializer that runs `alembic upgrade head`, creates/updates restricted role `gamut_app`, restores `data/seed/gamut_seed.sql.gz` **only if benchmark tables are empty**, and runs `gamut sync-scanners`.
3. **`api` (`docker/backend.Dockerfile`):** Runs `uvicorn gamut.api.app:app` (`GAMUT_API_WORKERS=2`, `--proxy-headers`) as non-root user `gamut` with `GAMUT_AUTO_WORKER=0`, `GAMUT_TRUST_PROXY_HEADERS=1`, writable `gamut_uploads:/app/data/uploads`, read-only `./data:/app/data:ro`, and **no Docker socket mount**.
4. **`worker` (`docker/backend.Dockerfile`):** Dedicated `gamut worker` service with isolated `/var/run/docker.sock`, `/tmp/gamut_worker_tmp:/tmp/gamut_worker_tmp` (`TMPDIR=/tmp/gamut_worker_tmp`), writable `gamut_runs`, and read-only `gamut_uploads` + `data/semgrep_rules`.
5. **`frontend` (`docker/frontend.Dockerfile` + `docker/nginx/gamut.conf`):** Serves the compiled React/Vite SPA, adds security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), enforces `client_max_body_size 10m`, and reverse-proxies `/api/` to `api:8000`.

## 2. Production Startup & Environment Variables

1. Copy `.env.prod.example` to `.env` on the host (`chmod 600 .env`) and set independent strong values:
   - `GAMUT_ENV=production`
   - `GAMUT_API_TOKEN` (`>= 24` random chars; required at startup when `GAMUT_ENV=production`)
   - `GAMUT_CORS_ORIGINS` (explicit `https://...` origin(s), never `*`)
   - `GAMUT_WRITE_RATE_LIMIT_PER_MIN` (default `60` mutating requests/min per IP)
   - `POSTGRES_PASSWORD` and `GAMUT_APP_PASSWORD`
2. Build scanner images (`./gamut.sh setup` or `scripts/gamut_dev.py setup-scanners`), then start the production stack:
   ```bash
   docker compose --env-file .env -f docker-compose.prod.yml up -d --build
   ```

## 3. Measured Resource Footprint & Hosting Requirements

- **Measured Image Sizes:** `backend` (`api`/`worker`/`db-init`) `805 MB`, `frontend` `74.2 MB`, `pgvector/pgvector:pg16` `679 MB`, 8 active scanner images `~2.60 GB` total.
- **Measured Idle Stack RAM:** `~273 MiB` (`api` `91.2 MiB`, `worker` `59.5 MiB`, `frontend` `18.1 MiB`, `postgres` `104.3 MiB`).
- **Minimum / Recommended VPS (`linux/amd64` required):** Minimum `2 vCPU / 4 GB RAM / 25 GB SSD`; Recommended `4 vCPU / 8 GB RAM / 40+ GB SSD` for concurrent `1g`-bounded scanner containers.

## 4. Scanner Worker Security Limitations

- Individual scanner containers run with `--network=none`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, CPU/memory/PID/timeout bounds, and `scanners.lock` digest verification.
- **Host Docker Socket Boundary:** Mounting `/var/run/docker.sock` into `worker` means a compromise of the `worker` process itself yields root-equivalent control over the host Docker daemon. For untrusted public multi-tenant uploads, deploy `worker` on a dedicated isolated scanner VM or rootless Docker daemon.

## 5. Firewall, TLS, Backup & Rollback

- **Firewall & SSH:** Allow only `22/tcp` (key-only SSH, `PasswordAuthentication no`), `80/tcp`, and `443/tcp` via `ufw`; never expose `5432`, `5433`, `8000`, or the Docker daemon. Terminate TLS at a host reverse proxy (see `docker/Caddyfile.example` for automatic Let's Encrypt HTTPS forwarding to `127.0.0.1:8080`).
- **Backup & Restore:** Run `./scripts/prod_backup.sh ./backups` before upgrades or resets (creates timestamped `pg_dump -Fc` + `.sha256`).
- **Rollback:** Check out the previous verified Git commit (`git checkout <prev_sha>`), run `docker compose --env-file .env -f docker-compose.prod.yml up -d --build`, and restore the pre-upgrade `pg_dump` archive if schema migrations were applied.
