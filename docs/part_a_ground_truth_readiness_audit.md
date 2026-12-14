# GAMuT — Part A Ground-Truth & Review Readiness Audit

**Audit Mode:** Strictly read-only inspection against `GAMuT_Final_Implementation_Plan_improved.md`.  
**Date:** `2026-12-13`

---

## 1. Executive Classification Matrix

| Area | Classification | Verified Evidence |
|---|---|---|
| **v1 Preservation (Disk Artifacts)** | **Verified Complete** | All `8` protected v1 manifests, audit sample, metrics, `scanners.lock`, `truth/capability.yaml`, and `341` `data/cases/` entries retain exact SHA-256 checksums. |
| **v1 Database History (`experiment` 1 & 2)** | **Missing (Disclosed Loss)** | Original v1 DB rows were lost in an earlier database incident; `gamut` DB holds only `experiment_id = 3` (`workflow=57`, `case=300`, `variant=1200`). Disk artifacts remain intact. |
| **v2 Dataset, Manifest & Full Validation** | **Verified Complete** | `data/bases/part_a_v2_manifest.json` (`c0f6671e...`): `57` bases, `300` accepted cases, `12` excluded v1 cases, `301` `data/cases_v2/` entries; `results/phase5_v2_validation_report.json` (`56e4af9e...`) reports `300/300` PASS across all `14` validation categories. |
| **v2 Benchmark Execution (`Experiment 3`) & E.2 Metrics** | **Verified Complete** | `gamut` DB `experiment_id = 3`: `7,200` executions, `7,877` findings, `9,284` match rows (`overlap`, `lines_2`, `lines_5`, and E.2 `whole_step`), authoritative metrics in `results/part_a_v2_metrics_e2.json` (`a13342d5...`). |
| **60-Case Blinded AI Advisory Review (Checkpoint F)** | **Verified Complete (Advisory Only)** | `data/audit/part_a_v2_audit_sample.json` (`8098e480...`, `seed=42`, `60` cases). Both Antigravity (`Gemini 4 Hydrogen`) and ChatGPT (`OpenAI GPT-6`) reviewed `60/60` cases (`docs/phase5_v2_ai_review_reconciliation.md`, `results/phase5_v2_ai_review_summary.json` `c34c140e...`). |
| **Single-Author Human Decisions (Checkpoint G)** | **Partially Complete (Protocol Deviation)** | `60/60` owner decisions recorded (`results/phase5_single_author_review_decisions.json` `e3227c10...`, `docs/phase5_single_author_review_report.md` `ecebdbe7...`). Individual per-case narrative observations/timestamps were not separately recorded (`null`). |
| **Two Independent Human Reviewers & Cohen's Kappa (§6.10, §27.1)** | **Missing / Unmet** | `audit` table in `gamut` has `0` rows; no `R1`/`R2`/`R3` human reviewers were available; Cohen's kappa is not established. |
| **Research Protocol Amendment / Addendum** | **Needed (Versioned Addendum Recommended)** | Original plan §6.10 / §27.1 requires `R1`, `R2`, `R3`, and Cohen's kappa. Rather than editing `GAMuT_Final_Implementation_Plan_improved.md`, a separate versioned protocol addendum should formally codify the single-author + advisory-AI deviation. |

---

## 2. v1 Preservation Verification (Section B)

All protected v1 files on disk were re-hashed and match their recorded baselines:
- `data/bases/part_a_manifest.json`: `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`
- `data/audit/part_a_audit_sample.json`: `1624f3ab545c497f4975ec4e0e338fb5a95d85f89f19e4daae273d6912a4f7bc`
- `results/part_a_metrics.json`: `cbfd833aea6641c7e7b6253a7abbeeb41e85e68ac72ce2248db9438f8c487e15`
- `results/part_a_metrics_corrected.json`: `c31844d8a39da5870e2ef60fb9d6deb7f7930c06f0decee7b7847d875a28aecd`
- `results/part_a_execution_summary.json`: `1a42ef0e50a8bfc370a53fb33ee62f6726c51e5e8ca3f5f1ad8ed016805f52a3`
- `results/part_a_execution_summary_corrected.json`: `daa812904ae4742b228564784de031ec2041878d675018ff45cdda67e5f564ee`
- `scanners.lock`: `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81`
- `truth/capability.yaml`: `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d`
- `data/cases/`: `341` entries (`340` case directories + README).

---

## 3. v2 Readiness Assessment (Section C)

- **Do operators need correction?** **No.** All `14` operators passed independent validation (`300/300`) and single-author human review (`60/60` `plausible` / `present` / `clean`).
- **Do validators need correction?** **No.** All `14` validation categories passed across `300/300` accepted v2 cases.
- **Do cases need regeneration?** **No.** `data/cases_v2/` (`301` entries) and `part_a_v2_manifest.json` (`300` accepted, `12` excluded) are intact.
- **Does full validation need repeating?** **No.** `results/phase5_v2_validation_report.json` (`56e4af9e...`) is complete and valid.
- **Does scanner benchmark execution need repeating?** **No.** `gamut` DB `experiment_id = 3` has `7,200/7,200` canonical executions, `7,877` findings, and `9,284` match rows, with `results/part_a_v2_metrics_e2.json` (`a13342d5...`) accepted.
- **Is a new versioned review sample or review process necessary?** **No new sample is needed** (seed `42` `60`-case v2 sample is complete), **unless** two independent human reviewers become available later to satisfy §6.10/§27.1. Currently, a **separate versioned protocol addendum** is recommended to formally record the approved single-author + advisory-AI deviation without altering `GAMuT_Final_Implementation_Plan_improved.md`.
