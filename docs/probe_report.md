# GAMuT Phase 1 — Scanner Probe Report (§24.3)

All probes were executed inside pinned `linux/amd64` Docker containers with `--network none`, `--memory 1g`, `--cpus 1`, and a 60s timeout. Raw outputs are preserved in `data/probes/results/<scanner>/<probe_id>.json`.

Active scanner set: **8 scanners** (`zizmor`, `poutine`, `actionlint`, `semgrep`, `scharf`, `gitleaks`, `scorecard`, `octoscan`), with `scharf` (`v1.4.2`) replacing `frizbee` (`v0.1.12`) under the Section 5 fallback rule.

## 1. Exit-Code Classification Tables (Empirical)

| Scanner | `completed_zero_findings` | `completed_with_findings` | `failed` | `unsupported` | Distinction Notes |
|---|---|---|---|---|---|
| **zizmor** (`1.33.1`, `--persona=regular`) | `exit=0` (`[]` JSON) | `exit=10..14` (JSON array) | `exit=1` (invalid input / nonexistent) or `exit=3` (no inputs / malformed YAML) | `exit=3` on empty dir | Cleanly distinguishes zero findings (`0`), findings (`10+`), malformed (`3`), nonexistent (`1`). |
| **poutine** (`1.1.6`) | `exit=0`, `findings=[]` | `exit=0`, `len(findings)>0` | `exit=1` (nonexistent path, non-JSON stderr) | — | **Limitation:** `malformed.yml` returns `exit=0`, `findings=[]`. Relies on §6.4 YAML gate. |
| **actionlint** (`1.7.12`) | `exit=0`, `[]` | `exit=1`, JSON array (exclude `kind='syntax-check'` from recall) | `exit=3` (file read error) or `exit=1` with `kind='syntax-check'` | — | Syntax errors (`syntax-check`) are cleanly distinguishable from `expression` findings in JSON. |
| **semgrep** (`1.188.0`) | `exit=0`, `results=[]`, `errors=[]` | `exit=0`, `len(results)>0` | `exit=2` (nonexistent) or `errors` containing `YAMLError` on malformed | — | Parseable JSON distinguishes `malformed` (`errors` non-empty) from clean zero findings. |
| **scharf** (`1.4.2`) | `exit=0`, `status="complete-clean"` | `exit=0`, `status="complete-with-findings"` | `exit=1`, `status="incomplete"` (`malformed`) or `Error:` (`empty`/`nonexistent`) | — | Replaces `frizbee`. Detects `@v4` and `@main` offline under `SCHARF001` with file & line numbers. |
| **gitleaks** (`8.30.1`) | `exit=0`, `[]` (or `null` JSON) | `exit=1`, JSON array (`--redact` on) | `exit=1` + non-JSON `FTL` stderr (`nonexistent`) | — | Distinguish findings (`exit=1` + valid JSON) from failure (`exit=1` + non-JSON stderr). |
| **scorecard** (`5.7.0`) | `exit=0`, all checks `score=10` | `exit=0`, check `score < 10` with `Warn:` details | `exit=1` (malformed YAML / nonexistent) | `score=-1` on `empty` | Never use aggregate `score`; match on `checks[].details` (`file:line`). |
| **octoscan** (`0.1.7`) | `exit=0`, `[]` | `exit=2`, JSON array | `exit=1` (nonexistent) | Skips online `repo-jacking` | **Limitation:** `malformed.yml` returns `exit=0`, `[]`. External GPL-3.0 binary only. |

## 2. Key Scanner-Specific Empirical Findings

1. **Frizbee → Scharf fallback (§5):** `frizbee actions --dry-run --error` panicked (`exit=2`) under `--network none` (GitHub API lookup), and `frizbee actions list` is inventory-only without classification. Under the §5 fallback rule, `cybrota/scharf` (`v1.4.2`, Apache-2.0) was probed offline (`scharf audit --out json`) and detected both `@v4` and `@main` (`SCHARF001`, `exit=0`, `282ms`). `scharf` replaces `frizbee` in the active 8-scanner set.
2. **Zizmor (`v1.33.1`):** Primary benchmark configuration is pinned to `--persona=regular` (documented default per §24.1). Under `--persona=regular`, `excessive-permissions` did not fire on `permissions: write-all` and is recorded as `"no"` (`not_evaluable`). `--persona=auditor` is documented only as a potential future secondary tuned run and is not mixed into primary metrics.
3. **Poutine (`v1.1.6`):** `injection` is probe-confirmed; 5 additional rules in `truth/rule_mappings/poutine.yaml` are catalogue-only candidates (`probe_confirmed: false`) pending Phase 2/5 verification or human pruning.
4. **Gitleaks (`v8.30.1`):** Synthetic `[SYNTHETIC_GITHUB_TOKEN]` was detected (`github-pat`) and properly redacted in stored output (`data/probes/results/gitleaks/vuln_secrets.json`).
5. **Truth files status:** `truth/capability.yaml` and `truth/rule_mappings/*.yaml` remain `review_status: pending_human_approval` and `frozen: false`.
