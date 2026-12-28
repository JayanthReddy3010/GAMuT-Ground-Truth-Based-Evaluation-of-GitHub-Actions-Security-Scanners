# Contributing to GAMuT

Thank you for your interest in GAMuT. Because GAMuT is a scientific evaluation benchmark as well as a full-stack application, contributions must preserve research reproducibility and data provenance.

---

## 1. Before Making Changes

1. Set up a local environment using [Setup Guide](SETUP_GUIDE.md) and review [Development Workflow](DEVELOPMENT_WORKFLOW.md).
2. Ensure all backend tests target `gamut_test` (never the research `gamut` database).

## 2. Scientific & Lockfile Governance

- **Protected Scientific Artifacts:** Do not alter `data/seed/gamut_seed.sql.gz`, `data/bases/`, `data/cases/`, `data/cases_v2/`, `data/corpus/`, `data/audit/`, `data/runs/`, `results/`, or `truth/` in ordinary code PRs.
- **Scanner & Dependency Locks:** Do not update `scanners.lock`, `uv.lock`, or `frontend/package-lock.json` without documenting the exact reason and re-verifying hashes/digests.
- **Migrations:** New schema changes must include reversible Alembic revisions under `alembic/versions/` and preserve compatibility with `gamut_app` role permissions.

## 3. Pull Request & Review Expectations

- Run relevant `pytest` suites, `ruff check`, `npx tsc --noEmit`, `npm run build`, and Playwright tests affected by your changes.
- Verify `git diff --check` and confirm no `.env`, credentials, or `.gamut_run/` runtime artifacts are staged.
- Document any new environment variables in `.env.example` and [`docs/ENVIRONMENT_VARIABLES.md`](ENVIRONMENT_VARIABLES.md).
