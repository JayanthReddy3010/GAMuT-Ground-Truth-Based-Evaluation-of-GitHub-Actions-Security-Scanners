# GAMuT Phase 2 — Mutation Engine

Phase 2 implements the controlled ground-truth Mutation Engine, independent validators, PostgreSQL ground-truth persistence, and pure live preview/validation API endpoints according to `GAMuT_Final_Implementation_Plan.md`.

## Implemented Components

1. **Operator Registry & Target Discovery (`src/gamut/mutate/registry.py`, `contexts.py`)**
   - Registers all 14 §6.2 operators across 5 weakness classes:
     - `injection`: `I1`, `I2`, `I3` (explicitly excluding `matrix.*` expressions)
     - `excessive_permissions`: `P1`, `P2`, `P3`
     - `unpinned_dependencies`: `U1`, `U2`, `U3`
     - `privileged_triggers`: `T1`, `T2`
     - `secrets_exposure`: `S1`, `S2`, `S3`
   - Discovers eligible targets using `ruamel.yaml` round-trip parsing with source line numbers.

2. **Conservative Hardening & Mutant/Safe-Twin Generation (`src/gamut/harden/transforms.py`, `src/gamut/mutate/transforms.py`, `engine.py`)**
   - Deterministic `harden_workflow(...)` removes pre-existing target weaknesses before mutation.
   - `build_mutant_and_twin(...)` produces both a vulnerable `mutant` and a structurally matched, non-vulnerable `twin` (safe twin), plus unified diffs and SHA-256 hashes.

3. **Cross-File Bundle Handling (`src/gamut/mutate/bundle.py`)**
   - Rejects path traversal (`..`), absolute paths, and symlinks (`BundlePathError`).
   - Computes deterministic 4-byte length-prefixed binary manifest SHA-256 hashes (`compute_bundle_hash`).
   - Verifies local `./` reusable workflow and composite action references; missing dependencies flag cases as `ineligible_unresolved_dependency` (`needs_review`).

4. **Independent Validators (`src/gamut/validate/`)**
   - Safe YAML parsing (`parse_safe_yaml`) with size and alias/anchor limits.
   - Offline JSON Schema validation against vendored `data/schemas/github-workflow.json` (`validate_github_workflow_schema`).
   - Exact diff and non-identity verification.
   - Per-class §6.4 semantic predicates (`evaluate_semantic_predicate`) verifying `mutant == True`, `twin == False`, and `hardened == False`.

5. **Ground-Truth Persistence (`src/gamut/mutate/ground_truth.py`)**
   - Persists `Workflow`, `Variant` (`original`, `hardened`, `mutant`, `twin`), and `Case` rows in PostgreSQL 16.
   - Writes inert variant files under `data/cases/<case_slug>/` (never repo-root `.github/workflows/`).

6. **Live Preview & Validation API (`src/gamut/api/`)**
   - `GET /api/v1/health` (API + PostgreSQL connectivity check)
   - `POST /api/v1/mutations/targets` (`{workflow_id, operator_id}`)
   - `POST /api/v1/mutations/preview` (`{workflow_id, operator_id, target}`, pure, non-persisting)
   - `POST /api/v1/mutations/validate` (`{content, expected_class, expected_region}`, flags custom edits as `custom_unvalidated_ground_truth`)
