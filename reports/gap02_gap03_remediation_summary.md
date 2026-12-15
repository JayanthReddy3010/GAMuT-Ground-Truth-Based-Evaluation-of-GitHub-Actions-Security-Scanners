# GAMuT — GAP-02 & GAP-03 Remediation Summary

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Overall Verdict:** **ACCEPTED WITH DOCUMENTED LIMITATIONS**

---

## 1. Summary of Changes & Final Gap Status

| Gap | Original Status | Final Status | Summary |
| --- | --- | --- | --- |
| **GAP-02** | `40/388` checked (`30` eligible, `10` rejected, `348` unverified) | **PARTIALLY CLOSED — REMAINING UNVERIFIED REPOSITORIES** | Created `data/corpus/manifests/part_b_gap02_licence_evidence_register.json` covering all `388` repos: `49` eligible (all with pinned `commit_sha` + `license_path` + `evidence_sha256`), `12` rejected, `7` retrieval failures (`6` HTTP `301`, `1` missing pinned `LICENSE`), `320` unverified (`unverified_api_budget_limit` without `GITHUB_TOKEN`). |
| **GAP-03** | `@playwright/test` CLI absent in WSL | **CLOSED** | Installed `@playwright/test` (`1.66.0`), Chromium, and `libnspr4`/`libnss3`/`libasound2t64` in WSL; added `frontend/playwright.config.ts`, `frontend/tests/e2e/smoke.spec.ts`, `"test:e2e": "playwright test"`, and `.gitignore` entries. `npm run test:e2e` passed (`1 passed (2.2s)`). |

---

## 2. Unchanged & Preserved Assets

- **Protected SHA-256 Hashes (`5/5` MATCH):** `scanners.lock`, `truth/capability.yaml`, `data/bases/part_a_manifest.json`, `data/bases/part_a_v2_manifest.json`, `results/part_a_v2_metrics_e2.json`.
- **Database (`gamut`):** `workflow=710` (`650` eligible Part B), `case=312`, `variant=1891`, `experiment=19` (`#3, #7, #15, #16, #21` intact), `execution=15979`, `finding=25375`, `match=9284`.
- **Sanitized Publication Repo (`/home/gjaya/gamut_github_publication`):** Clean and unmodified.
- **Scanners, AI service (`configured=False`), and Part A/B methodology:** Unchanged.

---

## 3. Test & Verification Evidence

- `tests/test_gap02_licence_verification.py`: **`2 passed, 1 warning in 0.61s`**; Ruff: **`All checks passed!`**.
- `cd frontend && npm run test:e2e` (`playwright test`): **`1 passed (2.2s)`**.
- `cd frontend && npm run build`: **`✓ 41 modules transformed ... ✓ built in 594ms`**.
- `audit_preservation.py`: **`PASS` (`5/5` hashes `MATCH`)**.

---

## 4. Step 5 Readiness Gate

- **GAP-02:** Accurately recorded (`49` eligible, `12` rejected, `7` retrieval failures, `320` unverified).
- **GAP-03:** **CLOSED**.
- **Step 4 Evidence:** Preserved (`Experiment #21`: `5,200` canonical executions, `10,158` findings).
- **AI Service Blocker for Step 5:** `src/gamut/ai/service.py` remains `configured=False` (no local Ollama instance and no `GAMUT_AI_API_KEY` / `GAMUT_AI_MODEL` configured). Step 5 cannot execute AI advisory reviews until the project owner provisions an AI provider/model and authorizes Step 5.
