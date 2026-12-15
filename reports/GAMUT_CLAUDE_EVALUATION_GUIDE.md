# GAMuT — Independent Claude Evaluation Guide

**Purpose:** Enable Claude to conduct a rigorous, adversarial, evidence-based evaluation of the GAMuT project against its sole authoritative implementation plan without relying on unverified summaries.

---

## 1. Mandatory Inspection Protocol for Claude

1. **Read the authoritative plan first:** `/mnt/c/Users/gjaya/OneDrive/Desktop/gamut_documentation/GAMuT_Final_Implementation_Plan_improved.md` and verify `sha256sum` equals `67933aa8f828318a718f67e1c2e9eaf14ff94ea4a54a7fab3a2680baf7007590`.
2. **Inspect actual repository files (do not rely solely on reports):**
   - Backend core: `src/gamut/api/{app.py,ai.py,corpus.py,evaluation.py,part_a.py,lab.py,uploads.py}`, `src/gamut/part_b/{metrics.py,batch.py,ai_review.py,sampling.py}`, `src/gamut/ai/{service.py,number_check.py}`, `src/gamut/match/persistence.py`, `src/gamut/mutate/engine.py`, `src/gamut/db/sql/triggers.sql`.
   - Frontend: `frontend/src/App.tsx`, `frontend/src/components/*.tsx`.
   - Frozen artifacts: `scanners.lock`, `truth/capability.yaml`, `data/bases/part_a_v2_manifest.json`, `results/part_a_v2_metrics_e2.json`.
   - Audit & acceptance reports: `reports/GAMUT_COMPLETE_IMPLEMENTATION_AUDIT.md`, `reports/GAMUT_PLAN_COMPLIANCE_MATRIX.md`, `reports/GAMUT_GAP_AND_READINESS_REGISTER.md`, `reports/part_a_final_acceptance_report.md`, `reports/part_a_disc01_raw_evidence_provenance_investigation.md`, `reports/part_b_part_c_complete_acceptance_report.md`.
3. **Do not modify** any source code, DB records, manifests, raw evidence, authoritative plan, or `/home/gjaya/gamut_github_publication`.

---

## 2. Specific Verification Questions Claude Must Answer

1. **Part A Ground Truth & E.2 Reconciliation:** Do `gamut` DB `match` rows (`9,284` total; `whole_step`: `615` `correct_detection`, `301` `missed`, `30` `wrong_location`, `1,138` `unsupported`) reconcile identically with `results/part_a_v2_metrics_e2.json` and `GET /api/v1/metrics/benchmark`?
2. **`DISC-01` Raw Evidence:** Are all `3,113` distinct `raw_output_hash` directories of `Experiment #3` genuinely present and SHA-256 verified under `data/runs/part_a_v2/`?
3. **`PBC-01`–`PBC-04` Remediation:** Does `compute_part_b_metrics(experiment_id=None)` select `Experiment #21` (`650` attempted/scanner, `10,158` findings) without double-counting `#7/#15/#16`? Does `generate_narrative` use `1000` replicates? Does `cluster_findings` enforce deduplicated valid IDs and `unassigned_finding_ids`?
4. **Methodological Deviations:** Are `§6.10`/`§27.1` (no `R1`/`R2` human kappa) and `§8.3`/`§27.2` (`finding_label = 0`, AI advisory non-equivalence) disclosed honestly without overclaiming human validation?
5. **Security & Isolation:** Are `UNTRUSTED_DATA_JSON=` framing, `redact_secrets`, `verify_narrative_numbers`, and `gamut_app` vs `gamut_app_test` isolation intact?
6. **UI & Paper Readiness:** Are the 7 `§15` UI areas (+ `v1 vs v2`) ready for presentation-only UI polishing, and what gaps block research-paper submission?

---

## 3. Required Output Format from Claude

Claude must structure its independent evaluation with:
1. Executive Assessment
2. Plan Compliance Percentage *(only if defensible from explicit row weights)*
3. Phase-Wise Assessment (Phases 0–9 + deferred Phase 10)
4. Requirement-Level Corrections (any row in `GAMUT_PLAN_COMPLIANCE_MATRIX.md` Claude disputes)
5. Methodological Assessment (`§6.10`, `§8.3`, `§22`, `§27`)
6. Data Integrity Assessment (`Exp #3` & `Exp #21` hashes, `gamut` DB isolation)
7. Research Validity Assessment (RQ1, RQ2, RQ3)
8. Critical Gaps
9. Paper-Readiness Verdict
10. Recommended Next Steps
