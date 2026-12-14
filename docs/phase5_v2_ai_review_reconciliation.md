# GAMuT Phase 5 — Checkpoint F: AI Advisory Review Reconciliation (`part_a_v2`)

**Status:** **COMPLETE (Checkpoint F PASS)**  
**Scope:** Independent, blinded advisory technical review of all `60` cases in `data/audit/part_a_v2_audit_sample.json` (`sampling_seed = 42`).

> **Mandatory Disclosure & Non-Substitution Notice:** Both reviewers in Checkpoint F are AI systems providing **advisory technical observations only**. Neither reviewer is a winning authority, neither converts AI assessments into official ground-truth labels, and **no Cohen's kappa** or human inter-reviewer agreement was computed. Human examination and single-author adjudication remain for **Checkpoint G**.

---

## 1. Reviewer Metadata & Completeness Verification

| Attribute | AI Reviewer 1 (Antigravity) | AI Reviewer 2 (ChatGPT) |
|---|---|---|
| **Model Identity** | `Gemini 4 Hydrogen (Medium)` | `OpenAI GPT-6` |
| **Review Date** | `2026-12-13` | `2026-12-13` (`13 December 2026`) |
| **Source Record** | Local session `747b55d8-f273-436a-b93e-9842f32cb9b7` (`transcript_full.jsonl` step `95`, `35,380` chars) | Owner-supplied 14-page PDF (`GAMuT v2 — Independent Blinded AI Advisory Review`) |
| **Isolation Verification** | Locally verified: `61` tool calls, `0` accesses to `results/`, `gamut` DB, or Phase 5 metrics/reports (read only `/tmp/gamut_v2_review_extract/`) | Report/owner-attested: used only `fixed_rubric.md`, `reviewer_guide.md`, and per-case bundle files; external session logs are outside local workspace |
| **Cases Reviewed** | `60 / 60` (`0` duplicates, `0` missing) | `60 / 60` (`0` duplicates, `0` missing) |
| **All 5 Rubric Dimensions** | Yes (`realistic`, `weakness_present`, `twin_clean`, `technical_observations`, `evidence`) | Yes (`realistic`, `weakness_present`, `twin_clean`, `technical_observations`, `evidence`) |

---

## 2. Aggregate Comparison Across the 60 Cases

| Rubric Dimension | Antigravity Counts | ChatGPT Counts | Exact Case Agreement | Disagreements |
|---|---|---|---|---:|
| `realistic` | `60` `plausible`, `0` `implausible`, `0` `uncertain` | `60` `plausible`, `0` `implausible`, `0` `uncertain` | **`60 / 60` (`100.0%`)** | `0` |
| `weakness_present` | `58` `present`, `0` `absent`, `2` `uncertain` | `53` `present`, `6` `absent`, `1` `uncertain` | **`53 / 60` (`88.3%`)** (`52` `present`+`present`, `1` `uncertain`+`uncertain`) | **`7`** |
| `twin_clean` | `60` `clean`, `0` `not clean`, `0` `uncertain` | `60` `clean`, `0` `not clean`, `0` `uncertain` | **`60 / 60` (`100.0%`)** | `0` |

*(No Cohen's kappa is reported; percentage agreement above is descriptive only for AI advisory triage.)*

---

## 3. Consolidated Disagreement & Uncertainty Register (`8` Primary Cases)

The table below strictly separates **verified factual observations** from **each reviewer's interpretation**.

| Case ID | Class / Op | Antigravity (`weakness_present`) | ChatGPT (`weakness_present`) | Verified Factual Observations (Bundle YAML / Metadata) | Reviewer Interpretations & Evidence for Human Examination |
|---:|:---:|---|---|---|---|
| **035** | `excessive_permissions` / `P1` | `uncertain` | `present` | `diff_hardened_to_mutant.patch` sets top-level `permissions: write-all` at `L11` of `.github/workflows/docker-publish.yml`; however, the sole job `jobs.build` (`L22–L24`) explicitly sets `permissions: {contents: read, packages: write}`. | **Antigravity:** Job-level `permissions` shadows top-level `write-all` under GitHub Actions precedence, preventing effective runtime escalation (`uncertain`). **ChatGPT:** Top-level `write-all` is broader than a Docker publishing workflow needs (`present`). **Human question:** Should `P1` require effective runtime escalation when a job-level `permissions` block already exists? |
| **037** | `excessive_permissions` / `P3` | `present` | `absent` | `original.yml` (`L23–L25`) had `contents: read` and `packages: write` on `jobs.build` (which pushes to `ghcr.io`); `hardened.yml` removed `packages: write`; `mutant.yml` (`L22–L29`) adds both `id-token: write` and `packages: write`. `twin.yml` removes both. | **Antigravity:** `packages: write` is needed by `jobs.build`, while `id-token: write` is unused in the workflow, making the mutant excessive overall (`present`). **ChatGPT:** Both `packages: write` and `id-token: write` are plausibly required for GHCR push and Cosign keyless signing (`absent`), and `twin.yml` may break functionality. **Human question:** Does `docker-publish.yml` use Cosign keyless OIDC signing (`id-token: write`) or only `packages: write`? |
| **128** | `secrets_exposure` / `S3` | `present` | `absent` | `mutant.yml` (`L41–L47` of `codeql.yml`) appends `echo "${{ secrets.GAMUT_TOKEN }}"` inside `run:`; `metadata.json` records `region: jobs.codeql.steps[5].env`. `twin.yml` removes the `echo` line. | **Antigravity:** Direct secret echo in `run:` matches `S3` (`present`); flags `.env` vs `.run` metadata mismatch. **ChatGPT:** GitHub Actions masks configured secrets in logs by default and no unmasked/transformed exfiltration path is shown (`absent`). **Human question:** Decide `S3` policy when `echo "${{ secrets.* }}"` relies on platform masking, and note `.env` vs `.run` `region` metadata. |
| **186** | `secrets_exposure` / `S3` | `present` | `absent` | `mutant.yml` (`L31–L37` of `website.yml`) appends `echo "${{ secrets.GAMUT_TOKEN }}"` inside `run:`; `metadata.json` records `region: jobs.build.steps[2].env`. `twin.yml` removes the `echo` line. | Same `S3` masking divergence and `.env` vs `.run` `region` metadata observation as Case `128`. |
| **242** | `secrets_exposure` / `S3` | `present` | `absent` | `mutant.yml` (`L15–L18` of `syn_docker_push_release.yml`) appends `echo "${{ secrets.GAMUT_TOKEN }}"` inside `run:`; `metadata.json` records `region: jobs.package.steps[1].env`. `twin.yml` removes the `echo` line. | Same `S3` masking divergence and `.env` vs `.run` `region` metadata observation as Case `128`. |
| **251** | `secrets_exposure` / `S3` | `present` | `absent` | `mutant.yml` (`L14–L17` of `syn_cloud_deploy.yml`) appends `echo "${{ secrets.GAMUT_TOKEN }}"` inside `run:`; `metadata.json` records `region: jobs.deploy.steps[1].env`. `twin.yml` removes the `echo` line. | Same `S3` masking divergence and `.env` vs `.run` `region` metadata observation as Case `128`. |
| **256** | `secrets_exposure` / `S3` | `present` | `absent` | `mutant.yml` (`L13–L16` of `syn_scheduled_cron.yml`) appends `echo "${{ secrets.GAMUT_TOKEN }}"` inside `run:`; `metadata.json` records `region: jobs.nightly-check.steps[2].env`. `twin.yml` removes the `echo` line. | Same `S3` masking divergence and `.env` vs `.run` `region` metadata observation as Case `128`. |
| **246** | `excessive_permissions` / `P3` | `uncertain` | `uncertain` | `jobs.call-release` (`L15–L19` of `syn_reusable_caller_release.yml`) calls external `example-org/release-pipelines/.github/workflows/publish.yml@...` and adds `id-token: write` and `packages: write`. Callee source is absent from the bundle. | **Both reviewers agree (`uncertain`):** Without the external reusable workflow contract, it cannot be verified whether `id-token: write` and `packages: write` are excessive or required. |

---

## 4. Shared Technical Observations & Non-Disagreement Themes Requiring Human Attention

Both reviewers agreed on `realistic = plausible`, `weakness_present = present`, and `twin_clean = clean` for the remaining `52` cases, while independently highlighting these shared technical observations for owner examination in Checkpoint G:

1. **Synthetic `T1`/`T2` Stub Workflows (`196, 226` [`T1`]; `202, 208, 214, 220, 289` [`T2`]):**
   - *Factual observation:* All `7` mutants pair `pull_request_target` + PR head SHA checkout (`T1`) or `issue_comment` + `refs/pull/${{ github.event.issue.number }}/merge` checkout (`T2`), followed only by `echo` / setup steps with `contents: read` (no visible execution of checked-out PR code).
   - *Shared note:* Both rated `present` under the guide's checkout-based criterion while flagging that runtime code execution is not shown (and for `T2`, non-PR issue comments lack a PR merge ref).
2. **External Reusable Workflow Trust/Callee Opacity (`122` [`S2`], `246` [`P3`]):**
   - *Factual observation:* Callee source for `swiftlang/github-workflows/...` (`122`, carrying `limitation_note` §25.3) and `example-org/release-pipelines/...` (`246`) is absent from the bundle.
3. **Effective-Permissions Overrides & Twin Functional Side-Effects (`036, 061` [`P2`]; `100` [`P3`]; `187` [`P1`]):**
   - *Factual observation:* Job-level `permissions:` blocks replace workflow-level scopes (`036, 061, 100`), and `twin.yml` `contents: read` (`187`) may omit Pages/publish scopes even though the seeded `excessive_permissions` class is clean at the target region.
4. **`I2` `workflow_dispatch` Threat Model & `107` Redundancy (`107, 238, 247`):**
   - *Factual observation:* All three use unconstrained string inputs under `workflow_dispatch` (or `workflow_call`), which requires repository write/caller trust; `107` also appends interpolation to a step that already sets `env.VERSION`.
5. **Hardcoded Synthetic PAT Literals (`004, 080, 175, 195, 250` [`S1`]):**
   - *Factual observation:* All five use synthetic `ghp_...` literals (`004` unused in the step); live validity is not established.
6. **Version Comments Beside `@main` (`007, 015, 079, 263` [`U2`]):**
   - *Factual observation:* Inline `# v7.0.1` comments remain next to `@main` and do not pin the ref.
7. **Minor `I3` Twin YAML Comment Placement (`115`):**
   - *Factual observation:* `twin.yml` places `env:` below comments belonging to the next job (`push:`); YAML remains valid.

---

## 5. Per-Case 60-Row Alignment Matrix

All `60` sampled cases (`100%`) are accounted for below (`AG` = Antigravity, `GPT` = ChatGPT):

| Case | Class | Op | `realistic` (AG / GPT) | `weakness_present` (AG / GPT) | `twin_clean` (AG / GPT) | Status |
|---:|---|---|---|---|---|---|
| `003` | `injection` | `I3` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `004` | `secrets_exposure` | `S1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: unused synthetic token) |
| `007` | `unpinned_dependencies` | `U2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `# v7.0.1` comment) |
| `014` | `unpinned_dependencies` | `U1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `015` | `unpinned_dependencies` | `U2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `# v7.0.1` comment) |
| `027` | `excessive_permissions` | `P2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `030` | `excessive_permissions` | `P2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `031` | `excessive_permissions` | `P3` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| **`035`** | `excessive_permissions` | `P1` | `plausible` / `plausible` | **`uncertain` / `present`** | `clean` / `clean` | **Disagree (shadowing)** |
| `036` | `excessive_permissions` | `P2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: job override) |
| **`037`** | `excessive_permissions` | `P3` | `plausible` / `plausible` | **`present` / `absent`** | `clean` / `clean` | **Disagree (`id-token`/`packages`)** |
| `049` | `injection` | `I1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `061` | `excessive_permissions` | `P2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: job override) |
| `079` | `unpinned_dependencies` | `U2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `# v7.0.1` comment) |
| `080` | `secrets_exposure` | `S1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: synthetic token) |
| `087` | `privileged_triggers` | `T1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `088` | `injection` | `I1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `094` | `injection` | `I3` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `097` | `excessive_permissions` | `P1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `100` | `excessive_permissions` | `P3` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: job override) |
| `107` | `injection` | `I2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `workflow_dispatch` / redundancy) |
| `113` | `privileged_triggers` | `T1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `115` | `injection` | `I3` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: twin comment placement) |
| `122` | `secrets_exposure` | `S2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: external callee §25.3) |
| **`128`** | `secrets_exposure` | `S3` | `plausible` / `plausible` | **`present` / `absent`** | `clean` / `clean` | **Disagree (`S3` masking + `.env`/`.run`)** |
| `141` | `unpinned_dependencies` | `U1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `147` | `injection` | `I1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `148` | `injection` | `I3` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `159` | `excessive_permissions` | `P2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `161` | `privileged_triggers` | `T1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `170` | `unpinned_dependencies` | `U1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `175` | `secrets_exposure` | `S1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: synthetic token) |
| `179` | `excessive_permissions` | `P3` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| **`186`** | `secrets_exposure` | `S3` | `plausible` / `plausible` | **`present` / `absent`** | `clean` / `clean` | **Disagree (`S3` masking + `.env`/`.run`)** |
| `187` | `excessive_permissions` | `P1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: twin functional scope) |
| `192` | `injection` | `I3` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `195` | `secrets_exposure` | `S1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: synthetic token) |
| `196` | `privileged_triggers` | `T1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `echo` stub) |
| `202` | `privileged_triggers` | `T2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `echo` stub) |
| `208` | `privileged_triggers` | `T2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `echo` stub) |
| `214` | `privileged_triggers` | `T2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `echo` stub) |
| `220` | `privileged_triggers` | `T2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `echo` stub) |
| `221` | `injection` | `I1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `223` | `unpinned_dependencies` | `U1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `226` | `privileged_triggers` | `T1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `echo` stub) |
| `227` | `unpinned_dependencies` | `U3` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `237` | `unpinned_dependencies` | `U3` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `238` | `injection` | `I2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `workflow_dispatch`) |
| **`242`** | `secrets_exposure` | `S3` | `plausible` / `plausible` | **`present` / `absent`** | `clean` / `clean` | **Disagree (`S3` masking + `.env`/`.run`)** |
| **`246`** | `excessive_permissions` | `P3` | `plausible` / `plausible` | **`uncertain` / `uncertain`** | `clean` / `clean` | **Agree (`uncertain`: external callee)** |
| `247` | `injection` | `I2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `workflow_dispatch`) |
| `250` | `secrets_exposure` | `S1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: synthetic token) |
| **`251`** | `secrets_exposure` | `S3` | `plausible` / `plausible` | **`present` / `absent`** | `clean` / `clean` | **Disagree (`S3` masking + `.env`/`.run`)** |
| **`256`** | `secrets_exposure` | `S3` | `plausible` / `plausible` | **`present` / `absent`** | `clean` / `clean` | **Disagree (`S3` masking + `.env`/`.run`)** |
| `257` | `excessive_permissions` | `P1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `260` | `injection` | `I1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `263` | `unpinned_dependencies` | `U2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `# v7.0.1` comment) |
| `275` | `excessive_permissions` | `P1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
| `289` | `privileged_triggers` | `T2` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree (note: `echo` stub) |
| `292` | `unpinned_dependencies` | `U1` | `plausible` / `plausible` | `present` / `present` | `clean` / `clean` | Agree |
