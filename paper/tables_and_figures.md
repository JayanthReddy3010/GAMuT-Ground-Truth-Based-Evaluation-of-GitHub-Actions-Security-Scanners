# GAMuT — Verified Tables & Figure Specifications

All values generated directly from `results/part_a_v2_metrics_e2.json` and `gamut` PostgreSQL (`Experiment #3` and `Experiment #21`).

## Table 1: Part A Differential Match Outcomes Across Four Tolerances (Experiment #3)

| Tolerance | `correct_detection` | `missed` | `wrong_location` | `unsupported` | `spurious_on_twin` | Total |
|---|---:|---:|---:|---:|---:|---:|
| `overlap` | 794 | 438 | 30 | 1138 | 0 | 2400 |
| `lines_2` | 817 | 439 | 6 | 1138 | 0 | 2400 |
| `lines_5` | 816 | 444 | 2 | 1138 | 0 | 2400 |
| `whole_step` | 615 | 301 | 30 | 1138 | 0 | 2084 |

## Table 2: Part A Per-Scanner × Per-Class Recall (Primary `overlap` Tolerance)

| Scanner | Weakness Class | TP / Denom (Recall) | Wilson 95% CI | Cluster Bootstrap 95% CI | Excluded Unsupported |
|---|---|---:|---|---|---:|
| `zizmor` | `excessive_permissions` | N/A | N/A | N/A | 76 |
| `zizmor` | `injection` | 57/57 (100.0%) | [0.937, 1.000] | [1.000, 1.000] | 0 |
| `zizmor` | `privileged_triggers` | 25/30 (83.3%) | [0.664, 0.927] | [0.700, 0.967] | 0 |
| `zizmor` | `secrets_exposure` | 0/67 (0.0%) | [0.000, 0.054] | [0.000, 0.000] | 0 |
| `zizmor` | `unpinned_dependencies` | 66/70 (94.3%) | [0.862, 0.978] | [0.870, 1.000] | 0 |
| `poutine` | `excessive_permissions` | 0/76 (0.0%) | [0.000, 0.048] | [0.000, 0.000] | 0 |
| `poutine` | `injection` | 57/57 (100.0%) | [0.937, 1.000] | [1.000, 1.000] | 0 |
| `poutine` | `privileged_triggers` | 0/30 (0.0%) | [0.000, 0.114] | [0.000, 0.000] | 0 |
| `poutine` | `secrets_exposure` | 0/67 (0.0%) | [0.000, 0.054] | [0.000, 0.000] | 0 |
| `poutine` | `unpinned_dependencies` | 0/70 (0.0%) | [0.000, 0.052] | [0.000, 0.000] | 0 |
| `actionlint` | `excessive_permissions` | N/A | N/A | N/A | 76 |
| `actionlint` | `injection` | 54/57 (94.7%) | [0.856, 0.982] | [0.889, 1.000] | 0 |
| `actionlint` | `privileged_triggers` | N/A | N/A | N/A | 30 |
| `actionlint` | `secrets_exposure` | N/A | N/A | N/A | 67 |
| `actionlint` | `unpinned_dependencies` | N/A | N/A | N/A | 70 |
| `semgrep` | `excessive_permissions` | N/A | N/A | N/A | 76 |
| `semgrep` | `injection` | 57/57 (100.0%) | [0.937, 1.000] | [1.000, 1.000] | 0 |
| `semgrep` | `privileged_triggers` | 25/30 (83.3%) | [0.664, 0.927] | [0.700, 0.967] | 0 |
| `semgrep` | `secrets_exposure` | 1/67 (1.5%) | [0.003, 0.080] | [0.000, 0.045] | 0 |
| `semgrep` | `unpinned_dependencies` | 66/70 (94.3%) | [0.862, 0.978] | [0.870, 1.000] | 0 |
| `scharf` | `excessive_permissions` | N/A | N/A | N/A | 76 |
| `scharf` | `injection` | N/A | N/A | N/A | 57 |
| `scharf` | `privileged_triggers` | N/A | N/A | N/A | 30 |
| `scharf` | `secrets_exposure` | N/A | N/A | N/A | 67 |
| `scharf` | `unpinned_dependencies` | 66/70 (94.3%) | [0.862, 0.978] | [0.870, 1.000] | 0 |
| `gitleaks` | `excessive_permissions` | N/A | N/A | N/A | 76 |
| `gitleaks` | `injection` | N/A | N/A | N/A | 57 |
| `gitleaks` | `privileged_triggers` | N/A | N/A | N/A | 30 |
| `gitleaks` | `secrets_exposure` | 42/67 (62.7%) | [0.507, 0.733] | [0.568, 0.689] | 0 |
| `gitleaks` | `unpinned_dependencies` | N/A | N/A | N/A | 70 |
| `scorecard` | `excessive_permissions` | 75/76 (98.7%) | [0.929, 0.998] | [0.959, 1.000] | 0 |
| `scorecard` | `injection` | 54/57 (94.7%) | [0.856, 0.982] | [0.889, 1.000] | 0 |
| `scorecard` | `privileged_triggers` | 25/30 (83.3%) | [0.664, 0.927] | [0.700, 0.967] | 0 |
| `scorecard` | `secrets_exposure` | N/A | N/A | N/A | 67 |
| `scorecard` | `unpinned_dependencies` | 66/70 (94.3%) | [0.862, 0.978] | [0.870, 1.000] | 0 |
| `octoscan` | `excessive_permissions` | N/A | N/A | N/A | 76 |
| `octoscan` | `injection` | 28/57 (49.1%) | [0.366, 0.617] | [0.310, 0.667] | 0 |
| `octoscan` | `privileged_triggers` | 30/30 (100.0%) | [0.886, 1.000] | [1.000, 1.000] | 0 |
| `octoscan` | `secrets_exposure` | N/A | N/A | N/A | 67 |
| `octoscan` | `unpinned_dependencies` | N/A | N/A | N/A | 70 |

## Table 3: Part B Experiment #21 Findings Split by Unresolved Local References

| Unresolved Local Refs | Workflows | Scanner | Findings | Findings / Workflow |
|---|---:|---|---:|---:|
| `False` | 494 | `actionlint` | 340 | 0.69 |
| `False` | 494 | `gitleaks` | 0 | 0.00 |
| `False` | 494 | `octoscan` | 0 | 0.00 |
| `False` | 494 | `poutine` | 440 | 0.89 |
| `False` | 494 | `scharf` | 1039 | 2.10 |
| `False` | 494 | `scorecard` | 1687 | 3.41 |
| `False` | 494 | `semgrep` | 1172 | 2.37 |
| `False` | 494 | `zizmor` | 2233 | 4.52 |
| `True` | 156 | `actionlint` | 176 | 1.13 |
| `True` | 156 | `gitleaks` | 0 | 0.00 |
| `True` | 156 | `octoscan` | 0 | 0.00 |
| `True` | 156 | `poutine` | 173 | 1.11 |
| `True` | 156 | `scharf` | 322 | 2.06 |
| `True` | 156 | `scorecard` | 498 | 3.19 |
| `True` | 156 | `semgrep` | 432 | 2.77 |
| `True` | 156 | `zizmor` | 1646 | 10.55 |
