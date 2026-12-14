# GAMuT — Final Read-Only Phase 5 / Phase 6 Verification Audit

**Audit Scope:** Independent read-only code and evidence audit of the Phase 5 Protocol Addendum, Phase 6 §15 Compliance Remediation, and four Dashboard Enhancements.  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (unmodified).  
**Mode:** Strictly read-only inspection; no source code, tests, manifests, or database rows were modified.

---

## 1. Executive Verdict

**Verdict: `PASS WITH MINOR/MEDIUM OBSERVATIONS` (Recommended for Phase 6 Acceptance with documented disclosures; Phase 5 remains `PARTIAL / DEVIATION` on §6.10 / §27.1 two-independent-human-reviewer criterion).**

All implemented backend endpoints, frontend components, automated backend tests (`gamut_test`), Playwright E2E checks, and v1/v2/Experiment 3 preservation invariants match the claims in the implementation reports, with three concrete code/documentation observations identified below (none of which alter Experiment 3 numbers or invalidate stored evidence).

---

## 2. Requirement-by-Requirement Matrix

| Check | Requirement / Area | Status | Summary of Verified Evidence |
|---|---|---|---|
| **A** | Phase 5 Protocol Addendum | `PASS (with wording note)` | Accurately documents §6.10/§27.1 two-human-reviewer requirement, AI advisory non-equivalence, single-author 60-case examination, `audit = 0`, and missing Cohen's kappa. Minor wording note on "adjudication" (see §5). |
| **B** | Raw-Finding Evidence Modal | `PASS (with report-path note)` | `GET /api/v1/part-a/findings/{finding_id}` returns stored `Finding` + `Execution` SHA-256 provenance and `404` on missing IDs. Finding buttons open `FindingModal` from Part A Level 3 `How it was evaluated` (`evaluation`) subtab and Scanners `Disagreement Explorer`. |
| **C** | Scanner Execution Charts | `PARTIAL` | Runtime quantiles (`min`, `p25`, `median`, `p75`, `p95`, `max`) and capability heatmap are accurate. Execution status bars use `total_executions` as denominator, which is exact (`900/900`) for Experiment 3 (`0` unsupported/skipped/incomplete), **but** omit `unsupported`, `skipped`, and `incomplete` segments/labels without UI disclosure (see §6). |
| **D** | Audit & Data Quality Tab | `PASS` | `AuditQualityTab.tsx` + `GET /api/v1/part-a/audit-quality` accurately display deviation banner, v1 (`312` frozen) & v2 (`300` accepted, `12` excluded) counts, validation status, AI advisory flags, and `two_independent_human_reviewers_established: false` / `cohens_kappa_established: false`. |
| **E** | v1 vs v2 Comparison | `PASS` | `V1VsV2Tab.tsx` + `GET /api/v1/part-a/v1-vs-v2` read all 4 preserved JSON files read-only (`metrics_by_tolerance[tol]`), render `"N/A"` for missing/non-evaluable cells (never `0`), and display `comparability_note` without significance claims. |
| **F** | Reproducibility Manifest | `PASS (with minor note)` | `GET /api/v1/part-a/reproducibility-manifest` exports Experiment `3` metadata, 8 scanner digests, artifact hashes, Alembic revisions/migration filenames, and external dependency notice. Minor: `uv.lock` hash is not in `artifact_hashes`. |
| **G** | Scanner-Disagreement Explorer | `PASS` | `GET /api/v1/part-a/disagreements` excludes `unsupported` and `failed_or_timed_out`, filters `review_status == "accepted"`, supports `class` filter + pagination, links to `FindingModal` and Part A case detail, and keeps Part A/B separated with no rankings. |
| **H** | Automated Verification | `PASS` | `tsc --noEmit && vite build` (`0` errors), `pytest` on `gamut_test` (`5 passed`), and Playwright E2E (`PHASE6_PLAYWRIGHT_PASS`) all have directly observed execution evidence (see §7). |
| **I** | Preservation | `PASS` | All v1, v2, Checkpoint F/G SHA-256 hashes and `gamut` PostgreSQL row counts match exact expected baselines (see §8). |

---

## 3. Exact Source Files & Functions Inspected

- **Backend:** `src/gamut/api/part_a.py`
  - `get_part_a_case_detail` (`L208–L315`)
  - `get_part_a_finding_detail` (`L476–L518`)
  - `get_part_a_audit_quality` (`L521–L573`)
  - `get_part_a_v1_vs_v2` (`L576–L625`)
  - `get_part_a_reproducibility_manifest` (`L628–L715`)
  - `get_part_a_disagreements` (`L718–L809`)
  - `get_part_a_scanner_execution_stats` (`L812–L864`)
- **Frontend:**
  - `frontend/src/App.tsx` (`handleOpenCase`, 6 top-level tabs)
  - `frontend/src/components/FindingModal.tsx` (`FindingModal`, `data-testid="finding-evidence-modal"`)
  - `frontend/src/components/BenchmarkPartATab.tsx` (Reproducibility Manifest link `L141`, Level 3 `scanners` `L290–L306`, `evaluation` finding buttons `L316–L337`, `FindingModal` `L369`)
  - `frontend/src/components/ScannersTab.tsx` (`capability-heatmap` `L102–L119`, `recall-dot-plot` `L122–L155`, `disagreement-explorer` `L171–L233`, `runtime-boxplot` `L236–L265`, `status-bars` `L267–L288`, `scanners-part-b-section` `L294–L315`)
  - `frontend/src/components/AuditQualityTab.tsx` (`audit-deviation-banner`, KPI grid, verified-vs-limitations table, excluded cases table)
  - `frontend/src/components/V1VsV2Tab.tsx` (`v1-v2-note`, `fmt` returning `"N/A"` for missing/non-evaluable)
- **Protocol & Reports:**
  - `docs/phase5_protocol_addendum_v1.md`
  - `docs/phase5_protocol_addendum_implementation_report.md`
  - `docs/phase6_compliance_remediation_report.md`
  - `docs/dashboard_enhancements_implementation_report.md`
  - `docs/phase6_final_acceptance_report.md`
- **Tests:**
  - `tests/test_phase6_dashboard_api.py`
  - `tests/test_phase5_part_b.py`
  - `C:\Users\gjaya\.gemini\antigravity\brain\9035fa29-f676-4d4c-adb0-aa8c7a0dd8cf\scratch\playwright_phase6_e2e.cjs`

---

## 4. Findings (Severity & Evidence)

1. **[MEDIUM] Execution-Status Stacked Bars Omit Non-Completed/Non-Error Categories Without Disclosure (`ScannersTab.tsx` `L267–L288`):**
   - `get_part_a_scanner_execution_stats` returns 7 status counts (`completed_with_findings`, `completed_zero_findings`, `unsupported`, `skipped`, `failed`, `timed_out`, `incomplete`) plus `total_executions`.
   - `ScannersTab.tsx` uses `tot = Math.max(1, Number(e.total_executions || 1))` as the bar-width denominator, but renders only 3 segments (`wf`, `zf`, `err = failed + timed_out`) and prints `{wf}/{zf}/{err}` without disclosing that `unsupported`, `skipped`, and `incomplete` are omitted.
   - **Impact on Experiment 3:** `0` numeric distortion (verified via read-only SQL that all 7,200 canonical Experiment 3 rows are `completed_with_findings` or `completed_zero_findings`). **Impact on future experiments:** would leave an unexplained right-hand bar gap and non-summing label if `unsupported`/`skipped`/`incomplete` > 0.
2. **[LOW] Report Location Inaccuracy for Part A Finding Buttons (`phase6_compliance_remediation_report.md`):**
   - The report states finding ID buttons were wired in Benchmark (Part A) Level 3 `Scanners` subtab. In `BenchmarkPartATab.tsx`, the clickable `#finding_id` buttons are actually in the Level 3 **`How it was evaluated`** (`evaluation`) subtab (`L321–L333`), while the `Scanners` subtab (`L290–L306`) shows status/outcome/runtime only.
3. **[LOW] `uv.lock` Hash Not Listed in `artifact_hashes` (`src/gamut/api/part_a.py` `L668–L680`):**
   - `reproducibility_note` explicitly states `uv.lock` is required for full reproduction, but `artifact_hashes` does not include `_file_sha256("uv.lock")`.

---

## 5. Protocol Wording Concerns

- In `docs/phase5_protocol_addendum_v1.md` (`L38`, mirroring the mandatory disclosure in `results/phase5_single_author_review_decisions.json`), the phrase `"single-author human examination and adjudication"` uses the word `"adjudication"`.
- Although Sections 1–3 of the addendum clearly state that `R1`/`R2`/`R3` were never staffed and `audit = 0`, an external reader skimming only the banner could misinterpret `"adjudication"` as formal `R3` resolution between independent human reviewers.
- **Recommendation (non-blocking):** In any future addendum revision, clarify parenthetically that `"adjudication"` refers solely to the project owner's single-author resolution of advisory AI flags, not `R3` resolution of independent human reviewers.

---

## 6. Execution-Status Chart Denominator Analysis (Experiment 3 Verified)

Read-only query on `gamut` (`WHERE experiment_id = 3 AND is_canonical = true`):

| Scanner | `completed_with_findings` | `completed_zero_findings` | `unsupported` / `skipped` / `failed` / `timed_out` / `incomplete` | Total (`total_executions`) |
|---|---:|---:|---:|---:|
| `actionlint` | 122 | 778 | 0 | 900 |
| `gitleaks` | 42 | 858 | 0 | 900 |
| `octoscan` | 254 | 646 | 0 | 900 |
| `poutine` | 209 | 691 | 0 | 900 |
| `scharf` | 366 | 534 | 0 | 900 |
| `scorecard` | 534 | 366 | 0 | 900 |
| `semgrep` | 417 | 483 | 0 | 900 |
| `zizmor` | 793 | 107 | 0 | 900 |
| **Total** | **2,737** | **4,463** | **0** | **7,200** |

The visual denominator (`total_executions = 900` per scanner) includes all canonical executions, and `wf + zf + err == 900` for every scanner in Experiment 3.

---

## 7. Test Evidence Assessment

- **Executed with directly observed output:**
  - `cmd /c "pushd \\wsl$\Ubuntu\home\gjaya\gamut\frontend && npm run build && popd"`: `tsc --noEmit && vite build` exited `0` (`38 modules transformed`, `dist/` built in `925ms`).
  - `pytest tests/test_phase6_dashboard_api.py tests/test_phase5_part_b.py -v` (isolated `gamut_test` DB): **`5 passed`** (`0` failed, `0` skipped) — covers `/guide-summary`, `/workflows`, `/workflows/{id}/cases`, `/cases/{id}/detail` (all 5 tabs), `/exports/{json,csv}`, `/findings/{id}` (`200` and `404`), `/audit-quality`, `/v1-vs-v2`, `/reproducibility-manifest`, `/disagreements`, `/scanner-execution-stats`, and all 4 Part B tests.
  - Playwright E2E (`playwright_phase6_e2e.cjs` against `vite preview` + read-only FastAPI on `gamut`): **`PHASE6_PLAYWRIGHT_PASS`** (`0` console/page errors; verified Guide, Guided Tour, Part A 3-level drill-down, Reproducibility Manifest `200`, Scanners heatmap/dot-plot/runtime box plot/status bars/disagreement explorer/finding modal, Audit & Quality tab, v1 vs v2 tab, and Corpus Part B tab).
- **Note on test coverage:** `test_phase6_dashboard_api.py` uses synthetic `gamut_test` fixture rows (`1` finding, `3` executions for `zizmor`); full 7,200-row Experiment 3 rendering was verified via Playwright E2E against read-only `gamut`.

---

## 8. Preservation Verification (Read-Only)

- **Protected File SHA-256 Checksums (verified intact):**
  - `data/bases/part_a_manifest.json`: `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`
  - `data/audit/part_a_audit_sample.json`: `1624f3ab545c497f4975ec4e0e338fb5a95d85f89f19e4daae273d6912a4f7bc`
  - `results/part_a_metrics.json`: `cbfd833aea6641c7e7b6253a7abbeeb41e85e68ac72ce2248db9438f8c487e15`
  - `results/part_a_metrics_corrected.json`: `c31844d8a39da5870e2ef60fb9d6deb7f7930c06f0decee7b7847d875a28aecd`
  - `results/part_a_execution_summary.json`: `1a42ef0e50a8bfc370a53fb33ee62f6726c51e5e8ca3f5f1ad8ed016805f52a3`
  - `results/part_a_execution_summary_corrected.json`: `daa812904ae4742b228564784de031ec2041878d675018ff45cdda67e5f564ee`
  - `scanners.lock`: `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81`
  - `truth/capability.yaml`: `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d`
  - `data/bases/part_a_v2_manifest.json`: `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b`
  - `results/part_a_v2_metrics_e2.json`: `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c`
  - `results/phase5_single_author_review_decisions.json`: `e3227c107c8b3749cff0089ac7ad5cb85a2fa0d068e404458121e804eb14f4d4`
- **`gamut` PostgreSQL Row Counts (verified read-only):**
  - `workflow`: `57`, `case`: `300`, `variant`: `1200`, `experiment`: `1`, `execution`: `7200`, `finding`: `7877`, `match`: `9284`, `audit`: `0`, `finding_label`: `0`, `job`: `7200`.

---

## 9. Recommended Corrections (Do Not Apply Without Owner Authorization)

1. **`ScannersTab.tsx` (`status-bars`):** Render a fourth `"other (unsupported/skipped/incomplete)"` bar segment (or explicitly display `unsupported + skipped + incomplete` in a legend and label) so future experiments with non-zero skipped/unsupported/incomplete runs cannot appear silently truncated.
2. **`docs/phase5_protocol_addendum_v1.md`:** Add a one-line parenthetical clarifying that `"adjudication"` refers to single-author resolution of advisory AI flags rather than `R3` independent-reviewer adjudication.
3. **`src/gamut/api/part_a.py` (`get_part_a_reproducibility_manifest`):** Optionally add `"uv.lock": _file_sha256("uv.lock")` to `artifact_hashes`.
4. **`docs/phase6_compliance_remediation_report.md`:** Optionally correct `"Level 3 Scanners subtab"` to `"Level 3 How it was evaluated (evaluation) subtab"`.

---

## 10. Final Phase 6 Acceptance Recommendation

**Recommend Acceptance of Phase 6** (with the minor/medium UI & documentation polish items above tracked as optional non-blocking follow-ups), while keeping the Phase 5 §6.10 / §27.1 two-independent-human-reviewer deviation permanently disclosed as `PARTIAL / DEVIATION`. Do not begin Phase 8 or Phase 9 without explicit owner authorization.
