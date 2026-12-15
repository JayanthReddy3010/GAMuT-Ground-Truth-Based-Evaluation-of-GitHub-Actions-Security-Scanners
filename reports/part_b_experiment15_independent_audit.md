# GAMuT — Experiment #15 Independent Verification Report (Stage A)

**Verdict:** **PASS**
**Experiment ID:** `15` (`part-b-corpus-batch2`, `manifest_hash`: `53a547de6d89d2e4035c0d573c1aef3537ae57b62bf0217364f5b1b5b56e74ef`)

## Summary of Directly Verified Evidence (`gamut` DB + `data/runs/exp_15/`)
- **Workflows:** `30` (`IDs 156–185`, `all_valid=True`, `4` `microsoft/agent-lightning` + `26` `microsoft/react-native-macos`).
- **Canonical Executions:** `240` (`112` `completed_with_findings`, `128` `completed_zero_findings`, `0` `failed`, `0` `timed_out`, `0` `unsupported`, `0` noncanonical retries, `0` duplicate canonical rows).
- **Per-Scanner Findings (Total `703`):** `actionlint`: `23`, `gitleaks`: `0`, `octoscan`: `0`, `poutine`: `34`, `scharf`: `94`, `scorecard`: `122`, `semgrep`: `119`, `zizmor`: `311`.
- **Evidence Integrity:** `11 / 11` raw JSON files in `data/runs/exp_15/` verified on disk with `sha256_match = True`.
- **Preservation:** Experiment `#7` unchanged (`702` total = `624` canonical + `78` noncanonical); Part A Experiment `#3` unchanged (`7,200` canonical); `5/5` protected SHA-256 hashes MATCH; `gamut` triggers unchanged.
