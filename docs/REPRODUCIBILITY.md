# GAMuT — Reproducibility Guide

**Repository:** `/home/gjaya/gamut`
**Date:** 2026-12-15

---

## 1. Environment & Dependencies

- **OS:** Linux / WSL2 Ubuntu (verified on Ubuntu 26.04 under Windows 11)
- **Python:** `3.13.18` in `.venv/` (`pyproject.toml`, `uv.lock`)
- **Node.js / npm:** `v22.22.1` / `9.2.0` (`frontend/package.json`, `frontend/package-lock.json`)
- **Database:** PostgreSQL 16 in Docker (`docker-compose.yml`, container `gamut-postgres` on `127.0.0.1:5433`)
- **Scanners:** 8 pinned Docker images (`scanners.lock`), vendored Semgrep rules (`data/semgrep_rules/`), capability matrix (`truth/capability.yaml`), rule mappings (`truth/mappings/*.yaml`)

---

## 2. Setup, Configuration & Database Selection

1. Copy `.env.example` to `.env` (`chmod 600 .env`) and set `POSTGRES_PASSWORD` and `GAMUT_APP_PASSWORD` (never commit `.env`). Optional AI: set `GAMUT_AI_PROVIDER`, `GAMUT_AI_MODEL`, `GAMUT_AI_API_KEY`.
2. Start PostgreSQL:
   ```bash
   docker compose up -d
   docker exec gamut-postgres pg_isready -U gamut -d gamut
   ```
3. **Database Isolation Safety:**
   - **Production/benchmark DB:** `gamut` (live Alembic revision `e5f6a7b8c9d0` — `b2e4c19a7f01` + isolated Step 5 `ai_advisory_assessment` table; Phase 8 migrations `c3f9a12d4e80`/`d4a1b2c3e5f6` intentionally unapplied).
   - **Test DB:** `gamut_test` (Alembic `head` = `f1a2b3c4d5e6` mergepoint). `tests/conftest.py` enforces `POSTGRES_DB=gamut_test`, `GAMUT_APP_USER=gamut_app_test`, and refuses `TRUNCATE` unless `current_database() == 'gamut_test'`.

---

## 3. Verified Commands & Expected Outputs

| Check | Verified Command | Observed Output |
| --- | --- | --- |
| DB connectivity | `.venv/bin/gamut db-ping` | `Connected: PostgreSQL 16...` |
| Non-Docker full pytest (`gamut_test`) | `.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k 'not docker' -q` | `157 passed, 2 deselected` (last full run after worker fix) |
| Part B + Step 3/5 + GAP-02 + Gemini pytest (`gamut_test`) | `.venv/bin/pytest tests/test_phase5_part_b.py tests/test_part_b_expansion_prep.py tests/test_part_b_step3_import.py tests/test_gap02_licence_verification.py tests/test_step5_ai_advisory_storage_and_sampling.py tests/test_gemini_provider.py -q` | `29 passed, 2 warnings in 8.39s` |
| Frontend TypeScript + Vite build | `cd frontend && npm run build` | `✓ 41 modules transformed ... ✓ built in 594ms` |
| Playwright E2E CLI (`GAP-03`) | `cd frontend && npm run test:e2e` | `1 passed (2.5s)` |
| Start backend (with auto-worker) | `.venv/bin/uvicorn gamut.api.app:create_app --factory --host 127.0.0.1 --port 8000` | Listening on `http://127.0.0.1:8000` |
| Start frontend | `cd frontend && npm run dev -- --host 127.0.0.1 --port 5173` | Listening on `http://127.0.0.1:5173` |

*(Docker probe/scanner tests `tests/test_phase1_probes.py` and `tests/test_phase3_real_scanners.py` were not run in the batch suite; real Docker execution was verified directly in `Experiment #21` and the `actionlint` Lab E2E check.)*

---

## 4. Protected Artifacts & Key Evidence Locations

- **Protected SHA-256 Hashes:**
  - `scanners.lock`: `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81`
  - `truth/capability.yaml`: `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d`
  - `data/bases/part_a_manifest.json`: `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`
  - `data/bases/part_a_v2_manifest.json`: `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b`
  - `results/part_a_v2_metrics_e2.json`: `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c`
- **Seeds & Manifests:** Part A audit seed `42` (`data/audit/part_a_v2_audit_sample.json`); Part B AI advisory seed `42` (`data/corpus/manifests/part_b_step5_sampling_register_seed42.json`); `Experiment #21` manifest (`data/corpus/manifests/part_b_step4_exp21_execution_manifest.json`).
- **Known Non-Reproducible External Dependencies:** Unauthenticated GitHub API rate limits (`60/hr`, leaving `320/388` repos unverified in `GAP-02`), external LLM non-determinism & `HTTP 429`/`503` limits (`81/180` failed in Step 5), and local Docker daemon image availability.
