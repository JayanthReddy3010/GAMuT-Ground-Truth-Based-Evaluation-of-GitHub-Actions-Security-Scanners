# GAMuT Checkpoint 5 — Fetch Failure Investigation (32 HTTP 404 Candidates)

## Pinned Commit Tree Verification
- `microsoft/agent-lightning` @ `6a48944cbf0cc9a466f067d703b525ad66e262cd` (`2026-12-09T03:22:55Z`): `commit_http=200`, `tree_http=200`, `5` `.github/workflows/` files in tree (`docs.yml`, `pypi-nightly.yml`, `pypi-release.yml`, `skills.yml`, `tests.yml`).
- `microsoft/react-native-macos` @ `08bb337d46844abe24f30178db08b15d12709092` (`2026-12-12T05:52:08Z`): `commit_http=200`, `tree_http=200`, `32` `.github/workflows/` files in tree.

## All 32 Individual Outcomes

| # | Repository | Path | Pinned SHA | Retry HTTP | Tree Check | Final Decision |
|---:|---|---|---|---:|---|---|
| 1 | `microsoft/agent-lightning` | `.github/workflows/backport.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 2 | `microsoft/agent-lightning` | `.github/workflows/badge-apo.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 3 | `microsoft/agent-lightning` | `.github/workflows/badge-azure.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 4 | `microsoft/agent-lightning` | `.github/workflows/badge-calc-x.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 5 | `microsoft/agent-lightning` | `.github/workflows/badge-chartqa.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 6 | `microsoft/agent-lightning` | `.github/workflows/badge-claude-code.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 7 | `microsoft/agent-lightning` | `.github/workflows/badge-compat.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 8 | `microsoft/agent-lightning` | `.github/workflows/badge-examples.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 9 | `microsoft/agent-lightning` | `.github/workflows/badge-latest.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 10 | `microsoft/agent-lightning` | `.github/workflows/badge-rag.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 11 | `microsoft/agent-lightning` | `.github/workflows/badge-spider.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 12 | `microsoft/agent-lightning` | `.github/workflows/badge-tinker.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 13 | `microsoft/agent-lightning` | `.github/workflows/badge-unit.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 14 | `microsoft/agent-lightning` | `.github/workflows/badge-unsloth.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 15 | `microsoft/agent-lightning` | `.github/workflows/benchmark.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 16 | `microsoft/agent-lightning` | `.github/workflows/dashboard.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 17 | `microsoft/agent-lightning` | `.github/workflows/examples-apo.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 18 | `microsoft/agent-lightning` | `.github/workflows/examples-azure.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 19 | `microsoft/agent-lightning` | `.github/workflows/examples-calc-x.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 20 | `microsoft/agent-lightning` | `.github/workflows/examples-chartqa.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 21 | `microsoft/agent-lightning` | `.github/workflows/examples-claude-code.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 22 | `microsoft/agent-lightning` | `.github/workflows/examples-compat.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 23 | `microsoft/agent-lightning` | `.github/workflows/examples-rag.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 24 | `microsoft/agent-lightning` | `.github/workflows/examples-spider.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 25 | `microsoft/agent-lightning` | `.github/workflows/examples-tinker.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 26 | `microsoft/agent-lightning` | `.github/workflows/examples-unsloth.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 27 | `microsoft/agent-lightning` | `.github/workflows/issue-comment.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 28 | `microsoft/agent-lightning` | `.github/workflows/playground.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 29 | `microsoft/agent-lightning` | `.github/workflows/tests-full.yml` | `6a48944cbf` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 30 | `microsoft/react-native-macos` | `.github/workflows/check-nightly.yml` | `08bb337d46` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 31 | `microsoft/react-native-macos` | `.github/workflows/codeql-analysis.yml` | `08bb337d46` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
| 32 | `microsoft/react-native-macos` | `.github/workflows/test-libraries-on-nightlies.yml` | `08bb337d46` | `404` | `absent_from_tree_at_pinned_commit` | Excluded (`fetch_failure`) |
