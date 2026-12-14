# GAMuT Phase 5 — Checkpoint G Acceptance Report (`part_a_v2`)

## Acceptance Decision: **ACCEPTED WITH LIMITATIONS**

All `60` owner human review decisions have been recorded, verified against `data/audit/part_a_v2_audit_sample.json`, and preserved without modifying any benchmark data, ground truth, or protected artifacts. Accepted with documented limitations due to the single-author protocol deviation and absence of separate per-case narrative observations/timestamps.

---

## 1. Scope & Generated Deliverables

- **Scope:** Checkpoint G — Single-author human examination and decision recording for all `60` cases in `data/audit/part_a_v2_audit_sample.json` (`sampling_seed = 42`).
- **Generated Deliverables:**
  1. [phase5_single_author_review_decisions.json](file:////wsl$/Ubuntu/home/gjaya/gamut/results/phase5_single_author_review_decisions.json)  
     SHA-256: `e3227c107c8b3749cff0089ac7ad5cb85a2fa0d068e404458121e804eb14f4d4`
  2. [phase5_single_author_review_report.md](file:////wsl$/Ubuntu/home/gjaya/gamut/docs/phase5_single_author_review_report.md)  
     SHA-256: `ecebdbe7c37cb816bdfa06b788eb46c6ade72f6afe3faa9866fd31fd31226437`

---

## 2. 60-Case Completeness & Verification Table

| # | Verification Check | Outcome | Verified Evidence |
|---:|---|---|---|
| 1 | Audit sample has `60` unique case IDs (`seed = 42`) | **PASS** | `data/audit/part_a_v2_audit_sample.json`: `len(case_ids) == 60`, `len(set(case_ids)) == 60`, `sampling_seed == 42`. |
| 2 | JSON contains exact same `60` IDs in sample order, no duplicates/extras | **PASS** | `dec_ids == sample_ids` and `len(set(dec_ids)) == 60`. |
| 3 | Every case has all three decisions | **PASS** | All `60` entries contain `realistic`, `weakness_present`, `twin_clean` in `raw_responses` and `normalized_labels`. |
| 4 | Every decision matches owner's table exactly | **PASS** | `60/60` exact match (`Yes`, `Yes`, `Yes` across all `60` rows in exact order). |
| 5 | Normalization is `60` `plausible`, `60` `present`, `60` `clean` | **PASS** | Verified programmatically: `60` `plausible`, `60` `present`, `60` `clean` (`0` `implausible`/`absent`/`not clean`/`uncertain`). |
| 6 | Aggregate counts in Markdown report match JSON | **PASS** | Report Section 4 and JSON `aggregate_counts` both report `60 / 60 / 60`. |
| 7 | Mandatory deviation statement appears verbatim | **PASS** | Exact string check returned `True` in both JSON and Markdown report. |
| 8 | No unsupported observations, evidence, reviewer claims, or kappa | **PASS** | `technical_observations = null`, `evidence = null`, `cohens_kappa_established = false`, no `R1`/`R2`/`R3` claims. |
| 9 | Existing v1 & v2 benchmark artifacts and ground truth unchanged | **PASS** | All `9` protected SHA-256 hashes verified identical; `gamut` DB counts unchanged (`audit = 0`). |
| 10 | No unrelated project files modified | **PASS** | Only Checkpoint G deliverables created (`docs/phase5_single_author_review_report.md`, `results/phase5_single_author_review_decisions.json`, `docs/phase5_checkpoint_g_acceptance_report.md`). |

---

## 3. Testing & Database Isolation Results

- **Automated Test Availability:** No pre-existing pytest suite specifically tests `results/phase5_single_author_review_decisions.json` serialization; therefore, comprehensive read-only structural, schema, hash, and consistency verification was executed via `verify_checkpoint_g.py` (exit code `0`).
- **Test Database Confirmation:** Verified `POSTGRES_DB=gamut_test` resolves to `('gamut_test', 'gamut', 5432)` via `SELECT current_database(), current_user, inet_server_port()` (`check_test_db.py`, exit code `0`). No destructive tests or `gamut` database writes were performed.

---

## 4. Preservation & Limitations

### Protected Hashes (Unchanged)
- `data/bases/part_a_manifest.json`: `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`
- `data/audit/part_a_audit_sample.json`: `1624f3ab545c497f4975ec4e0e338fb5a95d85f89f19e4daae273d6912a4f7bc`
- `data/bases/part_a_v2_manifest.json`: `c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b`
- `data/audit/part_a_v2_audit_sample.json`: `8098e480bd05bdb4a8ee5deeb43bd88a2e4f962bae9c238d89f13b022fce13ad`
- `results/part_a_v2_metrics.json`: `ad0c372c04a71191a67618a490b13bca4b26f733d9ac77196d74fb8b9ea870d6`
- `results/part_a_v2_metrics_e2.json`: `a13342d5c6c7e05ccbb4ffe50c22175fc2d69c23e0dd288f26de9a2ee730be4c`
- `results/part_a_v2_execution_summary.json`: `25878d06b8b4a70ca3de454eae3d533878373d821d2c918de2b9970b3bae2855`
- `scanners.lock`: `0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81`
- `truth/capability.yaml`: `6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d`
- `gamut` DB (`127.0.0.1:5432`): `workflow=57`, `case=300`, `variant=1200`, `experiment=1`, `execution=7200`, `finding=7877`, `match=9284`, `audit=0`.

### Mandatory Deviation Disclosure

> Phase 5 used an AI-assisted technical review process with single-author human examination and adjudication because independent human reviewers were unavailable. This is a documented deviation from the original two-independent-human-reviewer protocol. Human inter-reviewer agreement and Cohen's kappa were not established. AI reviews were advisory and were not treated as independent human ground-truth labels.

### Limitations
1. Single-author review only; two independent human reviewers (`R1`/`R2`), third human adjudicator (`R3`), and Cohen's kappa remain unmet relative to the original plan (§6.10, §27.1).
2. Individual per-case narrative technical observations, narrative evidence strings, and per-case timestamps were not separately supplied beyond the 60-case decision table and are recorded as `null`.
3. External reusable workflow callees (`122`, `246`) remain unverified locally (§25.3 limitation).
