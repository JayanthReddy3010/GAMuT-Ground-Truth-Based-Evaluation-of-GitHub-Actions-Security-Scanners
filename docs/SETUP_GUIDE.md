# GAMuT Setup & Operations Guide

**Audience:** Users and researchers installing, starting, verifying, or stopping GAMuT locally.
**Scope:** Native Windows PowerShell (`gamut.ps1`) and native Ubuntu Bash (`gamut.sh`) lifecycles backed by `scripts/gamut_dev.py` and `scripts/setup_lib/`.

---

## 1. Platform & Hardware Requirements

- **Supported CPU Architecture:** `x86_64` / `amd64` only. `ARM64` is currently unsupported because pinned scanner images in `scanners.lock` target `linux/amd64`.
- **Supported Operating Systems:**
  - **Windows (`x64`):** Native PowerShell (`5.1+`) on an NTFS filesystem with **Docker Desktop** running in **Linux containers** mode. Does **not** require manually opening Ubuntu or operating WSL2.
  - **Ubuntu (`x86_64`):** Native Bash on Ubuntu (or WSL2 Ubuntu on a Linux filesystem such as `~/gamut`; avoid `/mnt/c` paths inside WSL2 because Docker bind-mounts and `npm ci` degrade across DrvFs).
- **Network Access:** First-time setup requires internet access to download missing runtimes, Python packages (`uv.lock`), frontend packages (`frontend/package-lock.json`), PostgreSQL container image (`pgvector/pgvector:pg16`), scanner base layers/binaries, and pinned Semgrep rules. Once provisioned, scanner execution runs offline (`--network=none`).

---

## 2. Runtime Compatibility & Automatic Provisioning

| Dependency | Requirement | Ubuntu (`./gamut.sh`) | Windows (`.\gamut.ps1`) |
|---|---|---|---|
| **Python** | `>=3.13,<3.14` (`pyproject.toml`) | `uv python install 3.13` (tested `3.13.18`) | `winget` `Python.Python.3.13` (tested `3.13.2`) |
| **uv** | `uv.lock` v1 | Official `https://astral.sh/uv/install.sh` (tested `0.13.13`) | `winget` `astral-sh.uv` or `pip install --user uv` (tested `0.11.25`) |
| **Node.js** | Major `>= 20` (`package-lock.json` v3) | NodeSource `22.x` LTS via `sudo` apt (tested `v22.22.1`) | `winget` `OpenJS.NodeJS.LTS` (tested `v24.18.0`) |
| **npm** | Bundled with Node (`>= 7`) | Bundled (tested `9.2.0`) | Bundled (tested `11.16.0`) |
| **Docker & Compose** | Linux containers + `docker compose` v2 | `docker.io docker-compose-v2` (or Docker CE official apt repo fallback) via `sudo` | `Docker.DockerDesktop` via `winget` if elevated; otherwise instructs user |
| **PostgreSQL** | `pgvector/pgvector:pg16` | Started via `docker compose up -d` (`127.0.0.1:5433`) | Started via `docker compose up -d` (`127.0.0.1:5433`) |

> **Verification Boundary Note:** Clean-clone bootstrap, isolated database restoration, and runtime execution have been verified on both Ubuntu and native Windows where host prerequisites (Python, `uv`, Node.js, Docker) were already present. Pristine-OS installation from a machine completely lacking Docker, Python, `uv`, and Node.js has not yet been executed in a bare VM.

---

## 3. Windows (Native PowerShell)

Run commands from the repository root in an ordinary Windows PowerShell window (never from a `\\wsl$` UNC path):

```powershell
# 1. Inspect prerequisites without modifying state
.\gamut.ps1 doctor

# 2. First-time setup (13 phases: deps, .env, PostgreSQL, migrations, seed, 8 scanners, Semgrep rules)
.\gamut.ps1 setup

# 3. Start backend (:8000, embedded worker) and frontend (:5173)
.\gamut.ps1 start

# 4. Check service, worker, and scanner status
.\gamut.ps1 status

# 5. Verify all 8 scanner images and Semgrep rules
.\gamut.ps1 verify-scanners

# 6. Stop GAMuT-owned backend and frontend processes (preserves PostgreSQL container & data)
.\gamut.ps1 stop
```

### Windows-Specific Behavior
- **Administrator & Reboot Requirements:** Installing `Docker.DockerDesktop` via `winget` requires an elevated (Administrator) PowerShell session and may require enabling WSL2/Hyper-V virtualization and rebooting. If Docker Desktop is not running or is set to Windows containers, `.\gamut.ps1` records `.gamut_run/setup_state.json` and exits with actionable instructions so you can switch Docker Desktop to Linux containers and re-run `.\gamut.ps1 setup`.
- **Safe Process Ownership:** `.\gamut.ps1 stop` verifies `Win32_Process.CommandLine` ownership up to 5 process-tree levels (covering `cmd.exe -> npm.cmd -> node/vite.js`) before terminating GAMuT-owned PIDs via `taskkill /PID <pid> /T /F`. Foreign or ambiguous PIDs are never terminated.

---

## 4. Ubuntu / Linux (Native Bash)

```bash
# 1. Inspect prerequisites without modifying state
./gamut.sh doctor

# 2. First-time setup (prompts for sudo only if apt packages or Docker Engine are missing)
./gamut.sh setup

# 3. Start backend (:8000, embedded worker) and frontend (:5173)
./gamut.sh start

# 4. Check service, worker, and scanner status
./gamut.sh status

# 5. Verify all 8 scanner images and Semgrep rules
./gamut.sh verify-scanners

# 6. Stop GAMuT-owned backend and frontend processes (preserves PostgreSQL container & data)
./gamut.sh stop
```

### Ubuntu-Specific Behavior
- **Docker Service & Group Membership:** If `docker` is missing, `./gamut.sh` installs `docker.io docker-compose-v2` (falling back to Docker's official GPG-signed apt repository if unavailable), preserves existing Docker Engine installs when only Compose v2 is missing, runs `sudo systemctl enable --now docker`, and adds `$USER` to the `docker` group if daemon access is denied (disclosing that `docker` group membership grants root-equivalent container access and instructing you to log out/back in or run `newgrp docker` before resuming `./gamut.sh setup`).
- **Port & Stale Process Handling:** Before starting services, `scripts/setup_lib/services.py` checks `127.0.0.1:8000` (`/api/v1/health`) and `127.0.0.1:5173`. Unrelated foreign processes occupying `:8000` or `:5173` cause startup to abort safely without killing them. Stale GAMuT-owned backend processes (commit or `source_fingerprint` mismatch, or dead embedded worker) are restarted automatically.

---

## 5. Lifecycle Commands & Verified Flags

All commands and flags are parsed by `scripts/gamut_dev.py`:

| Command | Supported Flags | Behavior |
|---|---|---|
| `doctor` | *(none)* | Read-only check of platform/arch, Python 3.13, `uv`, Node.js `>=20`, `npm`, Docker (Linux containers), Docker Compose v2, and `.env`. |
| `setup` | `--skip-scanners`, `--rebuild-scanners` | Runs the 13-phase idempotent setup (`ensure_env_file`, `uv sync --python 3.13`, `npm ci`, `docker compose up -d`, `alembic upgrade head`, `sync-scanners`, canonical seed restore if empty, 8-scanner verification, AI config check). |
| `start` | `--skip-scanners` | Runs `setup` if needed, then starts FastAPI (`127.0.0.1:8000`, `GAMUT_AUTO_WORKER=1`) and Vite (`127.0.0.1:5173`). Repeated `start` reuses healthy existing processes. |
| `status` | *(none)* | Reports Backend (`:8000`), embedded Worker, Frontend (`:5173`), and 8-scanner verification status. |
| `verify-scanners` | *(none)* | Verifies all 8 scanner Docker image identities against `scanners.lock` and checks Semgrep rule integrity. |
| `stop` | `--with-db` | Stops GAMuT-owned frontend and backend/worker processes. With `--with-db`, also runs `docker compose stop` on `gamut-postgres` (preserving the `gamut_pgdata` volume). |
| `reset` | `--yes-destroy-data`, `--force` | **DESTRUCTIVE:** Stops services and runs `docker compose down -v`, permanently deleting the local `gamut_pgdata` PostgreSQL volume. Requires `--yes-destroy-data` and interactive `'RESET'` confirmation unless `--force` is also passed. |

> **Warning:** Never run `reset` against a database containing research or Lab results you wish to keep.

---

## 6. Related Documentation

- [Environment Variables](ENVIRONMENT_VARIABLES.md)
- [Database Setup](DATABASE_SETUP.md)
- [Scanner Setup](SCANNER_SETUP.md)
- [Troubleshooting](TROUBLESHOOTING.md)
