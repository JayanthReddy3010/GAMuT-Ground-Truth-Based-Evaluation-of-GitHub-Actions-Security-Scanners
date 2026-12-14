# GAMuT Phase 5 — v2 Metrics Report (Checkpoint E)

**Experiment ID:** `3` (`part-a-benchmark-v2`)  
**Source JSON:** `results/part_a_v2_metrics.json`  
**Primary Tolerance:** `overlap`  

> **Scope & Permitted Metrics Notice (`§6.9`, `§22`):** Recall is computed strictly over evaluable mutants (`TP / (TP + FN)`) using the frozen `truth/capability.yaml`. Non-evaluable (`N/A`) scanner-class pairs are excluded from denominators. No global score, weighted score, scanner ranking, accuracy, or general false-positive rate is computed.

## 1. Per-Scanner, Per-Class Recall (`overlap`)

| Scanner | Weakness Class | Evaluable | TP / N (Recall) | Wilson 95% CI | Cluster Bootstrap 95% CI |
|---|---|---:|---|---|---|---|
| `zizmor` | `excessive_permissions` | No | `N/A` (76 excluded) | — | — |
| `zizmor` | `injection` | Yes | `57/57 (100.0%)` | `0.937–1.000` | `1.000–1.000` |
| `zizmor` | `privileged_triggers` | Yes | `25/30 (83.3%)` | `0.664–0.927` | `0.700–0.967` |
| `zizmor` | `secrets_exposure` | Yes | `0/67 (0.0%)` | `0.000–0.054` | `0.000–0.000` |
| `zizmor` | `unpinned_dependencies` | Yes | `66/70 (94.3%)` | `0.862–0.978` | `0.870–1.000` |
| `poutine` | `excessive_permissions` | Yes | `0/76 (0.0%)` | `0.000–0.048` | `0.000–0.000` |
| `poutine` | `injection` | Yes | `57/57 (100.0%)` | `0.937–1.000` | `1.000–1.000` |
| `poutine` | `privileged_triggers` | Yes | `0/30 (0.0%)` | `0.000–0.114` | `0.000–0.000` |
| `poutine` | `secrets_exposure` | Yes | `0/67 (0.0%)` | `0.000–0.054` | `0.000–0.000` |
| `poutine` | `unpinned_dependencies` | Yes | `0/70 (0.0%)` | `0.000–0.052` | `0.000–0.000` |
| `actionlint` | `injection` | Yes | `54/57 (94.7%)` | `0.856–0.982` | `0.889–1.000` |
| `actionlint` | other 4 classes | No | `N/A` (243 excluded) | — | — |
| `semgrep` | `excessive_permissions` | No | `N/A` (76 excluded) | — | — |
| `semgrep` | `injection` | Yes | `57/57 (100.0%)` | `0.937–1.000` | `1.000–1.000` |
| `semgrep` | `privileged_triggers` | Yes | `25/30 (83.3%)` | `0.664–0.927` | `0.700–0.967` |
| `semgrep` | `secrets_exposure` | Yes | `1/67 (1.5%)` | `0.003–0.080` | `0.000–0.045` |
| `semgrep` | `unpinned_dependencies` | Yes | `66/70 (94.3%)` | `0.862–0.978` | `0.870–1.000` |
| `scharf` | `unpinned_dependencies` | Yes | `66/70 (94.3%)` | `0.862–0.978` | `0.870–1.000` |
| `scharf` | other 4 classes | No | `N/A` (230 excluded) | — | — |
| `gitleaks` | `secrets_exposure` | Yes | `42/67 (62.7%)` | `0.507–0.733` | `0.568–0.689` |
| `gitleaks` | other 4 classes | No | `N/A` (233 excluded) | — | — |
| `scorecard` | `excessive_permissions` | Yes | `75/76 (98.7%)` | `0.929–0.998` | `0.959–1.000` |
| `scorecard` | `injection` | Yes | `54/57 (94.7%)` | `0.856–0.982` | `0.889–1.000` |
| `scorecard` | `privileged_triggers` | Yes | `25/30 (83.3%)` | `0.664–0.927` | `0.700–0.967` |
| `scorecard` | `secrets_exposure` | No | `N/A` (67 excluded) | — | — |
| `scorecard` | `unpinned_dependencies` | Yes | `66/70 (94.3%)` | `0.862–0.978` | `0.870–1.000` |
| `octoscan` | `injection` | Yes | `28/57 (49.1%)` | `0.366–0.617` | `0.310–0.667` |
| `octoscan` | `privileged_triggers` | Yes | `30/30 (100.0%)` | `0.886–1.000` | `1.000–1.000` |
| `octoscan` | other 3 classes | No | `N/A` (213 excluded) | — | — |

## 2. Safe-Twin Control & Spurious Delta (`overlap`)

- **All 22 evaluable `(scanner, weakness_class)` pairs achieved `100.0%` safe-twin control pass rate** (`0` `spurious_on_twin` outcomes across all `2,400` `overlap` match records).
