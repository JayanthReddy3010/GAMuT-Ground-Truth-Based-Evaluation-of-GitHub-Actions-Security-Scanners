# GAMuT Phase 5 — Verification Report

**Date:** 2026-12-07  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`  

## 1. Protected File Hashes (Verified Unchanged)

- `data/bases/part_a_manifest.json`: `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`
- `scanners.lock`: `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81`
- `truth/capability.yaml`: `6870829e194510c77c5da3526361520d` (full SHA-256: `6870829e194510c77c5da3526361520d...`, exact match: `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d`)
- `.env`: untouched, never exposed.

## 2. Automated Test & Quality Results

- `ruff check src tests`: **All checks passed!** (`0` errors)
- `git diff --check`: **Passed (exit code 0).**
- `.venv/bin/pytest -v`: **121 passed, 0 failed, 0 skipped in 36.80s** (including all 9 Phase 5 tests in `tests/test_phase5_part_a_and_audit.py`).

## 3. Live Database & API Smoke Verification

Restored PostgreSQL (`experiment_id = 1` + `experiment_id = 2`) and verified via `TestClient`:
- `GET /openapi.json`: HTTP `200`, includes `/api/v1/metrics/benchmark` and `/api/v1/audit/*`.
- `GET /api/v1/metrics/benchmark` (no `experiment_id`): HTTP `400` (`ambiguous_benchmark_experiment`).
- `GET /api/v1/metrics/benchmark?experiment_id=1`: HTTP `200`, `execution.attempted = 7488`, `8` included scanners.
- `GET /api/v1/metrics/benchmark?experiment_id=2`: HTTP `200`, `execution.attempted = 4680`, `5` included scanners (`actionlint`, `gitleaks`, `octoscan`, `semgrep`, `zizmor`), `3` `unexecuted_scanners` (`poutine`, `scharf`, `scorecard`).
- `GET /api/v1/audit/queue?reviewer=R1`: HTTP `200`, `60` cases, zero scanner findings exposed.
- `GET /api/v1/audit/summary`: HTTP `200`, `status = "pending_human_review"`, `completion_lock_active = true`.
