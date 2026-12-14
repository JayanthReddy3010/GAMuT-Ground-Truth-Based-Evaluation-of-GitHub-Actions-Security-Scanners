# GAMuT Phase 5 — Checkpoint G: Single-Author Human Review Report (`part_a_v2`)

## 1. Review Purpose & Scope

This report records the **Checkpoint G single-author human examination** of the `60`-case stratified audit sample from `part_a_v2`, conducted in accordance with `GAMuT_Final_Implementation_Plan_improved.md`, `gamut_phase5_v2_remediation_spec.md`, `fixed_rubric.md`, and [reviewer_guide.md](file:////wsl$/Ubuntu/home/gjaya/gamut/docs/reviewer_guide.md).

- **Sample File:** `data/audit/part_a_v2_audit_sample.json` (SHA-256: `8098e480bd05bdb4a8ee5deeb43bd88a2e4f962bae9c238d89f13b022fce13ad`)
- **Sampling Seed:** `42`
- **Cases Examined & Finalized:** `60 / 60` unique `accepted` cases in `data/bases/part_a_v2_manifest.json` (`100%` of the audit sample, preserving exact sample order)
- **Decisions Artifact:** [phase5_single_author_review_decisions.json](file:////wsl$/Ubuntu/home/gjaya/gamut/results/phase5_single_author_review_decisions.json)

---

## 2. Mandatory Deviation Disclosure

> Phase 5 used an AI-assisted technical review process with single-author human examination and adjudication because independent human reviewers were unavailable. This is a documented deviation from the original two-independent-human-reviewer protocol. Human inter-reviewer agreement and Cohen's kappa were not established. AI reviews were advisory and were not treated as independent human ground-truth labels.

- No two independent human reviewers (`R1`/`R2`), no third human adjudicator (`R3`), and no Cohen's kappa were established or claimed.
- No records were inserted into the PostgreSQL `audit` table (`audit = 0`).
- Faculty/project supervisor approval is not claimed here as no separate documentary approval artifact was supplied in this checkpoint.

---

## 3. Review Method & Rubric Normalization

- **Method:** The project owner manually examined the documented case materials (Batch 1 interactive presentation for Cases `1–5` and [phase5_v2_human_review_cases_6_to_60.md](file:////wsl$/Ubuntu/home/gjaya/gamut/docs/phase5_v2_human_review_cases_6_to_60.md) / case directories for Cases `6–60`) and supplied all `60` decisions directly.
- **Rubric Questions & Normalization (`fixed_rubric.md`):**
  1. **Is the mutation realistic?** `Yes` → `plausible` (`No` → `implausible`, `Unsure` → `uncertain`)
  2. **Is the seeded weakness actually present in the mutant?** `Yes` → `present` (`No` → `absent`, `Unsure` → `uncertain`)
  3. **Is the safe twin clean for this class at this region?** `Yes` → `clean` (`No` → `not clean`, `Unsure` → `uncertain`)
- **Observations & Timestamps Limitation:** Individual per-case narrative technical observations, narrative evidence strings, and per-case timestamps were not separately supplied beyond the owner's `60`-case decision table and are recorded as `null` / `not_separately_recorded_by_owner` in [phase5_single_author_review_decisions.json](file:////wsl$/Ubuntu/home/gjaya/gamut/results/phase5_single_author_review_decisions.json) rather than fabricated.

---

## 4. Aggregate Counts

| Dimension | Normalized Label | Count | Share |
|---|---|---:|---:|
| `realistic` | `plausible` | `60` | `100.0%` |
| `realistic` | `implausible` / `uncertain` | `0` | `0.0%` |
| `weakness_present` | `present` | `60` | `100.0%` |
| `weakness_present` | `absent` / `uncertain` | `0` | `0.0%` |
| `twin_clean` | `clean` | `60` | `100.0%` |
| `twin_clean` | `not clean` / `uncertain` | `0` | `0.0%` |

---

## 5. Complete 60-Case Owner Decisions Table (Exact Sample Order)

| # | Case ID | Class | Operator | Realistic (Raw / Norm) | Weakness Present (Raw / Norm) | Twin Clean (Raw / Norm) |
|---:|---:|---|---|---|---|---|
| 1 | `275` | `excessive_permissions` | `P1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 2 | `27` | `excessive_permissions` | `P2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 3 | `100` | `excessive_permissions` | `P3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 4 | `49` | `injection` | `I1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 5 | `247` | `injection` | `I2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 6 | `115` | `injection` | `I3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 7 | `161` | `privileged_triggers` | `T1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 8 | `214` | `privileged_triggers` | `T2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 9 | `80` | `secrets_exposure` | `S1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 10 | `122` | `secrets_exposure` | `S2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 11 | `128` | `secrets_exposure` | `S3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 12 | `14` | `unpinned_dependencies` | `U1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 13 | `15` | `unpinned_dependencies` | `U2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 14 | `227` | `unpinned_dependencies` | `U3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 15 | `97` | `excessive_permissions` | `P1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 16 | `36` | `excessive_permissions` | `P2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 17 | `179` | `excessive_permissions` | `P3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 18 | `260` | `injection` | `I1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 19 | `238` | `injection` | `I2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 20 | `3` | `injection` | `I3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 21 | `113` | `privileged_triggers` | `T1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 22 | `289` | `privileged_triggers` | `T2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 23 | `4` | `secrets_exposure` | `S1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 24 | `251` | `secrets_exposure` | `S3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 25 | `223` | `unpinned_dependencies` | `U1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 26 | `263` | `unpinned_dependencies` | `U2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 27 | `237` | `unpinned_dependencies` | `U3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 28 | `187` | `excessive_permissions` | `P1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 29 | `159` | `excessive_permissions` | `P2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 30 | `37` | `excessive_permissions` | `P3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 31 | `147` | `injection` | `I1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 32 | `107` | `injection` | `I2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 33 | `192` | `injection` | `I3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 34 | `87` | `privileged_triggers` | `T1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 35 | `220` | `privileged_triggers` | `T2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 36 | `195` | `secrets_exposure` | `S1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 37 | `186` | `secrets_exposure` | `S3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 38 | `170` | `unpinned_dependencies` | `U1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 39 | `79` | `unpinned_dependencies` | `U2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 40 | `257` | `excessive_permissions` | `P1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 41 | `30` | `excessive_permissions` | `P2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 42 | `31` | `excessive_permissions` | `P3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 43 | `88` | `injection` | `I1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 44 | `94` | `injection` | `I3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 45 | `226` | `privileged_triggers` | `T1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 46 | `208` | `privileged_triggers` | `T2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 47 | `250` | `secrets_exposure` | `S1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 48 | `242` | `secrets_exposure` | `S3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 49 | `292` | `unpinned_dependencies` | `U1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 50 | `7` | `unpinned_dependencies` | `U2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 51 | `35` | `excessive_permissions` | `P1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 52 | `61` | `excessive_permissions` | `P2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 53 | `246` | `excessive_permissions` | `P3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 54 | `221` | `injection` | `I1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 55 | `148` | `injection` | `I3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 56 | `196` | `privileged_triggers` | `T1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 57 | `202` | `privileged_triggers` | `T2` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 58 | `175` | `secrets_exposure` | `S1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 59 | `256` | `secrets_exposure` | `S3` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |
| 60 | `141` | `unpinned_dependencies` | `U1` | `Yes` / `plausible` | `Yes` / `present` | `Yes` / `clean` |

---

## 6. Post-Decision Comparison with Checkpoint F AI Advisory Observations

*(Recorded strictly after the owner's `60` decisions were finalized; AI reviews were advisory only and did not determine any owner label.)*

1. **Full 3-way alignment (`52 / 60` cases):** Both AI advisory reviews and the owner's decisions rated `realistic = plausible`, `weakness_present = present`, and `twin_clean = clean` on `52` cases.
2. **The `7` AI-review disagreements (`035`, `037`, `128`, `186`, `242`, `251`, `256`) and `1` shared AI-uncertain case (`246`):**
   - **Case `035` (`P1`):** Antigravity=`uncertain` (job-level `permissions` shadowing), ChatGPT=`present`, Owner=`Yes` (`present`).
   - **Case `037` (`P3`):** Antigravity=`present`, ChatGPT=`absent` (GHCR/Cosign scope necessity), Owner=`Yes` (`present`).
   - **Cases `128, 186, 242, 251, 256` (`S3`):** Antigravity=`present`, ChatGPT=`absent` (GitHub Actions default secret masking on `echo`), Owner=`Yes` (`present`).
   - **Case `246` (`P3`):** Antigravity=`uncertain`, ChatGPT=`uncertain` (external reusable workflow callee absent), Owner=`Yes` (`present`).
3. **Owner Revisions:** None (`0` revisions requested).
4. **Preserved Limitations:**
   - External reusable workflow callees (`122` §25.3, `246`) were not fetched or analysed.
   - Single-author review cannot substitute for independent two-human-reviewer agreement and Cohen's kappa.
