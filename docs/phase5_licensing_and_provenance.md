# GAMuT Phase 5 — Source Dataset Licensing & Provenance Audit

## 1. Reference Catalog Verification

- **Reference repository:** `https://github.com/sparkrew/github-actions-security`
- **Pinned commit SHA:** `327c162df95c967d01dd34d815c6e01283f5b032`
- **Catalog counts verified from `dataset/workflow_diversity_features.csv`:**
  - **2,722** workflow rows across **388** unique upstream repositories.
- **Dataset-level licence status:** **No `LICENSE` file** is present at the root of `sparkrew/github-actions-security`, and the external Zenodo archive (`10.5281/zenodo.23129390`) is not relied upon for redistribution rights.

## 2. Pointer + Fetch Policy (§9, §19)

Because `sparkrew/github-actions-security` does not grant explicit redistribution rights over its collected corpus:

1. **No redistribution of unverified corpus files:** GAMuT uses `dataset/workflow_diversity_features.csv` strictly as a **pointer catalog** (`repo`, `workflow_file`, diversity features).
2. **Upstream SPDX licence verification:** For each candidate repository, GAMuT queries the GitHub REST API (`https://api.github.com/repos/{owner}/{repo}`) and accepts **only** repositories whose `license.spdx_id` is explicitly in:
   - `MIT`
   - `Apache-2.0`
   - `BSD-2-Clause`
   - `BSD-3-Clause`
3. **Explicit exclusion of unverified / non-permissive repos:** Repositories returning `NOASSERTION`, `NONE`, `GPL-2.0`, `CC-BY-4.0`, `MIT-0`, HTTP 404, or network errors are **excluded** and logged in `excluded_bases` of `data/bases/part_a_manifest.json`.
4. **Commit-pinned upstream fetch:** Eligible workflows are fetched directly from `https://raw.githubusercontent.com/{repo}/{commit_sha}/{workflow_path}` at the exact `git ls-remote` commit SHA of the repository's default branch, and stored unchanged with their SHA-256 hash (`original_hash`).
5. **Original content immutability:** Original workflows are preserved untouched; GAMuT only generates derived hardened bases, mutants, and safe twins under the inert `data/cases/` directory.

## 3. Selected Part A Base Composition

- **Total selected bases:** 57 (within the §6.1 target of 50–60)
  - **37 licence-verified real workflows** (`Apache-2.0` and `MIT` repositories)
  - **20 hand-written synthetic workflows** (`part="synthetic"`, `spdx_license="MIT"`, clearly labelled in DB and manifest) covering §6.1 archetypes and operator preconditions underrepresented in the sampled real subset (`issue_comment` + checkout for `T2`, `@sha256:` containers for `U3`, external reusable workflow calls for `S2`, SHA-pinned actions for `U1`/`U2`, `pull_request` + checkout for `T1`).
- **Excluded real candidates:** 13 (due to unresolved local `./...` dependencies, non-permissive/unverified licences, or GitHub workflow JSON schema failures).
- **Normalised-YAML deduplication:** Every candidate is canonicalized via `normalize_yaml_for_dedup` (`src/gamut/part_a/provenance.py`) and hashed (`normalised_hash`) so near-duplicate templates cannot inflate the dataset.
- **Full per-workflow provenance** (repository URL, workflow path, commit SHA, `original_hash`, `normalised_hash`, SPDX licence, evidence URL, dataset ID, collection date, and exclusion reasons) is recorded in `data/bases/part_a_manifest.json` and PostgreSQL `workflow.categories['provenance']`.
