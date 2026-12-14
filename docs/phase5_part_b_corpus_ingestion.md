# GAMuT Phase 5 — Part B: Corpus Ingestion & Provenance

## 1. Reference Corpus Source & Licence Status (§8.1, §9)

- **Reference Catalog:** `https://github.com/sparkrew/github-actions-security`
- **Pinned Commit SHA:** `327c162df95c967d01dd34d815c6e01283f5b032`
- **Dataset-Level Licence:** **None / Unverified** (GitHub API reports `license: null`; no `LICENSE` file at the repository root).
- **Verified Catalog Counts (`data/corpus/manifests/sparkrew_workflow_diversity_features.csv`):**
  - SHA-256: `e2eb00e0e3026c04bf77fc6e53b2419c66201d43618ae6005711f890169d5672`
  - Workflow rows: `2,722`
  - Distinct repositories: `388`
  - Distinct organizations: `13`
- **Redistribution & Scanning Policy:** Because `sparkrew/github-actions-security` lacks a dataset-level redistribution licence, GAMuT stores only the pointer catalog CSV and implements commit-pinned, licence-checked ingestion (`src/gamut/part_b/corpus.py`) without redistributing unverified corpus files. Full 2,722-workflow corpus scanning was **not** executed without verified per-repo permissive licences.

## 2. Ingestion & Deduplication (`src/gamut/part_b/corpus.py`)

- **Safe YAML parsing & schema check:** `parse_and_extract_workflow_metadata` uses `parse_safe_yaml` and `validate_github_workflow_schema`. Invalid YAML is retained with `valid = False` and `dedup_status = "invalid"`.
- **Cross-file dependency flagging (§25):** Local `./.github/(actions|workflows)/...` references without local bundle dependencies set `has_unresolved_local_refs = True`.
- **Normalised-YAML deduplication:** Valid workflows are hashed with `normalized_yaml_hash`; duplicates retain provenance (`duplicate_of_workflow_id` FK) and `dedup_status = "duplicate"` without inflating unique counts.
- **Metadata extracted:** `triggers`, `job_count`, `has_reusable`, `has_matrix`, `eligibility` per weakness class, `file_hash`, `normalised_hash`.
