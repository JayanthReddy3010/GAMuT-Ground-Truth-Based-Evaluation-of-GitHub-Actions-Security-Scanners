# GAMuT Phase 5 — Human Review Handoff Package (§6.10, §27.1)

**Status:** `pending_human_review` (`0` reviewer rows in `audit` table; completion lock active)  
**Sampling Manifest:** `data/audit/part_a_audit_sample.json` (`60` stratified cases, `sampling_seed = 42`)  
**Reviewer Guide:** `docs/reviewer_guide.md`  

## 1. Sample Composition

- **Total sampled cases:** `60` out of `312` accepted manifest cases (`19.2%`), stratified across all 5 weakness classes (`excessive_permissions=15`, `injection=15`, `privileged_triggers=8`, `secrets_exposure=11`, `unpinned_dependencies=11`) and all 14 operators (`P1..P3`, `I1..I3`, `T1..T2`, `S1..S3`, `U1..U3`).
- **Blinding:** `GET /api/v1/audit/queue?reviewer=R1` (or `R2`) returns randomized case order with `hardened_yaml`, `mutant_yaml`, `twin_yaml`, unified diffs, and operator descriptions — never scanner findings, scanner IDs, match outcomes, or the other reviewer's labels.

## 2. Step-by-Step Reviewer Instructions

1. **Read `docs/reviewer_guide.md`** (defines `realistic`, `weakness_present`, `twin_clean` and provides 2 worked examples per core class).
2. **Independent R1 & R2 Submissions:**
   - Start the API (`uvicorn gamut.api.app:app`).
   - `R1` fetches `GET /api/v1/audit/queue?reviewer=R1` and submits each case via `POST /api/v1/audit/labels` (`{"case_id": ..., "reviewer": "R1", "realistic": "yes|no|unsure", "weakness_present": ..., "twin_clean": ..., "notes": "..."}`).
   - `R2` (a genuinely different person) independently fetches `GET /api/v1/audit/queue?reviewer=R2` and submits via `POST /api/v1/audit/labels` (`"reviewer": "R2"`).
3. **Completion Lock & Cohen's Kappa:**
   - `GET /api/v1/audit/summary` keeps `completion_lock_active = true` until both `R1` and `R2` submit all `60` paired cases.
   - Once complete, Cohen's kappa (`with_unsure` and `without_unsure`), `unsure_share`, and disagreement counts are automatically unlocked.
4. **R3 Disagreement Adjudication:**
   - A third reviewer (`R3`) resolves any disagreements via `POST /api/v1/audit/adjudicate`.
   - Raw `R1`/`R2` submissions remain preserved in `audit`; `R3` appends an adjudication row, and any case with a final `no` or `unsure` is moved to `Case.review_status = 'needs_review'` and excluded from primary metrics.
