# GAMuT Reproducibility Guide

**Purpose:** Explains GAMuT's pinned software locks, scientific datasets, raw execution evidence, hash verification, and verified reproducibility boundaries.

---

## 1. Pinned Lockfiles & Canonical Checkpoint

| Artifact | Purpose | Verified SHA-256 |
|---|---|---|
| [`uv.lock`](../uv.lock) | Locked Python `>=3.13,<3.14` dependencies | `dce637f28cccd268f77b24f2d4490b733d285baff310a084c240391211068bc9` |
| [`frontend/package-lock.json`](../frontend/package-lock.json) | Locked React/Vite/TypeScript/Playwright dependencies (`lockfileVersion: 3`) | `02a61c0eb37013d85040522efab2ca1fe2ae46146ec99ea2cef60c6a918d40e0` |
| [`scanners.lock`](../scanners.lock) | Pinned 8 scanner versions, binary/image digests, and Semgrep rule pin | `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81` |
| [`data/seed/gamut_seed.sql.gz`](../data/seed/gamut_seed.sql.gz) | Canonical PostgreSQL seed (`3,509,297` bytes) | `697b817712ca472d94024c1204edac0e091b3f5fad49b8244481d15c48962725` |

At the R4/R5 repository checkpoint (`36,901` tracked files, `128,924,950` bytes total), the repository includes `32,809` raw scanner execution evidence files under `data/runs/` (largest scientific manifest: `data/corpus/manifests/part_b_step4_exp21_execution_manifest.json` at `2,484,304` bytes).

---

## 2. Scientific Directories Included in the Repository

- `truth/`: Capability matrix (`capability.yaml`) and human-verified `rule_mappings/`.
- `data/bases/`: Part A base workflow manifests (`part_a_manifest.json`, `part_a_v2_manifest.json`).
- `data/cases/` & `data/cases_v2/`: `(original, hardened, mutant, twin)` workflow triplets.
- `data/corpus/`: Licence-verified Part B real-world workflows and batch manifests.
- `data/audit/`: Ground-truth audit sample artifacts.
- `data/lab/`: Baseline Interactive Lab case variants.
- `data/probes/`: Synthetic offline scanner validation probes.
- `data/runs/`: Content-addressed raw scanner outputs (`stdout.txt`, `stderr.txt`, `result.json`, `metadata.json` under `<sha256>/`, plus `part_a_v2/`, `part_b/`, `exp_15/`, `exp_16/`). Runtime `.log` files and ephemeral `data/uploads/` are excluded by `.gitignore`.
- `results/`: Exported Part A/B metrics, validation, and inventory JSONs.

---

## 3. Verifying Raw Evidence & Seed Integrity

```bash
# 1. Verify seed archive integrity
gzip -t data/seed/gamut_seed.sql.gz
sha256sum data/seed/gamut_seed.sql.gz scanners.lock uv.lock frontend/package-lock.json

# 2. Verify all 8 scanner container identities and Semgrep rules
./gamut.sh verify-scanners   # or .\gamut.ps1 verify-scanners on Windows
```

Raw evidence hashes are computed by `src/gamut/runs/evidence.py` (`verify_evidence_hash`):
- When `result.json` exists, `raw_output_hash = SHA-256(result.json bytes)`.
- Otherwise, `raw_output_hash = SHA-256(stdout.txt + "\n---STDERR---\n" + stderr.txt)`.
All `3,604` distinct `raw_output_hash` / `batch_raw_output_hash` references in the restored canonical seed resolve 100% (`0` missing) against `data/runs/`.

---

## 4. Reproducibility Scope & Verified Boundaries

- **Verified:** Clean-clone bootstrap, isolated blank-database Alembic migration and seed restoration, idempotent re-setup, all-8-scanner identity verification, and Interactive Lab `zizmor` execution on both Ubuntu and native Windows; plus 8-scanner real-container execution (`test_phase3_real_scanners.py`), 90-test backend regression suite, frontend TypeScript/production build, and Playwright E2E on Ubuntu.
- **Environmental Limitations:** Pristine-OS installation (host lacking Python/`uv`/Node/Docker), cold Docker installation, cold scanner image builds from an empty Docker daemon, and live external AI provider execution were not executed in clean-clone verification. Cross-platform bit-for-bit identity of newly generated scanner stdout/stderr timestamps is not assumed; historical evidence is preserved verbatim in `data/runs/`.
