# Development Workflow

## 1. Branching & Pulling Updates

- `master` is the integration branch.
- Create a short-lived feature branch for any new work:

```bash
git checkout master
git pull --ff-only
git checkout -b feat/<short-topic>
```

## 2. Pre-Commit Checks

Before committing or sharing changes:

```bash
# Backend lint & safe tests (runs against gamut_test; excludes live Docker scanner runs)
.venv/bin/ruff check src tests
.venv/bin/pytest tests/ --ignore=tests/test_phase3_real_scanners.py -q

# Frontend typecheck, production build & Playwright E2E (requires backend on :8000)
cd frontend && npm run typecheck && npm run build && npm run test:e2e

# Git whitespace check
git diff --check
```

## 3. Never Commit Secrets or Protected Evidence

- Never use `git add .` or `git add -A`. Stage files explicitly by path.
- Never commit `.env`, API keys, passwords, `data/bases/`, `data/audit/`, `data/cases/wf_*`, `data/cases_v2/`, `data/corpus/`, `data/runs/`, `data/lab/`, `results/`, `review_upload/`, or `*.zip` archives.
- Do not modify `scanners.lock` or `truth/` without explicit project-owner approval.

## 4. Coordinating Database & Schema Changes

- Never run `pytest` against `gamut`; `tests/conftest.py` isolates all integration tests to `gamut_test`.
- Any schema change must include an Alembic migration under `alembic/versions/`.
