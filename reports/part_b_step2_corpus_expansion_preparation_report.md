# GAMuT — Part B Step 2: Corpus Expansion Preparation, Methodology Decisions & Acceptance Report

**Date:** 2026-12-15
**Repository:** `/home/gjaya/gamut`
**Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Verdict:** **ACCEPTED WITH DOCUMENTED LIMITATIONS**

---

## 1. Executive Summary

Step 2 completed in one controlled pass:
1. Formally recorded all four owner-approved AI advisory review decisions in `docs/part_b_ai_review_owner_decisions.md` (preserving §27.2 unchanged in the authoritative plan).
2. Reconciled the live `gamut` Part B baseline (`411` imported rows, `408` eligible, `3` invalid, `3,264` canonical executions, `7,045` findings, `180`-item Exp `#7` sample, `0` human labels).
3. Verified `25` additional catalog repositories against the GitHub API and pinned-commit `LICENSE` files (`40/388` total checked: `30` eligible, `10` rejected, `348` remaining unverified due to unauthenticated `60/hr` GitHub API budget).
4. Evaluated all `2,722` catalog rows (`sparkrew_workflow_diversity_features.csv`), producing **`243` import-ready, provenance-complete, licence-verified, pinned-commit, duplicate-free workflows** (`408 + 243 = 651` projected eligible total; `849` short of the `~1,500` target).
5. Did **not** import workflows, run scanners, start AI reviews, or modify `gamut` / `gamut_github_publication`.

---

## 2. Documents Inspected

- `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
- `/home/gjaya/gamut/GAMUT_ANTIGRAVITY_HANDOVER.md`
- `reports/part_b_batch3_independent_audit_and_gap_closure_report.md`
- `docs/part_b_ai_assisted_finding_review_methodology_amendment.md`
- `reports/part_b_ai_review_methodology_amendment_report.md`
- `data/corpus/manifests/part_b_licence_decisions.json` & `data/corpus/manifests/sparkrew_workflow_diversity_features.csv`
- `src/gamut/ai/service.py`, `src/gamut/part_b/corpus.py`, `src/gamut/part_a/provenance.py`

---

## 3. Owner-Approved Decisions Recorded

Recorded in `docs/part_b_ai_review_owner_decisions.md`:
1. **Decision 1 (Coverage):** Newly drawn stratified sample across combined Part B (`Experiments #7, #15, #16`), targeting ~`30` deduplicated findings per scanner (`up to 180` across the `6` scanners with findings; `gitleaks=0`, `octoscan=0`), fixed recorded seed, without reusing the Exp `#7`-only sample.
2. **Decision 2 (AI Model Policy):** One fixed AI model/version per review run with versioned prompt and immutable finding evidence. **Environment finding:** `src/gamut/ai/service.py` currently reports `configured=False` (`GAMUT_AI_PROVIDER=""`, `GAMUT_AI_MODEL=""`, `has_api_key=False`, `NO_OLLAMA` on `127.0.0.1:11434`), so owner provisioning of model credentials or local Ollama is required before AI execution.
3. **Decision 3 (Storage):** Dedicated PostgreSQL table via a future authorized Alembic migration (not created in Step 2), strictly separate from `finding_label` and `finding`/`execution`.
4. **Decision 4 (Reporting):** Report AI label counts, reviewed/unreviewed counts, `unclear` counts/proportions, and scanner/class breakdowns; defer AI-assessed precision-like estimates and dashboard display.

---

## 4. Baseline Reconciliation (`gamut` DB Read-Only)

Verified directly against live `gamut` PostgreSQL (`SELECT ... FROM workflow WHERE part = 'B'`):
- **Imported Part B workflows:** `411` (`408` eligible/valid, `3` invalid/excluded, `12` distinct `source_repo`, `408` unique valid `normalised_hash`, `133` `has_unresolved_local_refs`).
- **Canonical executions (`Experiments #7, #15, #16`):** `3,264`.
- **Native findings (`7,045` total):** `actionlint: 388`, `gitleaks: 0`, `octoscan: 0`, `poutine: 393`, `scharf: 967`, `scorecard: 1,548`, `semgrep: 1,108`, `zizmor: 2,641`.
- **Existing `finding_sample_item`:** `180` (Exp `#7` only); **`finding_label`:** `0`.
- **Matches Batch 3 independent audit:** Exact match across every count.

---

## 5. Candidate Discovery Methodology

- Used the existing `2,722`-row / `388`-repo `sparkrew_workflow_diversity_features.csv` catalog and `part_b_licence_decisions.json` (`15` previously checked repos, `373` unverified repos).
- Selected `25` additional unverified repositories using **round-robin organization diversity** prioritized by workflow count within the unauthenticated `60/hr` GitHub API budget (`2` core API calls per repo + `raw.githubusercontent.com` pinned `LICENSE` & workflow fetch, `0` YAML execution).

---

## 6. Repository & Organization Distribution (`243` Import-Ready)

- **Organizations (`11`):** `microsoft` (`38`), `aws` (`31`), `google` (`30`), `IBM` (`24`), `NVIDIA` (`24`), `apple` (`24`), `Azure` (`23`), `Tencent` (`20`), `awslabs` (`19`), `facebookresearch` (`9`), `cisco` (`1`).
- **Repositories (`19`):** `google/cpu_features` (`22`), `microsoft/promptflow` (`22`), `aws/s2n-tls` (`20`), `awslabs/mcp` (`19`), `apple/swift-nio` (`17`), `microsoft/retina` (`16`), `Azure/bicep` (`13`), `IBM/sarama` (`13`), `NVIDIA/k8s-device-plugin` (`13`), `Tencent/tdesign-vue-next` (`12`), `IBM/mcp-context-forge` (`11`), `NVIDIA/cuda-python` (`11`), `aws/aws-sdk-java-v2` (`11`), `Azure/azure-cli` (`10`), `facebookresearch/faiss` (`9`), `Tencent/tdesign` (`8`), `google/adk-python` (`8`), `apple/container` (`7`), `cisco/ChezScheme` (`1`).

---

## 7. Licence Verification Results

Recorded in `data/corpus/manifests/part_b_step2_licence_evidence_register.json`:
- **Total catalog repositories:** `388`
- **Previously checked:** `15` (`12` eligible, `3` rejected)
- **Newly checked in Step 2:** `25` (`18` eligible, `7` rejected)
- **Total checked:** `40` (`30` eligible, `10` rejected)
- **Remaining unverified:** `348` (`unverified_api_budget_limit`)
- **Import-ready workflows by licence:** `Apache-2.0` (`140`), `MIT` (`103`). No `NOASSERTION` or unverified repository was admitted.

---

## 8. Pinned Commit Evidence

Every one of the `30` eligible repositories (and all `243` import-ready workflows) has a verified `40`-character `commit_sha`, `default_branch`, GitHub API evidence URL, and pinned-commit `LICENSE` file reference recorded in `part_b_step2_licence_evidence_register.json` and `part_b_step2_candidate_manifest.json`.

---

## 9. Workflow Validation Results

All fetched candidate YAMLs were parsed and validated inertly via `parse_and_extract_workflow_metadata` (`src/gamut/part_b/corpus.py`) without executing any YAML or shell commands:
- **Valid & import-ready:** `243`
- **Invalid YAML / schema-invalid (excluded):** `15`
- **Retrieval failures (`http_404`, excluded):** `124`

---

## 10. Duplicate Detection Results

Performed multi-level duplicate checks against all `411` existing `gamut` Part B rows (`(source_repo, path)` and `normalised_hash`) and within the candidate set (`reports/part_b_step2_duplicate_and_validation_report.md`):
- **Total duplicates excluded:** `411` (including existing corpus `(repo, path)` matches, existing `normalised_hash` matches, and intra-candidate `normalised_hash` duplicates).
- **Import-ready manifest duplicates:** `0` (`243/243` unique `(repo, path)` and `243/243` unique `normalized_yaml_hash`).

---

## 11. Unresolved Local Reference Findings

- Out of `243` import-ready workflows, **`26`** contain unresolved local `./...` action or reusable-workflow references and are explicitly flagged `local_reference_status = "unresolved_local_refs"` (`217` are `self_contained`).

---

## 12. Import-Ready Candidate Totals

- **Import-ready count:** **`243`** workflows in `data/corpus/manifests/part_b_step2_candidate_manifest.json`.

---

## 13. Exclusion Totals & Reasons

All `2,722` catalog rows reconcile exactly (`243 + 411 + 15 + 231 + 1,698 + 124 + 0 = 2,722`):
- `duplicate`: `411`
- `licence_unverified` (`unverified_api_budget_limit`): `1,698`
- `licence_rejected`: `231`
- `retrieval_failed`: `124`
- `invalid`: `15`
- `needs_review`: `0`

---

## 14. Projected Progress Toward ~1,500 Workflows

- **Current verified eligible Part B workflows:** `408`
- **New Step 2 import-ready candidates:** `243`
- **Projected total after Step 3 import:** **`651`**
- **Remaining shortfall to ~1,500:** **`849`** (requires verifying additional repositories from the remaining `348` unverified catalog repos with an authenticated GitHub token or batched API budget, or expanding discovery without relaxing licence/validation rules).

---

## 15. GAP-02 Status

- **Progress:** Reduced unverified catalog repositories from `373/388` to **`348/388`** (`40/388` now verified/rejected).
- **Status:** **OPEN** (not claimed closed; `348` catalog repositories remain licence-unverified).

---

## 16. GAP-03 Exact Definition & Status

From `reports/part_b_batch3_independent_audit_and_gap_closure_report.md` (`L91`):
- **Definition:** *"Standalone `@playwright/test` CLI not installed; browser E2E relies on interactive browser subagent"*
- **Plan Ref:** `§12, §18`
- **Severity:** `Low`
- **Evidence:** `frontend/package.json`
- **Closure Criteria:** *"Optional: install `@playwright/test` and commit repeatable `*.spec.ts` suite (`npx playwright test` pass)"*
- **Status:** **OPEN (NOT IN STEP 2 SCOPE)**.

---

## 17. Tests & Verification Evidence

- **Targeted Unit Tests (`tests/test_part_b_expansion_prep.py`):** `2 passed, 1 warning in 0.59s` (licence verification, `NOASSERTION` rejection, multi-level deduplication, YAML validation, unresolved local refs flagging, manifest reconciliation).
- **Ruff Check:** `ruff check --ignore E501 src/gamut/part_b/expansion_prep.py tests/test_part_b_expansion_prep.py` — **All checks passed!**
- **Manifest Invariant Check (`verify_step2_manifest.py`):** **PASS** (`243/243` unique `(repo, workflow_path)`, `243/243` unique `normalized_yaml_hash`, `243/243` 40-char `commit_sha`, `243/243` local files present, `2,722` row reconciliation exact).
- **Checks Marked `NOT REQUIRED`:**
  - Full backend `pytest` suite, Docker scanner tests, worker E2E test, and frontend TypeScript/Vite build: **NOT REQUIRED** (no API, worker, scanner, schema, or frontend code was modified in Step 2).

---

## 18. Preservation Evidence

Verified via `audit_preservation.py` after all Step 2 work:
- **Protected SHA-256 Hashes (`5/5` MATCH):** `scanners.lock`, `truth/capability.yaml`, `data/bases/part_a_manifest.json`, `data/bases/part_a_v2_manifest.json`, `results/part_a_v2_metrics_e2.json`.
- **Live `gamut` DB Row Counts (unchanged):** `workflow=468`, `case=312`, `variant=1649`, `experiment=18`, `execution=10568`, `finding=14962`, `match=9284`.
- **`/home/gjaya/gamut_github_publication`:** `git status --short` clean (untouched).

---

## 19. Remaining Limitations

1. **Shortfall to ~1,500 target:** `408 + 243 = 651` projected eligible workflows leaves a `849`-workflow shortfall because `348/388` catalog repos remain unverified under the unauthenticated `60/hr` GitHub API limit.
2. **AI Provider Unconfigured:** `src/gamut/ai/service.py` has `configured=False` (`NO_OLLAMA`, no `GAMUT_AI_API_KEY`/`GAMUT_AI_MODEL`); owner provisioning is required before executing AI advisory reviews.
3. **`GAP-02` and `GAP-03`:** Both remain open as documented above.

---

## 20. Explicit Step 3 Readiness Decision

**READY FOR CONTROLLED STEP 3 BATCH IMPORT OF `243` VERIFIED WORKFLOWS** (`data/corpus/manifests/part_b_step2_candidate_manifest.json`), pending explicit project-owner authorization. Additional repository licence verification (`GITHUB_TOKEN` or additional API budget) is required only if the owner wishes to close the `849`-workflow shortfall toward `~1,500` prior to or alongside Step 3.
