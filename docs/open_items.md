# GAMuT — Open Items to Verify (Plan Section 20)

Updated after Phase 1 targeted remediation (see [docs/probe_report.md](probe_report.md) and [scanners.lock](../scanners.lock)).

1. **Reference dataset:** Exact commit or release of `github.com/sparkrew/github-actions-security`, actual workflow file count, repository/dataset licence, and whether a Zenodo archive exists. *(Resolves in Phase 5 / Phase 7.)*
2. **Source-repo licences for Part A bases:** Verify permissive licences (`MIT`, `Apache-2.0`, `BSD`) for each selected Part A base workflow. *(Resolves in Phase 5.)*
3. **Scanner pinned versions & offline behaviour (RESOLVED in Phase 1; pending human freeze):**
   - **Resolved:** All 8 active scanners (`zizmor 1.33.1 --persona=regular`, `poutine 1.1.6`, `actionlint 1.7.12`, `semgrep 1.188.0`, `scharf 1.4.2` replacing `frizbee 0.1.12`, `gitleaks 8.30.1 --redact`, `scorecard 5.7.0 --local`, `octoscan 0.1.7` external GPL-3.0 binary) ran reproducibly with `--network none`.
   - **Pending human review/freeze:** Approve and freeze `truth/capability.yaml` and `truth/rule_mappings/*.yaml` (including `poutine` catalogue-only candidate rules).
4. **Offline commit SHAs for pinned-action twins:** Determine how valid 40-hex commit SHAs are obtained offline. *(Resolves in Phase 2.)*
5. **Final operator list & attacker-controlled contexts:** Finalize Section 6.2 operator catalog and maintained context list. *(Resolves in Phase 2.)*
6. **Fake-token formats (RESOLVED for GitHub PAT in Phase 1):** Verified `[SYNTHETIC_GITHUB_TOKEN]` in `data/probes/vuln_secrets.yml` is detected by `gitleaks 8.30.1` (`github-pat`) and not allow-listed. Additional fake formats to be verified in Phase 2.
7. **Optional RQ3 & LLM-baseline scope:** Confirm inclusion of RQ3 robustness variants and LLM-baseline experiment. *(Resolves in Phase 9 / Phase 10.)*
8. **Per-class sample sizes & evaluability:** Record actual achieved counts per class (target >= 30) after freezing `truth/capability.yaml`. *(Resolves in Phase 1 / Phase 5.)*
9. **AI provider & institutional ethics rules:** Confirm AI model/provider terms and institutional ethics rules. *(Resolves before Phase 9.)*
10. **Phase 0 implementation parameters:** Default `lease_seconds` for worker execution leases and exact `job.type` enum strings. *(Resolves in Phase 3.)*
