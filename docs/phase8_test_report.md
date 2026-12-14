# GAMuT — Phase 8 Test Report

**Database Used for All Destructive/Integration Tests:** `gamut_test` (verified via `SELECT current_database() == 'gamut_test'`). Main `gamut` database was never modified or truncated.

---

## 1. Exact Commands Executed & Actual Outputs

1. **Ruff Static Check:**
   - Command: `.venv/bin/ruff check src/gamut/api/lab.py src/gamut/api/uploads.py src/gamut/api/experiments.py src/gamut/scanners/docker_runner.py src/gamut/validate/schema.py tests/test_phase8_lab_and_uploads.py`
   - Exit code: `0` (`All checks passed!`)
2. **Git Whitespace Check:**
   - Command: `git diff --check`
   - Exit code: `0`
3. **Full Repository Pytest Regression Suite (`gamut_test`):**
   - Command: `timeout 120s .venv/bin/pytest tests/ -q`
   - Initial run: `143 passed, 1 failed` (`test_schema_and_constraints.py::test_all_14_tables_exist` due to additive tables `finding_sample_item` and `promotion_audit_log`).
   - After updating `tests/test_schema_and_constraints.py` with `ADDITIVE_TABLES`:
   - Final run exit code: `0` (**`144 passed, 0 failed, 0 skipped, 2 warnings in 53.34s`**).
4. **Frontend TypeScript & Vite Build:**
   - Command: `cmd /c "pushd \\wsl$\Ubuntu\home\gjaya\gamut\frontend && npm run build && popd"`
   - Exit code: `0` (`tsc --noEmit && vite build`, `39 modules transformed`, `dist/` built in `752ms`).
5. **Playwright Phase 8 Acceptance (`playwright_phase8_e2e.cjs` on `gamut_test` + `vite preview`):**
   - Controlled mock worker simulated `zizmor` (`completed_with_findings`), `actionlint` (`failed`), `semgrep` (`timed_out`), and remaining scanners (`completed_zero_findings`).
   - Verified: Workflow selection, `I1` operator, target discovery, pure preview + all 4 variant YAML tabs (`original`, `hardened`, `mutant`, `twin`), slow-scanner toggle, async `202` run, `completed_with_findings` + `failed` + `timed_out` statuses, `Raw / Logs` modal, explicit `Promote Case`, Custom Free Edit (`custom_unvalidated_ground_truth`), and Upload YAML (`"Native scanner findings. No ground truth."`, upload scan, delete upload).
   - Output: `PHASE8_PLAYWRIGHT_PASS` (exit code `0`, `0` console/page errors).
6. **Playwright Phase 6 Regression (`playwright_phase6_e2e.cjs` on read-only `gamut` + `vite preview`):**
   - Output: `PHASE6_PLAYWRIGHT_PASS` (exit code `0`, `0` console/page errors).
