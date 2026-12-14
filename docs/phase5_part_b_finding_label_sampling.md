# GAMuT Phase 5 — Part B: Finding-Label Sampling (§27.2)

## 1. Sampling & Labelling (`src/gamut/part_b/sampling.py`)

- **Deduplication:** Findings are deduplicated by `(scanner_id, rule_id, file, line_start)`.
- **Stratified Sampling:** `generate_finding_label_sample` uses a fixed recorded seed (default `42`), targets `30` findings per scanner stratified across weakness classes, records actual sample sizes and shortages, and persists `FindingSampleItem` rows.
- **Human Labelling:** `submit_finding_label` validates `true_positive | false_alarm | unclear` and `false_alarm_reason`, preserving append-only `revision` history, reviewer provenance, and timestamps.
- **No Fabricated Labels or Precision:** All sampled items remain unlabelled until real human decisions are supplied; `compute_finding_label_summary` returns `precision_* = null` whenever `total_human_labels == 0`, and computes Wilson 95% CI + `unclear` bounds only once actual human labels exist.
