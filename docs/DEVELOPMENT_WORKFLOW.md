# GAMuT Development Workflow

**Purpose:** Day-to-day commands for developing, linting, typechecking, and testing GAMuT safely.

---

## 1. Environment Setup

- **Python (`>=3.13,<3.14`):** `uv sync --python 3.13`
- **Frontend (`Node >= 20`):** `cd frontend && npm ci`
- **Launcher Shortcuts:** `./gamut.sh start` (Ubuntu) or `.\gamut.ps1 start` (Windows)

---

## 2. Backend & Frontend Checks

### Safe Backend Unit & Integration Suite (Isolated to `gamut_test`)
`tests/conftest.py` enforces `POSTGRES_DB=gamut_test` and `GAMUT_APP_USER=gamut_app_test` so tests never mutate the development `gamut` database:

```bash
# Safe fast suite (excludes real Docker scanner container runs)
.venv/bin/pytest tests/ --ignore=tests/test_phase1_probes.py --ignore=tests/test_phase3_real_scanners.py -k "not docker" -q

# Focused R2 / R3 / setup / AI / Part A & B regression selection (90 tests)
.venv/bin/pytest -q \
  tests/test_r3_bootstrap.py \
  tests/test_r2_architecture_hardening.py \
  tests/test_stage4d_setup_automation.py \
  tests/test_docker_digest_verification.py \
  tests/test_ai_evidence_api_unit.py \
  tests/test_ai_stage_f1_intent_routing.py \
  tests/test_phase1_probes.py \
  tests/test_phase4_matcher_hand_labelled.py \
  tests/test_phase5_part_a_and_audit.py \
  tests/test_phase5_part_b.py \
  tests/test_phase6_dashboard_api.py
```

### Real Docker Scanner Tests (Requires Running Docker Daemon & Built Images)
```bash
.venv/bin/pytest -v tests/test_phase3_real_scanners.py
```

### Linting (`ruff`)
```bash
.venv/bin/ruff check src tests
```
*(Note: Some pre-existing `E501` line-length diagnostics exist in `scripts/` setup helpers; avoid introducing new `ruff` errors in modified code.)*

### Frontend Typecheck, Build & Playwright E2E
```bash
cd frontend
npm run typecheck
npm run build
npx playwright test tests/e2e/ai-hybrid-navigation.spec.ts tests/e2e/ai-stage7-report.spec.ts tests/e2e/ai-assistant-shell.spec.ts
```

---

## 3. Preservation Rules

- Do **not** modify `data/seed/gamut_seed.sql.gz`, `scanners.lock`, `uv.lock`, `frontend/package-lock.json`, `truth/`, `data/bases/`, `data/cases*`, `data/corpus/`, `data/runs/`, or `results/` during routine feature work without explicit governance approval.
- Never commit `.env`, `.gamut_run/`, `data/uploads/`, `.venv/`, or `frontend/node_modules/`.
