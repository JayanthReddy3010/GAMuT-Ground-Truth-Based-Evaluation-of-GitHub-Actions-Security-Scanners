# GAMuT Phase 5 — v2 Manifest-to-Execution Reconciliation Report (Checkpoint E)

- **Manifest:** `data/bases/part_a_v2_manifest.json` (`300` accepted cases across `57` base workflows; `12` excluded v1 cases).
- **Expected job grid:** `300` cases × `3` variants (`hardened`, `mutant`, `twin` = `900` unique variants) × `8` active scanners = **`7,200` jobs**.
- **Database reconciliation (`gamut`, `experiment_id = 3`):**
  - Canonical `execution` rows: **`7,200`** (`0` missing, `0` duplicate `(scanner_id, variant_id)` pairs).
  - Raw `result.json` files in `data/runs/part_a_v2/<raw_output_hash>/result.json`: **`7,200/7,200`** present on disk, **`0`** SHA-256 mismatches.
  - `finding` rows linked to `experiment_id = 3`: **`7,877`**.
  - `match` rows linked to `experiment_id = 3`: **`8,350`** (`2,400` each for `overlap`, `lines_2`, `lines_5`; `1,150` for `whole_step`).
  - Protected v1 experiments `1` and `2`: remain absent from PostgreSQL (`0` reconstructed rows); all v1 disk artifacts unchanged.
