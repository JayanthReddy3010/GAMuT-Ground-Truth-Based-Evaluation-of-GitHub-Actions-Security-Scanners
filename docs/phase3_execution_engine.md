# GAMuT Phase 3 — Scanner Execution Engine

Phase 3 connects Phase 2's validated workflow variants to the eight frozen Docker scanners via a PostgreSQL-backed job queue, isolated background worker, SHA-256 raw evidence store, 7-state status classifier, and 8-scanner finding normaliser.

## Architecture

1. **Scanner Registry & Lockfile (`src/gamut/scanners/registry.py`)**
   - Loads pinned versions, image digests, input shapes, and config hashes from `scanners.lock`.
   - Loads frozen human-approved rule mappings from `truth/rule_mappings/*.yaml` (preserving `poutine` unconfirmed catalogue candidates as unmapped `None`).
   - Registers scanners in PostgreSQL via `sync_scanners_to_db(session)`.

2. **Input Workspaces & Isolated Docker Execution (`workspace.py`, `docker_runner.py`, `adapters.py`)**
   - `prepare_workspace()` creates ephemeral read-only file or deterministic `git init` repository layouts (`.github/workflows/...`) and cleans them up after execution.
   - `run_docker_scanner()` verifies `docker image inspect --format '{{.Id}}'` against `scanners.lock`, enforces `--network=none`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--cpus`, `--memory`, `--pids-limit`, read-only input mounts, and hard timeouts.
   - `semgrep` verifies its vendored ruleset SHA-256 manifest before execution.

3. **Raw Evidence Storage (`src/gamut/runs/evidence.py`)**
   - Stores redacted `stdout.txt`, `stderr.txt`, `result.json`, and `metadata.json` under `data/runs/<raw_output_hash>/`.
   - `verify_evidence_hash()` validates integrity against the recorded SHA-256.

4. **Status Classification & Normalisation (`status.py`, `normalise.py`)**
   - `classify_scanner_status()` implements all 7 §6.7 statuses (`completed_with_findings`, `completed_zero_findings`, `unsupported`, `skipped`, `failed`, `timed_out`, `incomplete`) using Phase 1 probe exit-code/output rules.
   - `normalise_scanner_output()` parses native JSON from all 8 scanners into the §6.8 common finding schema without fabricating missing line numbers or mapping unapproved rules.

5. **PostgreSQL Job Queue & Worker (`src/gamut/jobs/queue.py`, `src/gamut/worker/runner.py`)**
   - Uses `SELECT ... FOR UPDATE SKIP LOCKED` for atomic job claiming, retries only retryable infrastructure/timeout errors (never scanner findings), and recovers stale jobs/expired execution leases via `gamut_retry_execution`.
   - Uses Phase 0 `SECURITY DEFINER` functions (`gamut_claim_execution`, `gamut_complete_execution`, `gamut_retry_execution`) under the `gamut_app` runtime role.

6. **API & CLI (`src/gamut/api/experiments.py`, `src/gamut/cli.py`)**
   - API: `POST /api/v1/experiments` (202, idempotent on `manifest_hash`), `GET /api/v1/experiments/{id}`, `/progress`, `/results`, `GET /api/v1/scanners`, `GET /api/v1/jobs`.
   - CLI: `gamut sync-scanners`, `gamut enqueue`, `gamut worker [--once]`, `gamut jobs`, `gamut executions`, `gamut evidence <sha256>`.

## Known Limitations

- All seven §6.7 execution statuses (`completed_with_findings`, `completed_zero_findings`, `unsupported`, `skipped`, `failed`, `timed_out`, `incomplete`) are preserved distinctly in both `data/runs/<sha256>/metadata.json` and PostgreSQL `execution.status` (via additive Alembic migration `85070695e5ac`).
- Phase 3 ends at normalised findings; ground-truth matching and recall/CI metrics belong to Phase 4.
