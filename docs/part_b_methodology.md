# GAMuT — Consolidated Part B Methodology

**Status:** Active Reference (Subordinate to `GAMuT_Final_Implementation_Plan_improved.md`, which remains unmodified)
**Date:** 2026-12-15

---

## 1. Corpus Selection, Provenance & Eligibility Rules (§8.1, §9, §25.4)

1. **Source Population:** Real-world GitHub Actions workflows from `sparkrew_workflow_diversity_features.csv` (`2,722` rows, `388` repositories). Synthetic workflows are never admitted to Part B.
2. **Permissive Licence Gate:** Only repositories verified under `ALLOWED_SPDX_LICENSES` (`MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`) with pinned `40`-character `commit_sha` and pinned-commit `LICENSE` evidence (`evidence_sha256`) are eligible. `NOASSERTION`, missing licences, and unverified repositories are excluded.
3. **Inert Validation & Local References:** Workflows are parsed and schema-validated inertly (`parse_and_extract_workflow_metadata`) without executing YAML or repository scripts. Workflows with `./...` local action/reusable-workflow references are retained with `has_unresolved_local_refs = true` and flagged in the UI rather than fabricating missing local files.
4. **Multi-Level Deduplication:** Candidates are deduplicated against existing `workflow WHERE part='B'` rows and each other on `(lower(source_repo), path)` and `normalised_hash`.

---

## 2. Eight-Scanner Execution & Evidence Methodology (§8.2, §24)

1. **Pinned Scanner Set (`scanners.lock`):** `actionlint 1.7.12`, `gitleaks 8.30.1`, `octoscan 0.1.7`, `poutine 1.1.6`, `scharf 1.4.2` (replacing retired `frizbee 0.1.12`), `scorecard 5.7.0`, `semgrep 1.188.0`, `zizmor 1.33.1`.
2. **Input Shaping & Network Isolation:** File-shaped scanners (`actionlint`, `gitleaks`, `octoscan`, `semgrep`, `zizmor`) run in directory batches (`<= 25`); repo-shaped scanners (`poutine`, `scharf`, `scorecard`) run grouped by `source_repo` in inert git mini-repos. All containers run with `network = "none"`.
3. **Cross-Experiment Cache & Provenance:** Canonical executions are keyed by `(input_hash, image_digest, config_hash)`. Historical canonical executions are reused without re-running Docker; newly executed runs persist secret-redacted raw JSON outputs and SHA-256 hashes under `data/runs/part_b/`.

---

## 3. AI-Assisted Advisory Review Amendment (§27.2 Deviation)

- **Historical Baseline Preserved:** `GAMuT_Final_Implementation_Plan_improved.md` §27.2 specifies two independent human reviewers (`R1`, `R2`), `R3` adjudication, Cohen's kappa, and human-validated precision + Wilson 95% CIs.
- **Disclosed Deviation (`docs/part_b_ai_assisted_finding_review_methodology_amendment.md`, `docs/part_b_ai_review_owner_decisions.md`):** Because independent human reviewers were unavailable, the project owner approved an **AI-assisted advisory review** on a new stratified sample (`seed = 42`, target `30`/scanner, max `180` across `Experiments #7, #15, #16`) using one fixed model (`gemini-3.5-flash-lite`), fixed `PROMPT_VERSION = part_b_ai_advisory_v1`, and `PROTOCOL_VERSION = part_b_amendment_2026_12_15`.
- **Four-Layer Data Separation:**
  1. **Immutable scanner findings** (`finding` / `execution`).
  2. **AI advisory assessments** (`ai_advisory_assessment`, added via Option A Alembic revision `e5f6a7b8c9d0`).
  3. **Genuine human labels** (`finding_label`, currently `0` rows).
  4. **Reporting & metrics** (must never present AI advisory labels as human ground truth, human precision, Cohen's kappa, or scanner accuracy).
