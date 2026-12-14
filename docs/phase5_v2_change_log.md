# GAMuT Phase 5 — v2 Remediation Change Log (Checkpoint C)

**Date:** 2026-12-08  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`  
**Specification:** `docs/gamut_phase5_v2_remediation_spec.md`

---

## 1. Limited Reference Database Rehydration (Authorization 1)

- **Disclosed v1 DB Loss:** Original v1 `case`, `variant`, `experiment` (`1` and `2`), `execution`, `finding`, and `match` rows in PostgreSQL `gamut` were lost when `tests/conftest.py` truncated `gamut` prior to `gamut_test` isolation. All on-disk v1 artifacts (`part_a_manifest.json`, `part_a_audit_sample.json`, `340` `data/cases/` dirs, `19,354` `data/runs/` files, `results/part_a_*.json`) remain 100% intact.
- **Rehydrated Reference Records Only (No v1 Case/Experiment Reconstruction):**
  - `scanner`: `8` pinned rows synced from verified `scanners.lock` (`SHA-256: 0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81`).
  - `capability`: `40` rows synced from verified `truth/capability.yaml` (`SHA-256: 6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d`).
  - `rule_mapping`: `17` rows synced from `truth/rule_mappings/*.yaml`.
  - `workflow`: `57` reference base rows rehydrated after SHA-256 verification against `data/bases/part_a_manifest.json` (`9eef8358...`) and `data/cases/wf_*/original.yml`.
  - `experiment` sequence advanced via `setval(..., 2, true)` so IDs `1` and `2` remain preserved as missing historical records (`experiments = 0` at end of Checkpoint C).

---

## 2. Root-Cause Fixes & Case Dispositions

| Root Cause | Code / Data Change | Disposition |
|---|---|---|
| **RC-1 (`I2` undeclared input)** | `src/gamut/mutate/registry.py` (`_select_dispatch_input`), `transforms.py` (`I2`), `predicates.py` (`_declared_dispatch_inputs`) | `7` cases without declared string inputs excluded (`4, 23, 43, 82, 116, 126, 170`: `i2_no_declared_string_dispatch_input`); `3` cases with valid declared string inputs retained/regenerated (`101, 230, 305`) |
| **RC-2 (`I1`/`I3` `issue_comment`)** | `registry.py` (`_select_event_context`), `transforms.py`, `predicates.py` (`_is_context_valid_for_triggers`) | `10` cases (`284–291, 330, 331`) regenerated using `github.event.comment.body` (`COMMENT_BODY`) |
| **RC-3 (`I3` safe twin `GITHUB_ENV`)** | `transforms.py` (`tr '\r\n' '  '` + `EOF_GAMUT_SAFE_VALUE` heredoc), `predicates.py` (`_has_unsafe_github_env_write`) | All `27` `I3` cases regenerated with newline-injection-safe twins |
| **RC-4 (`S3` post-`exit`)** | `registry.py` (`_ends_with_terminating_exit`) | `3` cases (`3, 22, 100`) retargeted to reachable non-`exit` `run:` steps in their base workflows; all `24` `S3` cases pass |
| **RC-5 (`P2` reusable caller)** | `registry.py` excludes `uses:` reusable-caller jobs from `P2` | `2` cases (`220, 224`) excluded (`callee_permissions_unverifiable_under_25_3`) without fetching callees (`§25.3`) |
| **RC-6 (`S2` external reusable trust)** | `src/gamut/part_a/v2.py` (`OWNER_EXCLUDED_V1_CASES`, `CASE_LIMITATION_NOTES`) | `218, 222` excluded (`external_trust_unverified`); `108` (`apple/swift-argument-parser` -> `swiftlang/github-workflows`) retained with explicit `§25.3` limitation note |
| **RC-7 (`U3` `NODE_DIGEST`)** | `src/gamut/part_a/v2.py` (`OWNER_EXCLUDED_V1_CASES`) | `298` excluded (`unverified_synthetic_image_digest`); no digest fabricated |

---

## 3. v2 Dataset & Audit Sample Summary

- **Manifest:** `data/bases/part_a_v2_manifest.json` (`SHA-256: c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b`)
- **Cases:** `300` accepted (`1,200` variants in `data/cases_v2/`), `12` excluded (`312` total v1 cases accounted for), `57` active bases:
  - `excessive_permissions`: `76` cases (`35` bases)
  - `unpinned_dependencies`: `70` cases (`34` bases)
  - `secrets_exposure`: `67` cases (`42` bases)
  - `injection`: `57` cases (`30` bases)
  - `privileged_triggers`: `30` cases (`30` bases)
- **Audit sample:** `data/audit/part_a_v2_audit_sample.json` (`SHA-256: 8098e480bd05bdb4a8ee5deeb43bd88a2e4f962bae9c238d89f13b022fce13ad`, `seed=42`, `60` sampled of `300` accepted v2 cases).
