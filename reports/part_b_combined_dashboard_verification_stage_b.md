# GAMuT — Combined Part B Dashboard Verification Report (Stage B)

**Verdict:** **PASS**
**Scope:** Combined Experiments `#7` (`78` workflows) + `#15` (`30` workflows) + `3` invalid = `111` imported workflows.

## Verified Metrics (DB vs API vs Live Browser)
- **KPIs:** `Imported Workflows 111`, `Eligible Workflows 108`, `Excluded Workflows 3`, `Repositories 11`, `Organisations 5`, `Unique Valid 108`, `Duplicates 0`, `Invalid YAML 3`, `Unsupported 48`, `Unresolved Local Refs 48`.
- **8-Scanner Combined Totals:** `108/108` (`100.0%`, `0` failed, `0` timed out, `0` unsupported); `1,579` total native findings (`actionlint 55`, `gitleaks 0`, `octoscan 0`, `poutine 98`, `scharf 184`, `scorecard 278`, `semgrep 260`, `zizmor 704`).
- **Mandatory Disclaimer & Separation:** `"Native scanner findings. No ground truth. Not a measure of accuracy."` visible; Part A (`Experiment #3`) and Part B (`#7`, `#15`) strictly separated; `Finding-Label Sample` (`180` items, `0` human labels) shows withheld precision.
- **Responsive Browser Checks (`1440×900`, `768×900`, `390×844`):** `0` console errors, `0` HTTP `>= 400` requests (`47` requests), `0` horizontal page overflow (`scrollWidth <= innerWidth`, `hScrolled: false` on all views).
- *(Limitation: Standalone `@playwright/test` is not installed in WSL; browser verification used the built-in browser subagent.)*
