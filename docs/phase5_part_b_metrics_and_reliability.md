# GAMuT Phase 5 — Part B: Metrics & Reliability

## 1. Permitted Metrics (`src/gamut/part_b/metrics.py`, §8.3)

All Part B metrics are computed strictly from stored PostgreSQL evidence (`workflow`, `variant`, `execution`, `finding`, `capability`) and always carry the mandatory caption:

> **"Native scanner findings. No ground truth. Not a measure of accuracy."**

- **Corpus overview:** `total_workflows`, `unique_workflows`, `duplicate_workflows`, `invalid_yaml_workflows`, `unsupported_workflows`, `unresolved_local_refs_workflows`.
- **Coverage by class:** Numerator = unique workflows with `>= 1` mapped finding in class; denominator = eligible unique workflows in class where scanner capability is `yes` or `partial`.
- **Finding counts & density:** `finding_count` and `finding_density_per_100_workflows` with `completed` workflow denominator.
- **Pairwise Jaccard agreement:** Both workflow-level (`|A ∩ B| / |A ∪ B|`) and `(workflow, class)`-level, reporting intersection and union denominators.
- **Runtime & Reliability:** `min`, `p25`, `median`, `p75`, `p95`, `max`, `mean` (ms) over completed runs; full Section 6.7 status breakdown and `completed / attempted` success rate.

## 2. Prohibited Metrics (Never Computed or Displayed)

Part B **never** computes or displays recall, accuracy, false-positive rate, scanner rankings, best-scanner claims, or a global score.
