# GAMuT — Open Items to Verify (Plan Section 20)

These items are explicitly marked **[VERIFY]** or open in `GAMuT_Final_Implementation_Plan.md` and must be probed or resolved before relying on them in Phases 1–9:

1. **Reference dataset:** Exact commit or release of `github.com/sparkrew/github-actions-security`, actual workflow file count, repository/dataset licence, and whether a Zenodo archive exists. *(Resolves in Phase 5 / Phase 7.)*
2. **Source-repo licences for Part A bases:** Verify permissive licences (`MIT`, `Apache-2.0`, `BSD`) for each selected Part A base workflow. *(Resolves in Phase 5.)*
3. **Scanner pinned versions & offline behaviour:** Probe all 8 scanners (`zizmor`, `poutine`, `actionlint`, `Semgrep`, `frizbee`, `Gitleaks`, `OpenSSF Scorecard`, `Octoscan`) per Section 24.3, including `frizbee` reference resolution, `Scorecard` local-mode checks, `Octoscan` maintenance/rules, and `poutine` repo input. *(Resolves in Phase 1.)*
4. **Offline commit SHAs for pinned-action twins:** Determine how valid 40-hex commit SHAs are obtained offline (corpus SHAs or precomputed local lookup table). *(Resolves in Phase 2.)*
5. **Final operator list & attacker-controlled contexts:** Finalize the Section 6.2 operator catalog and maintained list of attacker-controlled event contexts. *(Resolves in Phase 2.)*
6. **Fake-token formats:** Verify which generated fake-token formats are not allow-listed by Gitleaks or other scanners. *(Resolves in Phase 1 / Phase 2.)*
7. **Optional RQ3 & LLM-baseline scope:** Confirm inclusion of RQ3 robustness variants and the optional LLM-baseline experiment. *(Resolves in Phase 9 / Phase 10.)*
8. **Per-class sample sizes & evaluability:** Record actual achieved counts per class (target >= 30) and evaluable counts after freezing `truth/capability.yaml`. *(Resolves in Phase 1 / Phase 5.)*
9. **AI provider & institutional ethics rules:** Confirm AI model/provider terms and institutional research ethics rules for public-software studies. *(Resolves before Phase 9.)*
10. **Phase 0 implementation parameters:** Default `lease_seconds` for worker execution leases and exact `job.type` enum strings. *(Resolves in Phase 3.)*
