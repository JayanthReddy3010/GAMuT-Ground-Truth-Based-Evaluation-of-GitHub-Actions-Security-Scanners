# GAMuT — Batch 3 & Combined Part B Independent Audit and Gap-Closure Report

**Repository:** `/home/gjaya/gamut` (branch `master` @ `97b8857`)
**Publication Repo (Untouched):** `/home/gjaya/gamut_github_publication` (`master` @ `53ecafa`)
**Sole Authoritative Plan:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md`
**Audit Type:** Strictly Read-Only Independent Verification

---

## A. Executive Verdict

**Overall Audit Verdict:** **PASS WITH DOCUMENTED LIMITATIONS**
**Experiment #16 Verdict:** **PASS**
**Combined Part B Verdict:** **PASS WITH DOCUMENTED LIMITATIONS**

All `2,400` canonical executions in Experiment `#16`, all `5,466` Experiment `#16` native findings, all `69/69` raw SHA-256 evidence files in `data/runs/exp_16/`, and all `3,264` combined canonical Part B executions (`7,045` combined findings across Experiments `#7`, `#15`, `#16`) reconcile exactly against live `gamut` PostgreSQL records and API responses. The primary outstanding research gap is **§27.2 Human Finding-Label Review** (`0` genuine human labels submitted; precision and Wilson 95% CIs remain `null`).

---

## B. Independent Audit Matrix

| Area | Plan section | Expected | Observed | Evidence | Verdict |
|---|---|---|---|---|---|
| **Baseline & Preservation** | §17, §0 | `gamut` DB, `5/5` SHA-256 hashes, `Exp #3` (`7,200`), `Exp #7` (`702`=`624+78`), `Exp #15` (`240`), pub repo untouched | `5/5` SHA-256 MATCH; `Exp #3=7200`, `Exp #7=(702,624,78)`, `Exp #15=240`; `gamut` triggers unchanged; pub repo clean `@ 53ecafa` | `audit_preservation.py`, `independent_audit_batch3.py`, `git -C ... status` | **VERIFIED** |
| **Experiment #16 (Batch 3)** | §8.1–8.2, §24 | `300` WFs (`186–485`), `2,400` canon execs (`1,258` wf, `1,142` zf, `0` fail/TO/unsup/dups), `5,466` findings, `69/69` SHA-256 files | Exact match on all counts (`0` orphan FKs, `0` zf-with-findings, `69/69` files match all `67` DB hashes) | `independent_audit_batch3.py` against `gamut` & `data/runs/exp_16/` | **VERIFIED** |
| **Combined Part B** | §8.3, §7 | `411` imported WFs (`408` eligible, `3` invalid), `3,264` canon execs, `78` noncanon (`Exp #7`), `7,045` findings | Exact match across DB, `/api/v1/corpus/overview`, and UI (`408/408` per scanner, `0` failed) | `independent_audit_batch3.py`, live API `200 OK` | **VERIFIED** |
| **Provenance, Licences & Dedup** | §8.1, §9, §25.4 | Full §8.1 provenance, verified `MIT`/`Apache-2.0` at pinned commits, `0` Part B norm dups, `has_unresolved_local_refs` flagged | `prov_missing=0` across `411` WFs; `12` permissive repos (`3` rejected `NOASSERTION`, `373` unverified); `408` unique norm hashes; `130` eligible + `3` invalid = `133` unresolved refs | `independent_audit_batch3.py`, `part_b_licence_decisions.json` | **VERIFIED** (373 catalog repos unverified) |
| **Scanner Config** | §5, §8.2, §24 | `8` pinned scanners (`scanners.lock`), `scharf` fallback documented, raw outputs saved, secret redaction | `8` pinned versions/digests match DB; `scharf` documented; `normalise.py` redacts secrets; `69/69` raw JSONs retained | `scanners.lock`, `gamut` `scanner` table, `normalise.py` | **VERIFIED** (Docker tests not re-run in this audit) |
| **Backend & API** | §23.1–23.4, §26.2 | Paginated/bounded Part B APIs, no GET scans, no Part B recall/accuracy, aggregate public exports | All `8` Part B endpoints `200 OK`; `/exports/json` & `/csv` aggregate-only (`§26.2`) | Live `httpx` GET checks against `127.0.0.1:8000` | **VERIFIED** |
| **Frontend & Browser** | §15, §11 | `1440×900`, `768×900`, `390×844`, `0` console/HTTP errors, `0` overflow, mandatory caption | Verified in Stage F/G browser subagent (`0` console, `0` HTTP `>=400`, `hScrolled: false` on all 3 viewports) | Browser evidence (`final_step_127.png`), `tsc`/`vite build` (`760ms`) | **VERIFIED** (Playwright CLI unavailable) |
| **Human Finding-Label Sample** | §27.2 | ~`30`/scanner stratified, 2 reviewers, kappa, R3 adjudication, Wilson 95% CI | `180` items (`6×30`, `gitleaks=0`, `octoscan=0` findings) from Exp `#7` only; **`0` human labels** (`finding_label=0`); precision `null` | `independent_audit_batch3.py` (`finding_sample_item`, `finding_label`) | **PARTIAL** (sample exists for 6/8 scanners; 0 labels) |

---

## C. Experiment #16 Reconciliation

- **Experiment ID / Manifest Hash:** `16` / `366006bf776c5b078a0432d4e8cd3befdfadf6bf43a9e445181621fabfa8fe5a`
- **Workflows:** `300` (`IDs 186–485`, `dataset_id='part_b_batch3'`, `all_valid=True`, `85` `has_unresolved_local_refs=True`, `0` missing provenance fields).
- **Execution Totals:** `2,400` canonical (`1,258` `completed_with_findings`, `1,142` `completed_zero_findings`, `0` `failed`, `0` `timed_out`, `0` `unsupported`, `0` noncanonical, `0` duplicates, `0` orphan finding FKs, `0` zero-finding executions with findings).
- **Per-Scanner Breakdown (`300` execs each):** `actionlint 1.7.12` (`156` wf, `144` zf, `333` findings), `gitleaks 8.30.1` (`0` wf, `300` zf, `0`), `octoscan 0.1.7` (`0` wf, `300` zf, `0`), `poutine 1.1.6` (`168` wf, `132` zf, `295`), `scharf 1.4.2` (`185` wf, `115` zf, `783`), `scorecard 5.7.0` (`255` wf, `45` zf, `1,270`), `semgrep 1.188.0` (`204` wf, `96` zf, `848`), `zizmor 1.33.1` (`290` wf, `10` zf, `1,937`). **Total: `5,466` findings.**
- **Raw Evidence:** `69 / 69` JSON files in `data/runs/exp_16/` verified (`sha256_match = True`, covering all `67` distinct DB hashes, `0` missing, `0` mismatches).

---

## D. Combined Part B Reconciliation (`Exp #7 + #15 + #16`)

- **Workflows (`workflow WHERE part='B'`):** `411` total = `408` eligible unique (`408` distinct `normalised_hash` and `file_hash`, `0` duplicates) + `3` invalid/excluded (`#137`, `#141`, `#153`). Unresolved local references: **`130` eligible** + **`3` invalid** = **`133` total** (Overview counts all `133`).
- **Executions:** Exp `#7`: `624` canonical + `78` noncanonical (superseded `octoscan` attempt-1 failures); Exp `#15`: `240` canonical + `0` noncanonical; Exp `#16`: `2,400` canonical + `0` noncanonical. **Total: `3,264` canonical (`408/408` per scanner, `0` failed), `78` noncanonical.**
- **Combined Native Findings (`7,045` total):** `actionlint 388`, `gitleaks 0`, `octoscan 0`, `poutine 393`, `scharf 967`, `scorecard 1,548`, `semgrep 1,108`, `zizmor 2,641`.

---

## E. Corpus Quality

- **Provenance Completeness:** `0` missing required `§8.1` provenance fields across all `411` Part B rows (`source_repo`, `path`, `commit_sha`, `file_hash`, `normalised_hash`, `licence`, `dataset_id`, `import_method`).
- **Licences:** `15` of `388` catalog repos checked in `part_b_licence_decisions.json` (`12` verified `MIT`/`Apache-2.0` at pinned commits; `3` excluded `NOASSERTION`); `373` catalog repos remain unverified (`unverified_api_budget_limit`).
- **Duplicates & Exclusions:** `0` exact/normalised duplicates in `gamut`; `3` invalid YAML/schema workflows excluded (`#137`, `#141`, `#153`).
- **Unresolved Local References (`§25.4`):** `130` eligible workflows flagged `has_unresolved_local_refs=True` (plus `3` invalid = `133`); original YAML preserved; dashboard displays incomplete-context warnings.

---

## F. Human-Label Gap (`§27.2`)

- **Current Genuine Human Labels:** **`0`** (`finding_label` count = `0`).
- **Sample Status:** `180` items in `finding_sample_item` (`30` each for `actionlint`, `poutine`, `scharf`, `scorecard`, `semgrep`, `zizmor`, seeded from Exp `#7`); `gitleaks` and `octoscan` have `0` findings across all `408` eligible workflows and therefore cannot populate a 30-finding precision sample.
- **`§27.2` Compliance:** **Not yet satisfied.** Precision estimates and Wilson 95% CIs remain `null` and withheld in the API/UI. Two independent human reviewers (`R1`, `R2`) and an adjudicator (`R3`) are required, plus refreshing/extending the sample if Batch 2/3 findings (`Exp #15`, `#16`) are to be represented.

---

## G. Technical Quality

- **Scanner Config:** `8` locked scanners match `scanners.lock`; `scharf` (`1.4.2`) fallback for `frizbee` remains documented.
- **Backend/API & Frontend:** All `8` Part B GET endpoints verified (`200 OK`, aggregate-only public exports per `§26.2`, no Part B recall/accuracy).
- **Tests & Limitations:** Prior to this read-only audit, non-Docker pytest (`155 passed, 2 deselected`), Ruff (`All checks passed!`), frontend `tsc`/`vite build` (`760ms`), and browser verification (`1440×900`, `768×900`, `390×844`) passed. **Not run:** Docker probe/scanner tests (`tests/test_phase1_probes.py`, `tests/test_phase3_real_scanners.py`) and standalone `@playwright/test` CLI (not installed in WSL).

---

## H. Preservation

- `5/5` protected SHA-256 hashes **MATCH** (`scanners.lock`, `truth/capability.yaml`, `part_a_manifest.json`, `part_a_v2_manifest.json`, `part_a_v2_metrics_e2.json`).
- `Experiment #3` (`7,200` canonical), `Experiment #7` (`702` total = `624` canonical + `78` noncanonical), `Experiment #15` (`240` canonical), live `gamut` triggers, and `/home/gjaya/gamut_github_publication` (`53ecafa`) remain completely unchanged.

---

## I. Gap-Closure Register

| Gap ID | Gap | Plan section | Severity | Evidence | Required action | Verification required | Approval gate |
|---|---|---|---|---|---|---|---|
| **GAP-01** | `0` genuine human finding labels (`finding_label=0`); `180`-item sample covers Exp `#7` only and excludes `gitleaks`/`octoscan` (`0` findings) | §27.2, §8.3 | **High** | `independent_audit_batch3.py` (`finding_label=0`, `gitleaks=0`, `octoscan=0`) | Conduct `R1`/`R2`/`R3` human labelling (or decide whether to re-draw stratified sample across `Exp #7+#15+#16`), document `0`-finding scanners' N/A precision | `GET /api/v1/finding-labels/summary` kappa + Wilson 95% CIs | Owner + human reviewers |
| **GAP-02** | `373/388` catalog repositories remain licence-unverified | §9, §8.1 | **Medium** | `part_b_licence_decisions.json` (`15` checked, `373` unverified) | Run licence & pinned-commit verification for next candidate repos before any Batch 4 selection | Verified `part_b_licence_decisions.json` entries | Required before Batch 4 |
| **GAP-03** | Standalone `@playwright/test` CLI not installed; browser E2E relies on interactive browser subagent | §12, §18 | **Low** | `frontend/package.json` | Optional: install `@playwright/test` and commit repeatable `*.spec.ts` suite | `npx playwright test` pass | Optional |
| **GAP-04** | Docker scanner integration tests (`2` deselected) not executed in recent cycle | §18, §24 | **Medium** | `pytest -k 'not docker'` (`2` deselected) | Run `tests/test_phase1_probes.py` and `tests/test_phase3_real_scanners.py` on `gamut_test` when authorized | `pytest` Docker tests pass | Owner authorization |
| **GAP-05** | `130` eligible workflows have `has_unresolved_local_refs=True` (`133` incl. `3` invalid) | §25.4 | **Low** | `gamut` `workflow` table | Continue reporting `130` eligible vs `3` invalid unresolved counts separately in paper/reports | Report disclosure check | None |

---

## J. Recommended Next Steps (Ordered Closure Sequence)

1. **Human finding-label review (`GAP-01`):** Decide whether to label the existing `180`-item sample or generate a combined `Exp #7+#15+#16` stratified sample, and complete `R1`/`R2`/`R3` labelling.
2. **Docker test verification (`GAP-04`):** Execute `tests/test_phase1_probes.py` and `tests/test_phase3_real_scanners.py` against `gamut_test`.
3. **Unresolved-reference disclosure (`GAP-05`):** Ensure final paper/reports distinguish `130` eligible vs `3` invalid workflows with `has_unresolved_local_refs=True`.
4. **Licence verification (`GAP-02`):** Only after Steps 1–3, verify licences and pinned commits for additional catalog repositories if Batch 4 is desired.
5. **Optional Playwright CLI (`GAP-03`):** Add repeatable `@playwright/test` E2E specs if required for final reproducibility packaging.

---

## K. Batch 4 Readiness Decision

**Decision:** **NOT READY**

Before requesting separate owner authorization for Batch 4:
1. Address or formally scope **GAP-01** (`§27.2` human finding-label review on the current `408`-workflow Part B corpus).
2. Complete **GAP-02** (verify SPDX licences and pinned commits for the next candidate repositories — only `12` remaining eligible unique workflows exist in the `workflows_batch3_pool` from the `10` already-verified repos).
3. Complete **GAP-04** (run Docker scanner probe/integration tests on `gamut_test`).
