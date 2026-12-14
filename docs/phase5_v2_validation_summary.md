# GAMuT Phase 5 — v2 Dataset Validation Summary (Checkpoint D)

**Validated At:** 2026-12-07T19:24:21.452622+00:00  
**Dataset Version:** `part_a_v2` (`SHA-256: c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b`)  
**Overall Status:** **PASS**

## 1. Dataset Scope & Case Accounting
- **Accepted v2 cases validated:** `300` (`100%` of `part_a_v2_manifest.json`)
- **Excluded v1 cases verified:** `12` (`all_12_verified = True`)
- **RC-1 (`I2`) 10-case accounting:** `7` excluded (`4, 23, 43, 82, 116, 126, 170`), `3` accepted (`101 -> 107`, `230 -> 247`, `305 -> 238`).

## 2. Validation Results (All 14 Categories)

| # | Category | Attempted | Passed | Failed | Denominator | Status |
|---|---|---:|---:|---:|---:|---|
| 1 | Safe YAML parsing | 300 | 300 | 0 | 300 | **PASS** |
| 2 | GitHub Actions workflow JSON schema validity | 300 | 300 | 0 | 300 | **PASS** |
| 3 | Trigger-aware event-context validity | 300 | 300 | 0 | 300 | **PASS** |
| 4 | Mutation precondition validity | 300 | 300 | 0 | 300 | **PASS** |
| 5 | Mutant semantic predicate validity | 300 | 300 | 0 | 300 | **PASS** |
| 6 | Safe-twin validity | 300 | 300 | 0 | 300 | **PASS** |
| 7 | Hardened-base cleanliness | 300 | 300 | 0 | 300 | **PASS** |
| 8 | Exact diff and line-range isolation | 300 | 300 | 0 | 300 | **PASS** |
| 9 | Provenance and source-licence records | 300 | 300 | 0 | 300 | **PASS** |
| 10 | Fake-token policy compliance | 300 | 300 | 0 | 300 | **PASS** |
| 11 | Offline digest provenance | 300 | 300 | 0 | 300 | **PASS** |
| 12 | Operator and weakness-class consistency | 300 | 300 | 0 | 300 | **PASS** |
| 13 | Duplicate and manifest integrity checks | 300 | 300 | 0 | 300 | **PASS** |
| 14 | Protected v1 checksum verification | 10 | 10 | 0 | 10 | **PASS** |

### Safe-Twin Sub-Assertions (Category 6)
- **6a. Targeted weakness absent in twin:** `300/300` (`PASS`)
- **6b. `I3` `GITHUB_ENV` newline-injection safety:** `27/27` (`PASS`)

## 3. Database & Scanner-Set Verification
- **Connected DB (read-only `SELECT`s):** `gamut` (`workflows=57`, `cases=300`, `variants=1200`, `scanners=8`, `capabilities=40`, `rule_mappings=17`, `experiments=0`, `executions=0`, `findings=0`, `matches=0`, `audits=0`)
- **Scanner set consistent (`zizmor, poutine, actionlint, semgrep, scharf, gitleaks, scorecard, octoscan`):** `True` (`frizbee -> scharf` probes present: `True`)

## 4. Known Limitations
- `case 108` (`S2`, `apple/swift-argument-parser` -> `swiftlang/github-workflows`) carries explicit `§25.3` limitation: external reusable workflow was not fetched or analysed; callee permissions/safety were not verified.
- Original v1 `experiment` (`1, 2`), `execution`, `finding`, and `match` rows in PostgreSQL were lost prior to `gamut_test` isolation; all on-disk v1 files and checksums remain 100% intact.
