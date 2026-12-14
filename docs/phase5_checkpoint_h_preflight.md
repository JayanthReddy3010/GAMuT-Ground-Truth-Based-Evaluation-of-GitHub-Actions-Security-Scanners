# GAMuT Phase 5 — Checkpoint H: Read-Only Pre-Flight Inventory (`Part B`)

## 1. Checkpoint H Scope Mapping

- **Authorized Scope:** **Part B — Corpus Security Scan and Comparison**, as defined by the Checkpoint H execution prompt and mapped to `GAMuT_Final_Implementation_Plan_improved.md`:
  - **§8 (Part B):** §8.1 Corpus ingestion, §8.2 Batch scanning, §8.3 Permitted/prohibited Part B metrics, §8.4/§8.5 (excluded: interactive/upload lab not requested beyond existing §23 endpoints unless needed; Part C AI explicitly excluded).
  - **§9 (Licensing & Provenance):** Pointer + commit-pinned upstream fetch; no redistribution of unverified corpus files; preserve originals.
  - **§13 (Database Schema):** PostgreSQL tables (`workflow`, `variant`, `execution`, `finding`, `finding_label`, `experiment`, `job`, `scanner`, `capability`, `rule_mapping`).
  - **§15 (Dashboard & UI):** Corpus tab (overview, server-side paginated workflow explorer, workflow detail, scanner comparison, finding-label sample queue, JSON/CSV exports) with mandatory caption *"Native scanner findings. No ground truth. Not a measure of accuracy."*
  - **§16–18 (Safety, Reproducibility, Testing):** No-network/read-only container mounts, secret redaction, no YAML execution, unit/integration/scanner/E2E/Playwright tests on `gamut_test`.
  - **§22–25, §27.2:** Threats to validity, FastAPI Pydantic v2 endpoints, scanner invocation/batching, cross-file `has_unresolved_local_refs`, finding-label sample (`~30` findings per scanner, stratified by class, unlabelled).
- **Discrepancy Check:** `docs/gamut_phase5_v2_remediation_spec.md` does not define a conflicting Checkpoint H scope; Checkpoint H proceeds strictly under this Part B scope.
- **Explicitly Excluded:** Part C AI analysis, live monitoring, webhooks, new scanners, new weakness classes, RQ3, LLM baseline.

---

## 2. Current Environment & Architecture Inventory

1. **Git State:** Branch `master`, HEAD `363d8c0bcd23a428a066674497545f56b5f4a6e7`, `397` uncommitted/untracked entries (all preserved).
2. **Backend Architecture (`src/gamut/`):**
   - `api/` (`app.py`, `audit.py`, `evaluation.py`, `experiments.py`, `mutations.py`) — FastAPI + Pydantic v2. No Part B `/corpus` or `/finding-labels` endpoints exist yet.
   - `db/` (`base.py`, `engine.py`, `models/`, `sql/`) — SQLAlchemy 2 + Alembic (`85070695e5ac`). Tables `workflow`, `variant`, `execution`, `finding`, `finding_label`, `job`, `experiment`, `scanner`, `capability`, `rule_mapping`, `audit`, `ai_call` already exist.
   - `scanners/`, `worker/`, `jobs/`, `match/`, `metrics/`, `part_a/`.
3. **Frontend Architecture (`frontend/`):** **Does not exist yet.** Node `v24.18.0`, npm `11.16.0`, and Playwright `1.66.0` are installed on the host.
4. **Scanner Adapters & Images (`scanners.lock`):** `8` frozen scanners (`zizmor`, `poutine`, `actionlint`, `semgrep`, `scharf`, `gitleaks`, `scorecard`, `octoscan`), all `gamut-*:phase1` Docker images present locally.
5. **Corpus Files (`data/corpus/`):** **Does not exist yet.** `docs/phase5_licensing_and_provenance.md` records the reference catalog `https://github.com/sparkrew/github-actions-security` (commit `327c162df95c967d01dd34d815c6e01283f5b032`, catalogued `2,722` workflows / `388` repos) with **no dataset-level `LICENSE` file**.
6. **Test Suites & Isolation (`tests/`):** `16` test files; `tests/conftest.py` hard-binds `POSTGRES_DB = "gamut_test"` with a fail-closed `SELECT current_database() == 'gamut_test'` guard before cleanup.
7. **Database (`gamut` on `127.0.0.1:5432`):**
   - `workflow=57`, `case=300`, `variant=1200`, `experiment=1`, `execution=7200`, `finding=7877`, `finding_label=0`, `job=7200`, `scanner=8`, `capability=40`, `rule_mapping=17`, `audit=0`.

---

## 3. Protected Artifact Inventory (Baseline SHA-256)

| Artifact | SHA-256 |
|---|---|
| `data/bases/part_a_manifest.json` | `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926` |
| `data/audit/part_a_audit_sample.json` | `1624f3ab545c497f4975ec4e0e338fb5a95d85f89f19e4daae273d6912a4f7bc` |
| `data/bases/part_a_v2_manifest.json` | `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b` |
| `data/audit/part_a_v2_audit_sample.json` | `8098e480bd05bdb4a8ee5deeb43bd88a2e4f962bae9c238d89f13b022fce13ad` |
| `results/part_a_v2_metrics.json` | `ad0c372c04a71191a67618a490b13bca4b26f733d9ac77196d74fb8b9ea870d6` |
| `results/part_a_v2_metrics_e2.json` | `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c` |
| `results/part_a_v2_execution_summary.json` | `25878d06b8b4a70ca3de454eae3d533878373d821d2c918de2b9970b3bae2855` |
| `scanners.lock` | `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81` |
| `truth/capability.yaml` | `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d` |
| `results/phase5_single_author_review_decisions.json` | `e3227c107c8b3749cff0089ac7ad5cb85a2fa0d068e404458121e804eb14f4d4` |
| `docs/phase5_single_author_review_report.md` | `ecebdbe7c37cb816bdfa06b788eb46c6ade72f6afe3faa9866fd31fd31226437` |
| `docs/phase5_checkpoint_g_acceptance_report.md` | `2e6a0e2220cc6733863f3e84b5f03a757ced384e54b717040c98698e5603745c` |

---

## 4. Verified vs. Unverified Facts & Blockers

- **Verified:** All 8 scanner Docker images, `scanners.lock`, `truth/capability.yaml`, PostgreSQL 16 (`gamut` & `gamut_test`), Node `v24.18.0` / npm `11.16.0` / Playwright `1.66.0`, and Part A/Checkpoint G artifacts.
- **Unverified / Blockers:**
  1. `sparkrew/github-actions-security` (`327c162df95c967d01dd34d815c6e01283f5b032`) has not yet been fetched/counted in `data/corpus/` and lacks a dataset-level `LICENSE` file (per §9, only pointer metadata + commit-pinned upstream fetches for permissively licensed repositories may be stored/redistributed).
  2. `frontend/` does not exist yet and must be scaffolded (React + Vite + TypeScript + ECharts + TanStack) with Corpus tab & Playwright E2E coverage.

---

## 5. Proposed Implementation Sequence

1. **Stage 2 — Corpus Source & Licence Verification:** Check `sparkrew/github-actions-security` (`327c162df95c967d01dd34d815c6e01283f5b032`) catalog (`dataset/workflow_diversity_features.csv`) via read-only fetch/API check, count actual rows/repos/orgs, verify licence status, and document in `data/corpus/manifests/` & `docs/phase5_part_b_corpus_ingestion.md`.
2. **Stage 3 — Database & Migration Audit:** Inspect `alembic/versions/413b93f6b257_initial_schema.py` and `src/gamut/db/models/` to add only minimal Alembic migration(s) needed for Part B (e.g. `has_unresolved_local_refs`, `duplicate_of_workflow_id`, `batch_id`, `finding_label` sample metadata/reason/revision).
3. **Stage 4–7 — Backend Part B Modules (`src/gamut/part_b/`):** Corpus ingestion & deduplication (`data/corpus/`), directory-batched/repo-shaped scanning + failure recovery, Part B metrics & pairwise Jaccard/reliability (no recall/accuracy/rankings), and finding-label sampling (`seed=42`, `~30` per scanner, unlabelled).
4. **Stage 8 & 10 — FastAPI Part B Endpoints & Exports (`src/gamut/api/corpus.py`):** Paginated `/api/v1/corpus/*` and `/api/v1/finding-labels/*` + JSON/CSV exports (Section 26 compliant).
5. **Stage 9 — React Corpus Dashboard (`frontend/`):** Corpus tab (Overview, Workflow Explorer, Workflow Detail, Scanner Comparison, Finding-Label Queue, Exports) with mandatory no-ground-truth caption.
6. **Stage 11–15 — Testing, Playwright E2E, Preservation Audit & Final Acceptance Report.**
