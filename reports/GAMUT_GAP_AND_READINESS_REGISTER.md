# GAMuT — Open Gap Register & UI Polishing Readiness Baseline

**Date:** 2026-12-15
**Cross-Reference:** [GAMUT_COMPLETE_IMPLEMENTATION_AUDIT.md](file:///home/gjaya/gamut/reports/GAMUT_COMPLETE_IMPLEMENTATION_AUDIT.md), [GAMUT_PLAN_COMPLIANCE_MATRIX.md](file:///home/gjaya/gamut/reports/GAMUT_PLAN_COMPLIANCE_MATRIX.md)

---

## 1. Prioritized Gap Register (Separated by Category A–G)

| ID | Category | Description | Plan Section | Severity | Status | Evidence | Blocks UI Demo? | Blocks Paper? | Blocks Pub? | Recommended Next Action | Auth Req? |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **GAP-A1** | **A. Impl Defect** | Live `gamut` SQL triggers (`triggers.sql` §6 `DEF-01`) not yet deployed (`gamut_test` only) | `§6.8` | Medium | Open (Pending Auth) | `audit_preservation.py` (`_gamut_normalise_match_path: MISSING` on `gamut`) | No | No | No | Deploy `triggers.sql` §6 to `gamut` if needed | Yes |
| **GAP-A2** | **A. Impl Defect** | Phase 8 Alembic migrations (`c3f9a12d4e80`, `d4a1b2c3e5f6`) not applied to live `gamut` (`e5f6a7b8c9d0` current) | `§8.4–8.5` | Low/Med | Open (Intentional) | `part_b_step5_ai_advisory_review_report.md` (`promotion_audit_log: NULL` on `gamut`) | Only live Lab upload delete/promote | No | No | Apply merge `f1a2b3c4d5e6` to `gamut` only when Lab writes are enabled | Yes |
| **GAP-B1** | **B. Method Deviation** | Part A `R1`/`R2` independent human reviewers unavailable; no human Cohen's kappa | `§6.10`, `§27.1` | **High** | Open (Documented) | `docs/phase5_protocol_addendum_v1.md` (`60/60` single-author + AI) | No | No (if disclosed) | Must disclose | Disclose in paper or recruit `R1`/`R2` | Yes (humans) |
| **GAP-B2** | **B. Method Deviation** | Part B `finding_label = 0`; AI advisory (`99` ok / `81` failed) cannot substitute for human precision/kappa | `§8.3`, `§27.2` | **High** | Open (Documented) | `gamut.finding_label` (`0`), `ai_advisory_assessment` (`180`) | No | Qualifies RQ2 | Must disclose | Disclose non-equivalence or run human `R1`/`R2` | Yes (humans) |
| **GAP-C1** | **C. Dataset Limit** | Part B corpus has `650` eligible workflows vs `~1,500` target (`320` repos rate-limited) | `§8.3` | Medium | Open (`GAP-02`) | `part_b_gap02_licence_evidence_register.json` (`850` shortfall) | No | No (if disclosed) | No | Disclose shortfall or run authenticated fetch | Yes |
| **GAP-C2** | **C. Dataset Limit** | `25/25` historical `Exp #3` `T1` cases retain frozen `DEF-05` spans (`<=49` lines; `105` simulated shifts) | `§6.5`, `§22` | Medium | Frozen Baseline | `docs/phase5_v2_matching_and_sensitivity_report.md` | No | No (must disclose) | No | Report sensitivity disclosure in paper | No |
| **GAP-D1** | **D. Missing Verif** | Live Docker scanner suites (`test_phase1_probes.py`, `test_phase3_real_scanners.py`) not run in latest cycle | `§18` | Low | Unverified Recently | `part_a_final_acceptance_report.md` (`2` deselected) | No | No | No | Optional Docker smoke run | Yes |
| **GAP-D2** | **D. Missing Verif** | Live external AI provider calls (`POST /api/v1/ai/*`) not run in latest cycle (`ai_call = 0` in `gamut`) | `§10`, `§18` | Low | Mock-Tested Only | `tests/test_phase9_ai_insights.py` (`38` passed mocked) | Optional live demo | No | No | Optional live AI demo smoke test | Yes |
| **GAP-E1** | **E. UI Usability** | Visual polish, spacing, responsive layout & explicit inline methodology/deviation badges across all tabs | `§15` | Low/Med | Pending UI Polish | `App.tsx`, `styles.css`, 8 tab components | Pre-demo polish | No | No | Execute authorized UI polishing phase | Yes |
| **GAP-F1** | **F. Prod Readiness** | Dev Vite server + `gamut_app` local setup; no production reverse proxy / TLS / auth layer | `§12`, `§16` | Low | Local Demo Only | `README.md`, `docs/SETUP_GUIDE.md` | No (local demo) | No | N/A | Out of scope for local research demo | Yes |
| **GAP-G1** | **G. Paper Reqs** | Related work, final camera-ready figures/tables, and consolidated manuscript not yet written | `§22` | Medium | Pending Paper Stage | [GAMUT_RESEARCH_PAPER_READINESS.md](file:///home/gjaya/gamut/reports/GAMUT_RESEARCH_PAPER_READINESS.md) | No | Yes | Yes | Draft paper after UI polish & Claude review | Yes |

---

## 2. UI Polishing Readiness Baseline (§15 Seven Areas + `v1 vs v2`)

All 7 `§15` areas (plus the implemented `v1 vs v2` tab = `8` tabs in `frontend/src/App.tsx`) build cleanly (`tsc --noEmit && vite build`, `✓ 41 modules transformed`, `✓ built in 634ms`) and require **zero backend API changes** for presentation polishing:

1. **Guide (`GuideTab.tsx`):** Functional methodology & capability legend; polish typography hierarchy and quick-jump cards.
2. **Benchmark (Part A) (`BenchmarkPartATab.tsx`, `YamlCompareViewer.tsx`):** Master-detail case browser with tolerance switcher & YAML diff; polish split-pane responsiveness and `DEF-05` `T1` span badge clarity.
3. **Scanners (`ScannersTab.tsx`):** Capability heatmap, Wilson/cluster CIs (`replicates=1000`), runtime & Jaccard; polish chart/table density and `N/A` cell styling.
4. **Audit & Quality (`AuditQualityTab.tsx`):** Displays 60-case sample & single-author deviation; polish prominent `§6.10` deviation callout (ensuring no kappa is implied).
5. *(Enhancement)* **v1 vs v2 (`V1VsV2Tab.tsx`):** Manifest lineage comparison; polish responsive table layout.
6. **Corpus (Part B) (`CorpusPartBTab.tsx`):** Paginated 650-workflow explorer with `PART_B_CAPTION` and unresolved-ref warnings (`156` valid); polish filter bar, `Exp #21` badge visibility, and `finding_label = 0` / AI advisory non-equivalence banner.
7. **Lab & Uploads (`LabTab.tsx`):** Case/operator preview, custom edits, sandboxed uploads, `WorkerManager` async scans; polish job-status polling feedback and empty/error states.
8. **AI Insights (`AiInsightsTab.tsx`):** All 5 AI tools (`narrative`, `why-missed`, `filter`, `cluster` with `PBC-03` labels, `mapping-draft`); polish card spacing, `number_check` badge prominence, and unassigned-finding display.
