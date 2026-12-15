# GAMuT — Git Checkpoint Execution Report

**Branch:** `master`
**Remote Push / Tags:** None (local commits only; zero tags created)

---

## 1. Executed Commit Sequence (`git log -4 --oneline`)

| Checkpoint | Commit Hash | Message | Scope |
|---|---|---|---|
| **Checkpoint 1** | `5ab24c0` | `feat: add Part A benchmark and evaluation core` | `46` files (`6,828+ / 117-`): Part A mutation/hardening/validation/evidence/scanners/match/metrics/part_a/audit modules, `ops.py` (`part_a_benchmark_predicate`), `triggers.sql`, `scripts/run_part_a.py`, and non-API unit/DB tests (`test_phase2_mutation_engine.py`, `test_phase3_adapters_and_normalise.py`, `test_phase4_matcher_hand_labelled.py`, `test_phase4_metrics.py`, `test_phase5_e2_whole_step.py`, `test_phase5_v2_remediation.py`, `test_schema_and_constraints.py`, `conftest.py`). |
| **Checkpoint 2** | `5443a94` | `docs: record Part A final acceptance and limitations` | `35` files (`13,700+`): `reports/part_a_*.md` (`4` files) and Part A `docs/` (`31` files, including `docs/phase5_v2_matching_and_sensitivity_report.md`). |
| **Checkpoint 3** | `4198567` | `feat: add Part B real-world corpus evaluation` | `20` files (`3,131+ / 1-`): `alembic/versions/b2e4c19a7f01_part_b_corpus_and_finding_sample.py`, `src/gamut/db/models/{__init__,audit,workflow}.py`, `src/gamut/part_b/`, `src/gamut/api/corpus.py`, `tests/test_phase5_part_b.py`, and Part B `docs/`. |
| **Checkpoint 4** | `97b8857` | `feat: integrate GAMuT backend and dashboard` | `62` files (`12,465+ / 47-`): `pyproject.toml`, `uv.lock`, Phase 8 migrations, `jobs/queue.py`, `worker/runner.py`, `cli.py`, `src/gamut/ai/`, `src/gamut/api/{app,ai,audit,evaluation,experiments,lab,part_a,schemas,uploads}.py`, integrated API tests (`test_phase4_db_and_api.py`, `test_phase5_part_a_and_audit.py`, `test_phase6_dashboard_api.py`, `test_phase8_lab_and_uploads.py`, `test_phase9_ai_insights.py`), `frontend/` source + config (`package.json`, `package-lock.json`, `tsconfig.json`, `vite.config.ts`, `index.html`, `src/`), and Phase 6–9 `docs/`. |

---

## 2. Deviations from Approved Checkpoint Plan (Phase 2 Dependency Resolution)

1. **`src/gamut/db/models/ops.py` moved to Checkpoint 1:** `src/gamut/metrics/service.py` imports `part_a_benchmark_predicate` from `gamut.db.models.ops`, so `ops.py` was included in Checkpoint 1 to keep Checkpoint 1 self-contained without import errors.
2. **`tests/test_phase5_part_a_and_audit.py` moved to Checkpoint 4:** Like `tests/test_phase4_db_and_api.py`, `test_phase5_part_a_and_audit.py` imports `create_app` from `gamut.api.app` and `worker.runner`, so it was moved to Checkpoint 4 alongside `app.py` and `worker/runner.py`.
3. **`tests/test_phase3_queue_worker_and_api.py` left uncommitted:** Remains modified (`M`) in the working tree rather than being folded into Checkpoint 1 or 4 without explicit authorization.

---

## 3. Verification & Test Results

- **Checkpoint 1:**
  - `git diff --cached --check`: passed (exit `0`).
  - `pytest tests/test_phase2_mutation_engine.py tests/test_phase3_adapters_and_normalise.py tests/test_phase4_matcher_hand_labelled.py tests/test_phase4_metrics.py tests/test_phase5_e2_whole_step.py tests/test_phase5_v2_remediation.py tests/test_schema_and_constraints.py -q`: `94 passed, 1 warning in 14.83s`.
- **Checkpoint 2:**
  - `git diff --cached --check` flagged intentional Markdown two-space linebreaks (`  `) in documentation files; zero conflict markers, zero protected/env files.
- **Checkpoint 3:**
  - `git diff --cached --check -- '*.py'`: passed (exit `0`).
  - `pytest tests/test_phase5_part_b.py -q`: `6 passed, 2 warnings in 2.55s`.
- **Checkpoint 4:**
  - `git diff --cached --check -- '*.py' '*.ts' '*.tsx' '*.css' '*.toml'`: passed (exit `0`).
  - `cd frontend && npx tsc --noEmit && npm run build`: passed (`✓ 40 modules transformed`, `✓ built in 519ms`).
  - `pytest tests/test_phase4_db_and_api.py tests/test_phase5_part_a_and_audit.py tests/test_phase6_dashboard_api.py tests/test_phase8_lab_and_uploads.py tests/test_phase9_ai_insights.py -k 'not docker' -q`: `24 passed, 2 deselected, 2 warnings in 13.61s`.
- **Tests Not Run:** Live Docker scanner tests (`tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`, and Docker-marked tests in `test_phase8_lab_and_uploads.py`), Playwright browser tests, and `tests/test_phase3_queue_worker_and_api.py`.

---

## 4. Protected-Artifact & Database Preservation

- **Protected SHA-256 Checksums (`5/5` MATCH):**
  - `scanners.lock`: `MATCH`
  - `truth/capability.yaml`: `MATCH`
  - `data/bases/part_a_manifest.json`: `MATCH`
  - `data/bases/part_a_v2_manifest.json`: `MATCH`
  - `results/part_a_v2_metrics_e2.json`: `MATCH`
- **No Secrets or Protected Data Committed:** Verified `.env`, `scanners.lock`, `truth/`, `data/`, `results/`, `frontend/node_modules/`, `frontend/dist/`, and review ZIPs were excluded from all 4 commits.
- **`gamut` Database:** Row counts (`workflow=138`, `case=306`, `variant=1301`, `experiment=10`, `execution=7926`, `finding=8789`, `match=9284`) and live triggers remain unchanged.

---

## 5. Remaining Working-Tree Items

- **Modified (`M`):** `tests/test_phase3_queue_worker_and_api.py`
- **Untracked (`??`):** `GAMuT_phase8_review.zip`, `GAMuT_phase8_source_review.zip`, `GAMuT_review_reports.zip`, `data/audit/`, `data/bases/`, `data/cases/`, `data/cases_v2/`, `data/corpus/`, `data/lab/`, `data/runs/`, `frontend/node_modules/`, `phase5_phase6_final_read_only_audit.md`, `results/`, `review_upload/`, and `reports/git_checkpoint_execution_report.md` (this report).
