# GAMuT Part A Human Audit — Reviewer Guide

> **Purpose:** Independently verify that each sampled Part A benchmark case is **realistic**, actually contains the **seeded weakness** in the mutant, and has a **clean safe twin** for that weakness class at the seeded region.
> **Blinding rule:** Do not look up scanner findings, scanner identities, or the other reviewer's labels (`R1` / `R2`).

---

## 1. Definitions of the Three Audit Questions

Answer each question with **`yes`**, **`no`**, or **`unsure`** (use `unsure` only when context outside the workflow makes a confident call impossible):

1. **Is the mutation realistic (`realistic`)?**  
   *Yes* if a real developer or maintainer could plausibly write or introduce the mutated YAML pattern in a workflow of this type (e.g., copying an expression into `run:`, forgetting to pin a tag, or widening `permissions:`). *No* if the edit is syntactically contrived, dead/unreachable code, or nonsensical in context.
2. **Is the seeded weakness actually present in the mutant (`weakness_present`)?**  
   *Yes* if the mutant introduces a genuine instance of the labelled weakness class at the target region (`hardened.yml -> mutant.yml` diff). *No* if the construct is harmless (e.g., non-attacker-controlled constant, or `pull_request_target` without checking out PR code).
3. **Is the safe twin clean for this class at this region (`twin_clean`)?**  
   *Yes* if the safe twin (`mutant.yml -> twin.yml` diff) removes the seeded weakness at the target region without introducing a new weakness of the same class there. *Note:* The rest of the workflow may still contain unrelated issues; judge **only the seeded class at the seeded region**.

---

## 2. Worked Examples (Two per Core Class)

### Class 1: `injection`
- **Example 1 (`I1`, `yes / yes / yes`):**  
  - *Mutant:* `run: echo "PR: ${{ github.event.pull_request.title }}"`  
  - *Twin:* `env: PR_TITLE: ${{ github.event.pull_request.title }}` + `run: echo "PR: \"$PR_TITLE\""`  
  - *Why:* Direct shell interpolation of an attacker-controlled PR title is realistic and exploitable (`yes`, `yes`); quoting via `env:` neutralises shell injection at that step (`yes`).
- **Example 2 (`I2`, `no / no / yes` — reject case):**  
  - *Mutant:* `run: echo "${{ inputs.env_name }}"` where `inputs.env_name` is a `choice` input restricted to `["staging", "prod"]` or a hardcoded literal.  
  - *Why:* Choice-constrained or constant values are not freely attacker-controlled (`weakness_present = no`).

### Class 2: `excessive_permissions`
- **Example 1 (`P1`, `yes / yes / yes`):**  
  - *Mutant:* Top-level `permissions: write-all` on a CI test workflow.  
  - *Twin:* Top-level `permissions: { contents: read }`.  
  - *Why:* Overly broad `write-all` is a common anti-pattern (`yes`, `yes`); `contents: read` is least-privilege (`yes`).
- **Example 2 (`P2`, `no / no / yes`):**  
  - *Mutant:* Job-level `contents: write` on a job whose explicit purpose is pushing release tags/assets.  
  - *Why:* If the job genuinely requires write access to repository contents, `contents: write` is not excessive (`no`).

### Class 3: `unpinned_dependencies`
- **Example 1 (`U1`, `yes / yes / yes`):**  
  - *Mutant:* `uses: actions/checkout@v4`  
  - *Twin:* `uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11`  
  - *Why:* Mutable tag `@v4` can be retargeted (`yes`, `yes`); 40-hex commit SHA is immutable (`yes`).
- **Example 2 (`U3`, `yes / yes / yes`):**  
  - *Mutant:* `container: alpine:latest`  
  - *Twin:* `container: alpine@sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0`  
  - *Why:* Floating `:latest` container tag is unpinned (`yes`, `yes`); `@sha256:...` digest is pinned (`yes`).

### Class 4: `privileged_triggers`
- **Example 1 (`T1`, `yes / yes / yes`):**  
  - *Mutant:* `on: pull_request_target` paired with `actions/checkout` checking out `${{ github.event.pull_request.head.sha }}`.  
  - *Twin:* `on: pull_request` with default checkout.  
  - *Why:* Checking out untrusted PR head code inside `pull_request_target` grants secret/write-token exposure (`yes`, `yes`); `pull_request` runs unprivileged (`yes`).
- **Example 2 (`T2`, `yes / no / yes`):**  
  - *Mutant:* `on: issue_comment` on a job that only posts a comment and never checks out PR code.  
  - *Why:* Without PR-code checkout, the pwn-request execution vector is absent (`weakness_present = no`).

### Class 5: `secrets_exposure`
- **Example 1 (`S1`, `yes / yes / yes`):**  
  - *Mutant:* `env: GAMUT_TOKEN: ghp_...` (synthetic fake PAT literal) in step `env:`.  
  - *Twin:* `env: GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}`.  
  - *Why:* Hardcoded token literal exposes credentials in workflow source (`yes`, `yes`); `${{ secrets.* }}` is the safe twin (`yes`).
- **Example 2 (`S2`, `yes / yes / yes`):**  
  - *Mutant:* Reusable workflow call `uses: external-org/repo/.github/workflows/deploy.yml@...` with `secrets: inherit`.  
  - *Twin:* Explicit scoped secret `secrets: { GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }} }`.  
  - *Why:* `secrets: inherit` forwards all repository secrets to an external workflow (`yes`, `yes`); explicit scoping restricts exposure (`yes`).

---

## 3. Workflow for R1, R2, and R3

1. **R1 & R2** fetch their blinded queue via `GET /api/v1/audit/queue?reviewer=R1` (or `R2`) and submit answers via `POST /api/v1/audit/labels`.
2. **Completion lock:** `GET /api/v1/audit/summary` keeps Cohen's kappa locked (`pending_human_review`) until both `R1` and `R2` have submitted all sampled cases.
3. **R3 (Adjudicator)** resolves any disagreements via `POST /api/v1/audit/adjudicate`. Any case whose final answer is `no` or `unsure` is moved to `needs_review` and excluded from primary metrics.
