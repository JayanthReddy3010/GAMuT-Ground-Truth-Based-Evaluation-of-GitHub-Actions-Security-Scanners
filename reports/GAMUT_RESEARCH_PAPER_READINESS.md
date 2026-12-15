# GAMuT — Research-Paper Readiness Assessment & Proposed Structure

**Date:** 2026-12-15
**Plan Reference:** `§§2, 6, 8, 10, 22, 26, 27` of `GAMuT_Final_Implementation_Plan_improved.md`

---

## 1. Research Questions & Validity Assessment

| RQ | Plan Question | Implemented Methodology & Evidence | Can It Be Answered? | Binding Qualifications (`§22`) |
|---|---|---|---|---|
| **RQ1** | How well do 8 pinned CI/CD scanners detect 5 seeded weakness classes on hardened workflows? | `part_a_v2` (`57` bases, `300` cases, `7,200` execs, `9,284` matches, `4` tolerances, Wilson + cluster-bootstrap CIs, `0` spurious twin detections) | **Yes (with documented limitations)** | Synthetic mutants (not CVEs); canonical ceiling effect; `DEF-05` frozen `T1` spans (`105` simulated shifts); `§6.10` single-author + advisory AI audit (no human kappa) |
| **RQ2** | What do the 8 scanners report on a real-world corpus (coverage, volume, agreement, runtime, precision)? | `Exp #21` (`650` eligible `MIT`/`Apache-2.0` workflows, `5,200` execs, `10,158` findings, `156` unresolved local refs, `358/358` raw hashes verified) | **Partially** | Volume, coverage, Jaccard agreement & runtime are fully supported; **finding-level precision is NOT estimable** (`finding_label = 0`; `180`-finding Gemini review is advisory only with `81` API failures); `650` vs `~1,500` target |
| **RQ3** | Robustness variants & optional LLM baseline (`§6.11`, `§21`) | Explicitly deferred per `§21` | **Not yet (Deferred)** | Out of scope for current acceptance |

---

## 2. Availability of Required Paper Components

| Paper Component | Status | Exact Evidence / Source |
|---|---|---|
| Research problem & motivation | **Available** | Plan `§§1–2`, `reports/gamut_final_research_report.md` |
| Research questions (RQ1, RQ2; RQ3 deferred) | **Available** | Plan `§2` |
| Related work | **Missing (To Write)** | Literature review & citations must be authored for the paper |
| Dataset & provenance (`part_a_v2`, `650` Part B workflows) | **Available** | `data/bases/part_a_v2_manifest.json`, `part_b_step3_ingest_manifest.json`, `part_b_gap02_licence_evidence_register.json` |
| Mutation & validation methodology | **Available** | `src/gamut/mutate/`, `src/gamut/harden/`, `src/gamut/validate/` |
| Scanner configuration & capability table | **Available** | `scanners.lock`, `truth/capability.yaml`, `truth/rule_mappings/` |
| Evaluation formulas & statistical analysis | **Available** | `results/part_a_v2_metrics_e2.json`, `src/gamut/metrics/` |
| Benchmark & corpus results | **Available** | `Exp #3` (`9,284` matches) & `Exp #21` (`10,158` findings) |
| AI advisory methodology & Part C safeguards | **Available** | `docs/part_b_ai_assisted_finding_review_methodology_amendment.md`, `src/gamut/ai/` |
| Threats to validity & ethical disclosure | **Available** | Plan `§§22, 26`, `part_a_final_acceptance_report.md`, `part_b_part_c_complete_acceptance_report.md` |
| Reproducibility package | **Available** | `docs/REPRODUCIBILITY.md`, `docs/DEMO_GUIDE.md`, `results/part_a_disc01_missing_evidence_inventory.json` |
| Camera-ready figures & tables | **Partial** | Data exists in JSON/DB; publication-grade plots/LaTeX tables to be generated |

---

## 3. Proposed Research-Paper Structure

1. **Introduction & Motivation** (CI/CD workflow supply-chain risks; gap between synthetic benchmarks and native corpus scans).
2. **Threat Model & Weakness Taxonomy** (`§7` 5 core classes; `§25` cross-file unresolved-ref handling).
3. **Methodology — Part A Controlled Benchmark** (`57` bases, `14` operators, hardening + safe-twin controls, differential matching across `4` tolerances, Wilson + cluster-bootstrap CIs, `§6.10` audit deviation disclosure).
4. **Methodology — Part B Real-World Corpus & Advisory AI** (`650` `MIT`/`Apache-2.0` workflows, `GAP-02` shortfall disclosure, `Exp #21` execution, `part_b_amendment_2026_12_15` advisory protocol vs absent human `finding_label`).
5. **Part C Interactive Lab & Constrained AI Analysis** (`UNTRUSTED_DATA_JSON=`, `verify_narrative_numbers`, deterministic SQL filters, exploratory clustering).
6. **Empirical Results (RQ1 & RQ2)** (Part A recall/tolerance sensitivity + `DEF-05` disclosure; Part B volume, coverage, Jaccard agreement, runtime, and `99/180` advisory breakdown without claiming human precision).
7. **Threats to Validity (`§22`), Ethics (`§26`), and Reproducibility** (all `11+` threats, prohibited claims, `scanners.lock` + SHA-256 evidence).
8. **Conclusion & Future Work** (`RQ3` robustness variants, independent `R1`/`R2` human labelling for Part A/B kappa, authenticated corpus expansion to `~1,500`).
