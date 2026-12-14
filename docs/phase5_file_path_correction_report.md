# GAMuT — Phase 5 File-Path Correction & Revalidation Report

**Date:** 2026-12-07  
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md`  
**Status:** `PATH CORRECTION VERIFIED — CORRECTED BENCHMARK COMPLETE` *(Human audit remains `pending_human_review`.)*  

---

## 1. Root Cause & Chosen Correction

- **Root Cause:** In `src/gamut/scanners/workspace.py`, `prepare_workspace(..., input_shape="file")` previously wrote `root / Path(norm_primary).name`, stripping `.github/workflows/` from the container path `/work/<filename>`. All 5 file-shaped scanners (`zizmor`, `semgrep`, `octoscan`, `actionlint`, `gitleaks`) therefore reported basename-only `Finding.file` values, which failed exact path equality against `Case.expected_file` (`.github/workflows/<filename>`) in `triggers.sql` (`_gamut_finding_matches_case`) and were classified as `related_non_matching`.
- **Selected Correction (Approach A — Preserve original relative path):**
  - Updated `src/gamut/scanners/workspace.py` (`input_shape != "repo"`) to place the single primary workflow at `root / norm_primary` (e.g., `/work/.github/workflows/<filename>`), keeping `files_count = 1`, `is_repo = False`, read-only `/work:ro` mount, and zero unrelated files or `.git` directories.
  - Empirically verified all 5 file-shaped Docker scanners report `.github/workflows/<filename>` under Approach A, while the 3 repo-shaped scanners (`poutine`, `scharf`, `scorecard`) remain unaffected.
- **Experiment Isolation (`experiment_id = 2` vs `1`):**
  - Preserved `experiment_id = 1` (`7,488` manifest + `120` historical executions, `results/part_a_metrics.json`, `results/part_a_execution_summary.json`) completely untouched.
  - Added `experiment_id` filtering to `compute_benchmark_metrics` (`src/gamut/metrics/service.py`) and `--experiment-name` / `--scanners` / `--output-suffix` options to `scripts/run_part_a.py` & `src/gamut/part_a/benchmark.py`.
  - Executed `part-a-benchmark-v2-pathfix` (`experiment_id = 2`) strictly for the 5 affected scanners across the exact 312-case / 936-variant manifest (`936 × 5 = 4,680` runs).

---

## 2. Manifest & Integrity Verification

- **Authoritative Manifest:** `data/bases/part_a_manifest.json` (SHA-256 `9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926`, **unchanged**).
- **Baseline (`experiment_id = 1`):** `7,608` canonical executions (`7,488` manifest + `120` historical) preserved intact.
- **Corrected (`experiment_id = 2`):**
  - `4,680 / 4,680` canonical executions completed (`936` each for `actionlint`, `gitleaks`, `octoscan`, `semgrep`, `zizmor`).
  - `0` failed, `0` timed out, `0` incomplete, `0` missing raw evidence directories under `data/runs/`.
  - `0` outside-manifest matches (`review_status = 'needs_review'` cases excluded).
  - Execution summary (`5` scanners): `attempted=4,680`, `completed=4,680` (`100.0%`), `with_findings=1,696`, `zero_findings=2,984`, median runtime `1,976.0 ms`, p95 runtime `8,228.05 ms`.
- **Exported Artifacts:**
  - `results/part_a_execution_summary_corrected.json`
  - `results/part_a_metrics_corrected.json`
  - `data/runs/logs/part_a_benchmark_corrected.log`

---

## 3. Original (`experiment_id = 1`) vs Corrected (`experiment_id = 2`) Comparison (`overlap`)

*(Unaffected repo-shaped scanners from `experiment_id = 1` shown for completeness: `poutine` injection `64/64 (100.0%)`; `scharf` unpinned `66/71 (93.0%)`; `scorecard` permissions `77/78 (98.7%)`, injection `54/64 (84.4%)`, privileged_triggers `25/30 (83.3%)`, unpinned `66/71 (93.0%)`.)*

| Scanner | Weakness Class | Baseline (`exp=1`) | Corrected (`exp=2`, `overlap`) | Wilson 95% CI | Cluster Bootstrap 95% CI | Twin Control (`exp=2`) |
|---|---|---:|---:|---|---|---:|
| `zizmor` | `injection` | `0/64 (0.0%)` | **`64/64 (100.0%)`** | `[0.943, 1.000]` | `[1.000, 1.000]` | `64/64 (100.0%)` |
| `zizmor` | `privileged_triggers` | `0/30 (0.0%)` | **`25/30 (83.3%)`** | `[0.664, 0.927]` | `[0.700, 0.967]` | `30/30 (100.0%)` |
| `zizmor` | `secrets_exposure` | `0/69 (0.0%)` | **`2/69 (2.9%)`** | `[0.008, 0.100]` | `[0.000, 0.075]` | `69/69 (100.0%)` |
| `zizmor` | `unpinned_dependencies` | `0/71 (0.0%)` | **`66/71 (93.0%)`** | `[0.846, 0.970]` | `[0.849, 0.986]` | `71/71 (100.0%)` |
| `semgrep` | `injection` | `0/64 (0.0%)` | **`64/64 (100.0%)`** | `[0.943, 1.000]` | `[1.000, 1.000]` | `64/64 (100.0%)` |
| `semgrep` | `privileged_triggers` | `0/30 (0.0%)` | **`25/30 (83.3%)`** | `[0.664, 0.927]` | `[0.700, 0.967]` | `30/30 (100.0%)` |
| `semgrep` | `secrets_exposure` | `0/69 (0.0%)` | **`3/69 (4.3%)`** | `[0.015, 0.120]` | `[0.000, 0.092]` | `69/69 (100.0%)` |
| `semgrep` | `unpinned_dependencies` | `0/71 (0.0%)` | **`66/71 (93.0%)`** | `[0.846, 0.970]` | `[0.849, 0.986]` | `71/71 (100.0%)` |
| `actionlint` | `injection` | `0/64 (0.0%)` | **`57/64 (89.1%)`** | `[0.791, 0.946]` | `[0.814, 0.955]` | `57/64 (89.1%)` (`7` `spurious_on_twin`) |
| `gitleaks` | `secrets_exposure` | `0/69 (0.0%)` | **`42/69 (60.9%)`** | `[0.491, 0.715]` | `[0.549, 0.677]` | `69/69 (100.0%)` |
| `octoscan` | `injection` | `0/64 (0.0%)` | **`28/64 (43.8%)`** | `[0.323, 0.559]` | `[0.276, 0.603]` | `64/64 (100.0%)` |
| `octoscan` | `privileged_triggers` | `0/30 (0.0%)` | **`30/30 (100.0%)`** | `[0.886, 1.000]` | `[1.000, 1.000]` | `30/30 (100.0%)` |

### Sensitivity Across Tolerances (`experiment_id = 2`)
- `octoscan` (`injection`): `28/64 (43.8%)` (`overlap`) → `52/64 (81.2%)` (`lines_2` & `lines_5`) → `22/64 (34.4%)` (`whole_step`).
- `actionlint` (`injection`): `57/64 (89.1%)` (`overlap`) → `54/64 (84.4%)` (`lines_2` & `lines_5`) → `62/64 (96.9%)` (`whole_step`).
- `zizmor` & `semgrep` (`unpinned_dependencies`): `66/71 (93.0%)` (`overlap`/`lines_2`/`lines_5`) → `68/68 (100.0%)` (`whole_step`, `3` `U3` container cases excluded from `whole_step`).
- `zizmor` (`privileged_triggers`): `25/30 (83.3%)` (`overlap`/`lines_2`/`lines_5`) → `0/30 (0.0%)` (`whole_step`, because trigger-level findings occur outside step ranges).

---

## 4. Regression & Human-Audit Validity

- **Tests & Quality:** `ruff check src tests` (**All checks passed!**), `git diff --check` (**Passed**), and `.venv/bin/pytest -v` (**119 passed, 0 failed, 0 skipped in 34.02s**, including `test_file_path_preservation_and_separate_corrected_experiment`), followed by restoring the baseline DB and running `experiment_id = 2`.
- **Human Audit Validity:** Because the path correction modified only the ephemeral scanner workspace layout and did not alter any workflow YAML, diff, or ground-truth case, the existing 60-case blinded audit sample (`data/audit/part_a_audit_sample.json`, seed `42`) and `docs/reviewer_guide.md` remain 100% valid. Human audit remains `pending_human_review`.
