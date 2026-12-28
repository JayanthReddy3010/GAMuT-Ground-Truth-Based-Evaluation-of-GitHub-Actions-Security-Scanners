# GAMuT Troubleshooting Guide

**Purpose:** Safe diagnostics and resolutions for common setup, runtime, database, scanner, and AI issues.

> **Safety Rule:** Never run `docker system prune -a`, `docker volume prune`, or `reset --yes-destroy-data` unless you intentionally want to delete local database volumes or cached images.

---

## 1. Prerequisites & Platform Issues

### Missing Python / `uv` / Unsupported Node.js (`< 20`) / Missing `npm`
- **SYMPTOM:** `doctor` reports `[FAIL]` for `python`, `uv`, `node`, or `npm`.
- **LIKELY_CAUSE:** Required runtime missing or Node.js major `< 20`.
- **SAFE_DIAGNOSTIC:** `./gamut.sh doctor` (Ubuntu) or `.\gamut.ps1 doctor` (Windows).
- **SAFE_RESOLUTION:** Re-run `./gamut.sh setup` or `.\gamut.ps1 setup` to auto-provision Python `3.13`, `uv`, and Node.js LTS (`>= 20`), or install manually and re-run `doctor`.
- **WHEN_TO_ESCALATE:** Architecture is `ARM64` (unsupported by `linux/amd64` scanner images).

### Docker Unavailable / Docker Desktop Not Running / Windows Container Mode
- **SYMPTOM:** `doctor` or `setup` reports Docker daemon unavailable or non-Linux container mode.
- **LIKELY_CAUSE:** Docker Desktop is stopped or set to Windows containers; on Ubuntu, `docker` service is stopped or `$USER` is not in the `docker` group.
- **SAFE_DIAGNOSTIC:** `docker info --format "{{.ServerVersion}} ({{.OSType}})"`
- **SAFE_RESOLUTION:**
  - **Windows:** Start Docker Desktop, switch to **Linux containers**, wait for ready, then resume `.\gamut.ps1 setup`. If installing Docker Desktop via `winget`, run PowerShell as Administrator and reboot if prompted.
  - **Ubuntu:** Run `sudo systemctl enable --now docker`; if added to the `docker` group, log out and back in (or run `newgrp docker`) and resume `./gamut.sh setup`.
- **WHEN_TO_ESCALATE:** Hardware virtualization (BIOS/UEFI or WSL2) is disabled on the host.

---

## 2. Ports, Processes & Worker Issues

### Port Conflict (`:8000`, `:5173`, `:5433`) / Foreign Process Occupying Port
- **SYMPTOM:** `start` aborts with `"Port 8000 is already in use by an unrelated or non-repo process"` or PostgreSQL fails to bind `:5433`.
- **LIKELY_CAUSE:** Another application or another repository checkout is listening on `:8000`, `:5173`, or `:5433`.
- **SAFE_DIAGNOSTIC:**
  - Ubuntu: `ss -ltnp | grep -E '8000|5173|5433'`
  - Windows: `Get-NetTCPConnection -LocalPort 8000,5173,5433 -State Listen`
- **SAFE_RESOLUTION:** Stop the other service cleanly using its own stop command; GAMuT intentionally refuses to kill foreign processes.
- **WHEN_TO_ESCALATE:** Port conflicts persist after stopping known services.

### Stale Backend Process / Runtime Fingerprint Mismatch / Worker Unavailable
- **SYMPTOM:** `status` reports `STALE (...)` or `Worker (in-API) : DOWN` while `:8000` is up.
- **LIKELY_CAUSE:** Source code or `scanners.lock` changed while an older backend was running, or `GAMUT_AUTO_WORKER=0` is set in `.env`.
- **SAFE_DIAGNOSTIC:** `curl -sS http://127.0.0.1:8000/api/v1/health` and inspect `.gamut_run/backend.log`.
- **SAFE_RESOLUTION:** Run `./gamut.sh start` / `.\gamut.ps1 start` (automatically restarts stale repo-owned backends) or `./gamut.sh stop && ./gamut.sh start`.
- **WHEN_TO_ESCALATE:** Worker logs repeated DB errors in `.gamut_run/backend.log`.

---

## 3. Database, Seed & Migrations

### PostgreSQL Unavailable / Seed Restoration or Migration Failure
- **SYMPTOM:** `db-ping`, `alembic upgrade head`, or `seed_database_if_empty` fails.
- **LIKELY_CAUSE:** `gamut-postgres` container is stopped, `.env` `POSTGRES_PASSWORD` mismatches an existing `gamut_pgdata` volume, or partial tables exist.
- **SAFE_DIAGNOSTIC:** `docker ps -a --filter name=gamut-postgres` and `docker logs --tail 50 gamut-postgres`.
- **SAFE_RESOLUTION:** Ensure `POSTGRES_PASSWORD` in `.env` matches the initialized volume; verify `gzip -t data/seed/gamut_seed.sql.gz`. Only if starting fresh with no data to keep, back up first and run `reset --yes-destroy-data`.
- **WHEN_TO_ESCALATE:** Persistent corruption or schema mismatch in `alembic_version`.

---

## 4. Scanners, Frontend & Uploads

### Scanner Image Missing/Mismatch or Semgrep Rule Failure
- **SYMPTOM:** `verify-scanners` reports missing image, digest mismatch, or Semgrep rule verification failure.
- **LIKELY_CAUSE:** Interrupted initial build or offline network during first Semgrep rule download.
- **SAFE_DIAGNOSTIC:** `./gamut.sh verify-scanners` / `.\gamut.ps1 verify-scanners`.
- **SAFE_RESOLUTION:** Ensure internet access and run `./gamut.sh setup --rebuild-scanners` / `.\gamut.ps1 setup --rebuild-scanners`.
- **WHEN_TO_ESCALATE:** Upstream release URL or Docker build fails repeatedly.

### Invalid Uploaded Workflow (`400` / `422`) or `zizmor` BOM Failure
- **SYMPTOM:** `POST /api/v1/uploads` returns `400 yaml_parse_error` / `422`, or `zizmor` fails on a PowerShell-generated file.
- **LIKELY_CAUSE:** Malformed YAML, missing `on:`/`jobs:` schema keys, or UTF-8 BOM (`\xef\xbb\xbf`) added by Windows PowerShell 5.1 `Set-Content -Encoding UTF8`.
- **SAFE_DIAGNOSTIC:** Inspect the returned JSON `details.errors` or execution `error` field.
- **SAFE_RESOLUTION:** Fix YAML syntax/schema or save as BOM-free UTF-8.
- **WHEN_TO_ESCALATE:** Valid GitHub Actions workflow consistently fails schema validation.

### Frontend Build Failure
- **SYMPTOM:** `npm run build` or `tsc --noEmit` fails.
- **LIKELY_CAUSE:** Stale `frontend/node_modules` or Node.js `< 20`.
- **SAFE_DIAGNOSTIC:** `node --version` and `cd frontend && npm ci && npx tsc --noEmit`.
- **SAFE_RESOLUTION:** Synchronize with `cd frontend && npm ci` under Node.js `>= 20`.
- **WHEN_TO_ESCALATE:** TypeScript error persists on clean `npm ci`.

---

## 5. AI Configuration & Provider Errors

- **SYMPTOM:** `/api/v1/ai/status` shows `configured: false` or AI chat returns fallback/error.
- **LIKELY_CAUSE:** `GAMUT_AI_PROVIDER` is unset (normal unconfigured mode), local Ollama is not running, or hosted API key/network failed.
- **SAFE_DIAGNOSTIC:** `curl -sS http://127.0.0.1:8000/api/v1/ai/status` (never prints secrets).
- **SAFE_RESOLUTION:** Leave `GAMUT_AI_PROVIDER` empty for deterministic non-AI operation, or verify Ollama (`127.0.0.1:11434`) / `GAMUT_AI_API_KEY` in `.env` and restart.
- **WHEN_TO_ESCALATE:** Provider errors affect non-AI routes (which should never happen; report as a bug).
