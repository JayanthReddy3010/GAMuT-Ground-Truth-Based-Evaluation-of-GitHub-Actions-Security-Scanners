# GAMuT Security Boundaries & Safe Operations

**Purpose:** Documents GAMuT's implemented security controls, trust boundaries, and known limitations for local research execution.

---

## 1. Deployment Scope

GAMuT is designed for **local, single-host research execution** (`127.0.0.1:8000` backend, `127.0.0.1:5173` Vite UI, `127.0.0.1:5433` PostgreSQL). It does not bundle multi-tenant user authentication, TLS termination, or internet-facing hardening; do not expose it directly to untrusted networks without external reverse-proxy authentication and TLS.

---

## 2. Implemented Security Controls

- **Container Network & Capability Isolation (`src/gamut/scanners/docker_runner.py`):** Scanner containers run with `--network=none`, `--read-only`, dropped Linux capabilities (`--cap-drop=ALL`), `no-new-privileges`, and bounded memory/CPU/timeouts. Container isolation relies on the host Docker daemon (note: adding a user to the Linux `docker` group grants root-equivalent host privileges).
- **Database Role Separation (`src/gamut/db/engine.py`):** Runtime API and worker connections use the restricted `GAMUT_APP_USER` (`gamut_app`) role rather than the PostgreSQL superuser (`POSTGRES_USER`).
- **Upload Sandboxing (`src/gamut/api/uploads.py`, `src/gamut/validate/schema.py`):** Workflow uploads enforce `MAX_WORKFLOW_BYTES`, UTF-8 decoding, safe-YAML parsing (preventing arbitrary YAML object instantiation), and GitHub Actions schema checks before writing sanitized filenames to `data/uploads/`.
- **Secret Redaction (`src/gamut/runs/evidence.py`):** `redact_secrets()` redacts GitHub PATs (`gh[pousr]_*`, `github_pat_*`), AWS keys (`AKIA*`), and Slack tokens (`xox*-*`) to `[REDACTED_SECRET]` before persisting raw outputs in `data/runs/`. Synthetic fake tokens in `data/cases*/`, `data/probes/vuln_secrets.yml`, and `tests/` are intentional benchmark/test fixtures, not real credentials.
- **Process Ownership Verification (`scripts/setup_lib/services.py`):** `stop` verifies repository ownership (`Win32_Process.CommandLine` on Windows; repo PIDs/process groups on POSIX) before terminating processes, and `start` refuses to kill unrelated foreign processes occupying `:8000` or `:5173`.
- **AI Privacy & Evidence Boundaries (`src/gamut/ai/`):** AI tools are read-only against the closed Evidence API (no arbitrary SQL, shell, or DB writes). AI API keys are never logged or returned by `/api/v1/ai/status`.

---

## 3. Operational Warnings

- **Do not upload real secrets:** Even with redaction, never upload production credentials or private proprietary workflows.
- **Destructive reset:** `./gamut.sh reset --yes-destroy-data` / `.\gamut.ps1 reset --yes-destroy-data` permanently deletes the `gamut_pgdata` volume.
- **No absolute guarantees:** Container sandboxing, regex-based secret redaction, and AI prompt-injection/number validators reduce risk but do not guarantee complete protection against zero-day container escapes, novel secret formats, or LLM reasoning errors.
