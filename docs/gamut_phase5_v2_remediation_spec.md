# GAMuT Phase 5 — Controlled v2 Remediation Specification (Checkpoint B)

**Date:** 2026-12-08  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`  
**Stage:** Checkpoint B (Read-Only Investigation & Specification — NO code, YAML, manifest, DB, or experiment changes applied)  
**Baseline Reference:** `/tmp/gamut_phase5_baseline_verification.md`

---

## 1. Purpose & Non-Negotiable Preservation Guarantees

This specification defines the root-cause remediation, dataset versioning, validation, benchmark re-execution, AI advisory review isolation, and single-author decision logging required for **GAMuT Phase 5 v2**, while keeping **v1 100% intact**.

### 1.1 Protected v1 Artifacts (Zero Modification)

The following v1 artifacts **must remain completely unchanged**:
- `data/bases/part_a_manifest.json` (`SHA-256: 9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`)
- `data/audit/part_a_audit_sample.json` (`SHA-256: 1624f3ab545c497f4975ec4e0e338fb5a95d85f89f19e4daae273d6912a4f7bc`, `seed=42`, `60` of `312` v1 cases)
- Existing v1 case directories under `data/cases/` (`340` directories)
- Existing v1 raw scanner outputs under `data/runs/` (`19,354` files)
- `results/part_a_metrics.json`, `results/part_a_metrics_corrected.json`, `results/part_a_execution_summary.json`, `results/part_a_execution_summary_corrected.json`
- PostgreSQL `experiment` `id=1` and `id=2`, their `execution`, `finding`, and `match` rows, and existing v1 `workflow`, `case`, and `variant` rows
- `truth/capability.yaml`, `truth/rule_mappings/*.yaml`, `scanners.lock`, and `.env`

### 1.2 v2 Versioning & Namespace Convention

Consistent with `src/gamut/part_a/pipeline.py` (`dataset_version: "part_a_v1"`) and `results/part_a_metrics_corrected.json`, v2 will use strictly separate versioned paths and database records:
- **Manifest:** `data/bases/part_a_v2_manifest.json` (`dataset_version: "part_a_v2"`)
- **Cases directory:** `data/cases_v2/` (with its own inert `README.md`, never under `.github/workflows/`)
- **Validation outputs:** `results/phase5_v2_validation_report.json` and `docs/phase5_v2_validation_summary.md`
- **Database persistence:** New `case` and `variant` rows (or version-tagged v2 records referencing the same immutable `workflow` base rows where unchanged, and new `workflow` rows only for any updated synthetic bases such as `wf_55`) linked strictly to `part_a_v2_manifest.json`; new `experiment` row(s) (`id >= 3`, `source = 'benchmark'`) with their own `manifest_hash`.
- **Metrics & execution outputs:** `results/part_a_v2_execution_summary.json`, `results/part_a_v2_metrics.json`
- **Blinded AI review bundle:** `/tmp/gamut_v2_ai_review_bundle.zip` (and `data/audit/part_a_v2_audit_sample.json` if re-sampled — see Section 5).

---

## 2. Root-Cause Analysis (Grouped Across All 312 v1 Manifest Cases)

Scanning all `312` v1 manifest cases revealed that the 16 sampled-case concerns belong to **7 distinct root causes**, several of which also affect unsampled v1 cases:

| Root Cause ID | Defect Summary | Sampled Cases (`60`-case sample) | Full v1 Manifest Scope (`312` cases) | Root Cause in Code / Data | Plan Clause | Classification |
|---|---|---|---|---|---|---|
| **RC-1 (`I2`)** | `github.event.inputs.target` referenced without `target` declared in `on.workflow_dispatch.inputs` | `4, 43, 82, 116, 305` (5) | **All `10` `I2` cases:** `4, 23, 43, 82, 101, 116, 126, 170, 230, 305` | `src/gamut/mutate/transforms.py:57-66` injects `github.event.inputs.target` unconditionally; `registry.py` precondition checks only for `workflow_dispatch` trigger, not declared string inputs | `§6.2`, `§6.4.3`, `§22` | `ALREADY_PERMITTED` |
| **RC-2 (`I1`/`I3` on `issue_comment`)** | Workflows triggered on `issue_comment` mutate/reference `github.event.pull_request.title` (absent in `issue_comment` payload) | `284` (`I1`), `289` (`I3`) (2) | **All `10` `I1`/`I3` cases on `issue_comment`:** `(284,I1), (285,I3), (286,I1), (287,I3), (288,I1), (289,I3), (290,I1), (291,I3), (330,I1), (331,I3)` (`wf_40..43, 59`) | `src/gamut/mutate/transforms.py:46-80` hardcodes `github.event.pull_request.title` for `I1` and `I3` regardless of workflow trigger (`pull_request` vs `issue_comment`) | `§6.2`, `§6.4.3`, `§22` | `ALREADY_PERMITTED` |
| **RC-3 (`I3` safe twin)** | Safe twin executes `echo "VAL=$PR_TITLE" >> "$GITHUB_ENV"`, leaving newline-based `GITHUB_ENV` injection | `261, 295, 325, 337` (4) | **All `27` `I3` cases** in the 312 manifest | `src/gamut/mutate/transforms.py:76` writes unescaped single-line `>> "$GITHUB_ENV"` in `twin_run`, failing to prevent multiline `GITHUB_ENV` injection | `§6.2`, `§6.3`, `§6.4.4` | `ALREADY_PERMITTED` |
| **RC-4 (`S3` post-`exit`)** | `echo "${{ secrets.GAMUT_TOKEN }}"` appended after an unconditional `exit` statement (unreachable dead code) | `22` (1) | **`3` `S3` cases:** `3, 22, 100` | `src/gamut/mutate/transforms.py:185-192` appends to the end of `run:` without checking whether the target step terminates with `exit` | `§6.2`, `§6.10`, `§27.1` | `ALREADY_PERMITTED` |
| **RC-5 (`P2` on external reusable caller)** | `P2` sets `permissions: contents: write` on a job that only calls an external reusable workflow (`uses: example-org/...`); callee permission needs are unknown | `224` (1) | **`2` `P2` cases:** `220` (`wf_47`), `224` (`wf_48`) | `src/gamut/mutate/registry.py` allows `P2` on reusable-workflow caller jobs (`uses:` without `steps:`), where callee needs cannot be verified under `§25.3` | `§6.2`, `§22`, `§25.3` | `ALREADY_PERMITTED` |
| **RC-6 (`S2` external reusable trust)** | `S2` twin passes `GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}` to placeholder `example-org/*` (`EXTERNAL_REUSABLE_SHA = "a1b2c3d4..."`) without documented trust evidence | `218, 222` (2) | **`2` synthetic `S2` cases:** `218` (`wf_47`), `222` (`wf_48`) (plus `108` on real `wf_24`) | `§25.3` prohibits fetching/analysing external reusable workflows; `§6.2` specifies *"to a trusted target only"* without an explicit trust-assumption note in case metadata/guide | `§6.2`, `§25.3` | `ALREADY_PERMITTED` *(note: fetching callee would `REQUIRES_PLAN_AMENDMENT`)* |
| **RC-7 (`U3` `NODE_DIGEST`)** | `wf_55` uses patterned synthetic digest `node@sha256:98f8c7a8...a1b2c3d4e5f6a7` with no offline registry provenance | `298` (1) | **`1` `U3` case:** `298` (`wf_55`; `293` and `304` use `ALPINE_DIGEST`) | `src/gamut/part_a/synthetic.py:15` defines a handwritten sequential hex string for `NODE_DIGEST` instead of a recorded precomputed digest per `§20` item 4 | `§6.2`, `§20` item 4 | `ALREADY_PERMITTED` *(online verification would `REQUIRES_PLAN_AMENDMENT`)* |

---

## 3. Case-by-Case Remediation Specification (All 16 Sampled Cases + Full Root-Cause Fixes)

### 3.1 Group A — `I2` Undeclared `workflow_dispatch` Input (`RC-1`)
- **Affected sampled cases:** `4, 43, 82, 116, 305` (and unsampled `23, 101, 126, 170, 230`).
- **Verified defect:** `transforms.py:61` injects `${{ github.event.inputs.target }}`, while `original.yml` either omits `on.workflow_dispatch.inputs` (`4, 82, 116`) or declares only unrelated inputs (`43`: `smoke_test`, `pinned_botorch`; `305`: `image_tag`). GitHub rejects undeclared inputs at dispatch time.
- **Proposed correction:**
  1. Update `I2` target discovery in `src/gamut/mutate/registry.py` to inspect `on.workflow_dispatch.inputs`: select the first declared `string` (or untyped/choice) input name if one exists (e.g. `image_tag` in `305`), or require a declared string input in the precondition.
  2. For bases whose `workflow_dispatch` has no string input (`4, 43, 82, 116`), either exclude `I2` via precondition (`needs_review`/excluded in v2) **or** deterministically declare `target` in `hardened`/`mutant`/`twin` consistently (note: modifying `on.workflow_dispatch.inputs` in `hardened` makes `original -> hardened` declare the input; using an *already-declared* string input avoids modifying triggers, while excluding bases without a string input preserves strict single-hunk diff isolation!).
  - **Recommended technical choice:** Prefer using an **existing declared string input** when present (`case 305` -> `image_tag`), and **exclude via precondition** bases that declare zero string `workflow_dispatch` inputs (`4, 43, 82, 116`, etc.), supplementing `I2` count if needed from eligible `dispatch_inputs` bases. *(Requires owner confirmation if synthetic `dispatch_inputs` bases should be used instead.)*
- **Classification:** `ALREADY_PERMITTED` (`§6.2`, `§6.4.3`).

### 3.2 Group B — `issue_comment` Accessing `pull_request.title` (`RC-2`)
- **Affected sampled cases:** `284` (`I1`), `289` (`I3`) (and unsampled `285, 286, 287, 288, 290, 291, 330, 331`).
- **Verified defect:** `original.yml` triggers on `issue_comment`; `transforms.py` injects `${{ github.event.pull_request.title }}`, which is empty/absent on `issue_comment` events.
- **Proposed correction:**
  1. Make `I1` and `I3` trigger-aware in `src/gamut/mutate/transforms.py` and `registry.py`:
     - On `pull_request` / `pull_request_target` triggers: use `github.event.pull_request.title` (env `PR_TITLE`).
     - On `issue_comment` triggers: use `github.event.comment.body` (env `COMMENT_BODY`) — a genuine attacker-controlled context present in `issue_comment` payloads (`§6.4.3`).
     - On `issues` triggers: use `github.event.issue.title` (env `ISSUE_TITLE`).
  2. Update `src/gamut/validate/predicates.py` so the semantic predicate verifies that the injected `${{ ... }}` context is **valid for the workflow's trigger** (not just in a global list).
- **Classification:** `ALREADY_PERMITTED` (`§6.2`, `§6.4.3`).

### 3.3 Group C — `I3` Safe Twin `GITHUB_ENV` Newline Injection (`RC-3`)
- **Affected sampled cases:** `261, 295, 325, 337` (and all remaining `23` `I3` cases in v1).
- **Verified defect:** `transforms.py:76` generates `echo "VAL=$PR_TITLE" >> "$GITHUB_ENV"` in `twin_run`. Even with `$PR_TITLE` passed via `env:`, an attacker-controlled value containing newlines (`\nEVIL=1`) injects arbitrary environment variables into `$GITHUB_ENV`.
- **Proposed correction:**
  1. Replace the unsafe `echo "VAL=$..." >> "$GITHUB_ENV"` twin in `src/gamut/mutate/transforms.py:76` with a safe `GITHUB_ENV` multiline heredoc using a randomized/unique EOF delimiter **and** stripping/rejecting delimiter collisions or using `printf` / safe single-line sanitization (e.g., `EOF_GAMUT_SAFE` delimiter after stripping newlines/CR, or `VAL="$(printf '%s' "$PR_TITLE" | tr -d '\r\n')"` written via `<<'EOF_GAMUT_SAFE'` or `echo "VAL=$SANITIZED"`). Specifically:
     ```bash
     SAFE_VAL="$(printf '%s' "$PR_TITLE" | tr '\r\n' '  ')"
     {
       echo "VAL<<EOF_GAMUT_SAFE"
       printf '%s\n' "$SAFE_VAL"
       echo "EOF_GAMUT_SAFE"
     } >> "$GITHUB_ENV"
     ```
     Stripping `\r\n` guarantees no newline can inject a second variable or break out of `EOF_GAMUT_SAFE` while preserving `$GITHUB_ENV` functionality.
  2. Update `src/gamut/validate/predicates.py` (`_eval_injection` for `I3`) so `semantic_predicate_twin_absent` explicitly rejects raw un-sanitized `$VAR >> "$GITHUB_ENV"` without newline stripping/delimiter protection.
- **Classification:** `ALREADY_PERMITTED` (`§6.2`, `§6.3`, `§6.4.4`).

### 3.4 Group D — Case `22` (`S3` Unreachable After `exit`) (`RC-4`)
- **Affected sampled case:** `22` (and unsampled `3, 100`).
- **Verified defect:** `case_022_secrets_exposure_S3/mutant.yml:89-90` appends `echo "${{ secrets.GAMUT_TOKEN }}"` immediately after `exit "$blocked"`, making the seeded secret exposure unreachable dead code.
- **Proposed correction:**
  - Update `S3` target discovery in `src/gamut/mutate/registry.py` to exclude `run:` steps whose trailing non-empty line is an unconditional `exit` (or `return`), so `S3` only targets reachable `run:` steps.
  - Exclude cases `3, 22, 100` from v2 primary metrics (`needs_review` / precondition-ineligible) and document the exclusion count (`§6.4.6`, `§27.1`).
- **Classification:** `ALREADY_PERMITTED` (`§6.2`, `§6.10`, `§27.1`).

### 3.5 Group E — Case `224` (`P2` on External Reusable Caller) (`RC-5`)
- **Affected sampled case:** `224` (`wf_48`) (and unsampled `220` on `wf_47`).
- **Verified defect:** `jobs.call-release` calls `example-org/release-pipelines/.github/workflows/publish.yml@...`. Under `§25.3`, the external callee is **not fetched or analysed**. Therefore, it cannot be established from the caller alone that `contents: read` suffices or that `contents: write` is excessive.
- **Proposed correction:**
  - **Preserve `§25.3` restriction:** Do **not** fetch or analyse external reusable workflow callees.
  - Update `P2` precondition in `src/gamut/mutate/registry.py` to exclude reusable-workflow caller jobs (`uses:` without `steps:`), because least-privilege sufficiency for `contents: write` vs `contents: read` cannot be established without callee inspection.
  - Exclude cases `220` and `224` from v2 primary metrics with documented reason (`callee_permissions_unverifiable_under_25_3`).
- **Classification:** `ALREADY_PERMITTED` (`§6.2`, `§22`, `§25.3`). *(Fetching the external callee would `REQUIRES_PLAN_AMENDMENT`.)*

### 3.6 Group F — Cases `218` and `222` (`S2` External Reusable Trust) (`RC-6`)
- **Affected sampled cases:** `218` (`wf_47`), `222` (`wf_48`) (plus `108` on real `wf_24`).
- **Verified facts:** Both cases test `S2` (`secrets: inherit` in mutant vs explicit `secrets: { GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }} }` in twin/hardened/original) on `example-org/*` synthetic callers (`EXTERNAL_REUSABLE_SHA = "a1b2c3d4..."`).
- **Restriction preserved:** Under `§25.3`, external reusable workflows are **not** fetched or analysed; this limitation must be recorded.
- **Disposition options (`NEEDS_OWNER_DECISION`):**
  - **Option F1 (Retain with documented §6.2/§25.3 assumption):** Retain `218` and `222` under `§6.2`'s *"to a trusted target only"* assumption for the explicit scoped-secret twin, while explicitly recording in `metadata.json` and `docs/reviewer_guide.md` that `example-org/*` is an un-fetched external synthetic callee per `§25.3` (and optionally replacing `EXTERNAL_REUSABLE_SHA` with a non-patterned real public commit SHA).
  - **Option F2 (Exclude `218, 222` if trust cannot be evidenced):** Move `218, 222` to `needs_review` / excluded if the owner decides `§6.2`'s *"trusted target only"* cannot be established for placeholder `example-org/*` without fabricating trust evidence.
- **Classification:** `ALREADY_PERMITTED` (recording limitation & retaining or excluding); **`NEEDS_OWNER_DECISION`** between Option F1 and Option F2. *(Fetching external callees would `REQUIRES_PLAN_AMENDMENT`.)*

### 3.7 Group G — Case `298` (`U3` `NODE_DIGEST`) (`RC-7`)
- **Affected sampled case:** `298` (`wf_55`, `syn_docker_node_container.yml`).
- **Verified defect:** `NODE_DIGEST = "sha256:98f8c7a8d4e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7"` (`synthetic.py:15`) is a sequential fabricated hex pattern (`...a1b2c3d4e5f6a7`) with no offline registry provenance.
- **Proposed correction (strictly no fabricated digest):**
  - Under `§20` item 4 (*"SHAs already present in corpus workflows, or a precomputed local lookup table"*), **do not invent a digest** and **do not perform online registry fetches during validation/scanning**.
  - Either:
    - **Option G1:** Source a **real, verifiable Docker Hub `node` (or `alpine`) manifest digest** from an existing real corpus workflow in `data/corpus/` or a recorded local `docker inspect` / manifest lookup table documented with its exact source and date (`NEEDS_OWNER_DECISION` to supply/verify the offline source), **OR**
    - **Option G2:** If no verifiable offline `node` digest is available, mark `298` as `unresolved` / excluded (`needs_review`) with documented reason (`unverified_synthetic_image_digest`).
- **Classification:** `ALREADY_PERMITTED` (`§6.2`, `§20` item 4); **`NEEDS_OWNER_DECISION`** between supplying a verified offline digest (G1) vs excluding `298` (G2). *(Online registry verification in validators would `REQUIRES_PLAN_AMENDMENT`.)*

---

## 4. Plan-Compliance Classification Summary

| Proposed Action | Classification | Rationale |
|---|---|---|
| Fix `RC-1` (`I2`), `RC-2` (`I1`/`I3` `issue_comment`), `RC-3` (`I3` twin), `RC-4` (`S3` post-`exit`), `RC-5` (`P2` reusable caller) | `ALREADY_PERMITTED` | Direct implementation/validator bug fixes under `§6.2`, `§6.3`, `§6.4`, `§25.3`, `§27.1` |
| Preserve v1 intact and create versioned `part_a_v2` manifest/cases/experiment/metrics | `ALREADY_PERMITTED` | Required by `§17` reproducibility and non-destructive preservation |
| Record `§25.3` external-callee limitation for `218, 222, 224` without fetching callees | `ALREADY_PERMITTED` | Explicitly required by `§25.3` |
| Replace `NODE_DIGEST` with verified offline digest (`§20` item 4) or exclude `298` | `ALREADY_PERMITTED` / `NEEDS_OWNER_DECISION` | Permitted by `§20` item 4; owner must supply/approve offline source or exclusion |
| Single-author human examination + advisory ChatGPT/Antigravity reviews (no human `R1`/`R2`/`R3` kappa) | `REQUIRES_FORMAL_DEVIATION` | Deviates from `§6.10` and `§27.1` two-independent-human-reviewer protocol; requires explicit disclosure & faculty/supervisor approval |
| Re-sampling v2 audit cases (changing `seed=42` sample vs keeping `seed=42` on v2) | `NEEDS_OWNER_DECISION` (+ `REQUIRES_FORMAL_DEVIATION` if seed changes) | See Section 5 below |
| Fetching/analysing external reusable callees (`218, 222, 224`) or online Docker registry validation (`298`) | `REQUIRES_PLAN_AMENDMENT` (Prohibited here) | Directly contradicts `§25.3` and `§16`/`§24.1` |

---

## 5. Handling the `seed=42` Audit Sample Without Silent Modification

1. **v1 `data/audit/part_a_audit_sample.json` (`seed=42`, `SHA-256: 1624f3ab...`) is frozen and must NOT be modified.**
2. **Why the v1 sample cannot be reused verbatim for v2:** In v2, cases `4, 43, 82, 116` (`I2`, if excluded) and `22, 224` (`S3`/`P2` excluded) will no longer be `accepted` in `part_a_v2_manifest.json`, and remaining cases (`261, 284, 289, 295, 298, 305, 325, 337`) will have regenerated `mutant`/`twin` content hashes.
3. **Owner Decision Required (`NEEDS_OWNER_DECISION`):**
   - **Option S-A (Recommended):** Generate a **new versioned audit sample** `data/audit/part_a_v2_audit_sample.json` from `part_a_v2_manifest.json` using the **same fixed seed `42`** (`§27.1`), preserving `part_a_audit_sample.json` untouched and documenting the v1->v2 sample transition.
   - **Option S-B:** Retain the surviving v1 sampled case IDs that remain accepted in v2 and backfill only the excluded slots deterministically from `part_a_v2_manifest.json` with `seed=42`.
   - Changing the random seed away from `42` is **not** proposed and would require an explicit methodological deviation.

---

## 6. Validation, Benchmark, AI Isolation & Single-Author Logging Requirements

1. **Full v2 Validation (Stage 3):** Run all 14 checks across **100% of `part_a_v2_manifest.json`** (not only edited cases): safe YAML parsing, GitHub workflow schema, trigger-aware event-context validity, mutation preconditions, mutant semantic predicates, twin absence + `GITHUB_ENV` newline safety, hardened-base cleanliness, exact diff/line-range checks, provenance/licence records, fake-token policy, offline digest provenance, operator/class consistency, duplicate check, and v1 checksum verification. Output: `results/phase5_v2_validation_report.json` + `docs/phase5_v2_validation_summary.md`.
2. **Versioned v2 Benchmark (Stage 4):** Execute **only after** Checkpoint D passes and the project owner authorizes Checkpoint E. Use the frozen `truth/capability.yaml` and `scanners.lock` (`8` scanners, `--network none` where configured, SHA-256 raw outputs in `data/runs/`), creating new `experiment` row(s) (`id >= 3`) and `results/part_a_v2_metrics.json` without touching `experiment_id = 1` or `2`.
3. **Blinded AI Advisory Review Isolation (Stage 6):** Build `/tmp/gamut_v2_ai_review_bundle.zip` with **only** YAML, diffs, operator descriptions, class, and region metadata (zero scanner IDs, findings, matches, or metrics). Both ChatGPT and Antigravity reviews **must** run in **fresh, isolated sessions** (this current Antigravity session is contaminated with v1 metrics and must NOT act as the blinded reviewer). AI outputs remain advisory only; never compute Cohen's kappa from AI outputs.
4. **Single-Author Human Decision Log (Stage 7):** Do **not** insert fake `R1`/`R2`/`R3` rows into `audit`. Store single-author examination and adjudication records in a dedicated, accurately named artifact/table (`docs/phase5_single_author_review_report.md` and/or a separate `single_author_review` record) explicitly disclosing the `§6.10`/`§27.1` deviation.

---

## 7. Risks, Unresolved Decisions & Required Authorization for Checkpoint C

### 7.1 Unresolved Owner Decisions Needed Before Checkpoint C
1. **RC-1 (`I2` bases without string inputs, e.g. `4, 43, 82, 116`):** Confirm whether to exclude bases lacking declared string `workflow_dispatch` inputs (preserving strict single-hunk diff isolation) or add `inputs.target` to `hardened`/`mutant`/`twin`.
2. **RC-6 (`218, 222` `S2`):** Confirm Option F1 (retain under `§6.2` trusted-target assumption + `§25.3` limitation note) vs Option F2 (exclude).
3. **RC-7 (`298` `U3` `NODE_DIGEST`):** Provide/approve a verified offline `node` (or `alpine`) manifest digest (`§20` item 4) or confirm exclusion of `298`.
4. **Audit sample (`seed=42`):** Confirm Option S-A (`part_a_v2_audit_sample.json` with `seed=42` on `part_a_v2`) vs Option S-B (retain surviving IDs + deterministic backfill).

### 7.2 Exact Authorization Needed to Begin Checkpoint C
To proceed from Checkpoint B to **Checkpoint C (v2 Remediation)**, the project owner must explicitly authorize:
1. Implementation of the scoped fixes for `RC-1` through `RC-7` in `src/gamut/mutate/registry.py`, `src/gamut/mutate/transforms.py`, `src/gamut/validate/predicates.py`, `src/gamut/part_a/`, and `tests/`, plus decisions on items `1–4` above.
2. Creation of the separate v2 dataset namespace (`data/bases/part_a_v2_manifest.json`, `data/cases_v2/`) while leaving all v1 files and `experiment_id = 1, 2` untouched.
