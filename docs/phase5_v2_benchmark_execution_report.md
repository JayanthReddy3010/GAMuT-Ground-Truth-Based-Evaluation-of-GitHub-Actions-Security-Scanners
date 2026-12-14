# GAMuT Phase 5 — v2 Benchmark Execution Report (Checkpoint E)

**Date:** 2026-12-08  
**Experiment ID:** `3` (`part-a-benchmark-v2`, `source='benchmark'`)  
**Manifest:** `data/bases/part_a_v2_manifest.json` (`SHA-256: c0f6671e92d9b5c17c25dc36226a06d08f37490b651ffd294798aa9ffcae2d8b`)  
**Raw Evidence Namespace:** `data/runs/part_a_v2/` (`7,200/7,200` `result.json` SHA-256 verified, `0` mismatches)

---

## 1. Pre-Execution Audit (E.1)

- Verified `part_a_v2_manifest.json` (`300` accepted cases, `12` excluded cases), Checkpoint D report (`56e4af9e...`) & summary (`e2a98344...`), `truth/capability.yaml` (`6870829e...`, `frozen: true`, `review_status: approved`), `scanners.lock` (`0084ea4d...`, `8` active scanners), `17` rule mappings, `954G` free disk space, healthy `gamut-postgres` (`experiment_id_seq.last_value = 2`), and all 8 pinned scanner Docker images.

## 2. Execution Matrix & Summary (E.2–E.5)

- **Expected & Attempted Canonical Executions:** `300` cases × `3` variants (`hardened`, `mutant`, `twin`) × `8` scanners = **`7,200` executions**.
- **Completed:** **`7,200/7,200` (`100.0%`)** — `2,737` `completed_with_findings`, `4,463` `completed_zero_findings`, `0` `unsupported`, `0` `skipped`, `0` `failed`, `0` `timed_out`, `0` `incomplete`, `0` duplicates.
- **Database Records (`gamut`, `experiment_id = 3`):** `7,200` canonical `execution` rows, `7,877` `finding` rows, `8,350` `match` rows (across 4 tolerances). IDs `1` and `2` remain preserved as missing historical records.
- **Outputs:** `results/part_a_v2_execution_summary.json`, `results/part_a_v2_metrics.json`, `data/runs/part_a_v2/benchmark_v2.log`.
