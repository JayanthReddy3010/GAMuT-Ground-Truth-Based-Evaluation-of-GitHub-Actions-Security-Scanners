# GAMuT — Part B Acceptance Readiness Assessment

**Audit Mode:** Strictly Read-Only
**Final Readiness Status:** **PARTIALLY READY — DOCUMENTED GAPS**

---

## 1. Readiness Checklist Against `GAMuT_Final_Implementation_Plan_improved.md`

| Criterion | Status | Evidence |
|---|---|---|
| Reference corpus source & commit pinned | **READY** | `sparkrew/github-actions-security` @ `327c162df95c967d01dd34d815c6e01283f5b032` |
| Actual corpus size verified | **PARTIAL** | `2,722` catalog rows (`388` repos) verified; `81` workflows ingested (`9` repos) |
| Licensing & provenance verified | **PARTIAL** | `81/81` ingested workflows verified (`44` MIT, `37` Apache-2.0); `373/388` catalog repos unverified |
| Deduplication, invalid & unresolved refs accounted for | **READY** | `81` imported = `78` valid unique + `3` invalid YAML + `0` duplicates; `30` `has_unresolved_local_refs` |
| All 8 scanners verified & pinned | **PARTIAL** | `8/8` active scanners pinned (`scharf` replaces `frizbee`); `semgrep` `binary_sha256` is `null` |
| Batch scanning & repo-shaped execution | **PARTIAL** | File scanners directory-batched; repo scanners use `eff_batch=1` mini-repos rather than `source_repo` grouping |
| Canonical executions & raw evidence completeness | **READY (for 78-WF subset)** | `624/624` canonical executions (`78 × 8`); `206/206` raw evidence files SHA-256 verified |
| Native finding attribution & DB redaction | **PARTIAL** | `876` findings attributed; disk outputs redacted, **DB `Finding` rows lack redaction in `normalise.py`/`runner.py`** |
| Coverage, agreement, runtime & reliability metrics | **READY** | Computed from stored executions (`metrics.py`); mandatory caption present; no recall/ranking |
| Finding-label sampling & human precision | **PARTIAL** | `180` items sampled (`seed=42`); `0` human labels (`finding_label=0`), no UI submission, no kappa/adjudication |
| Backend API & Frontend Corpus dashboard | **PARTIAL** | `CorpusPartBTab` works (`0` console/HTTP errors), but `§23.2` `/metrics/corpus/*` & `/capability` return `404` and queue lacks pagination |
| Automated & Browser tests | **PARTIAL** | `6/6` `test_phase5_part_b.py` pass; `tsc`/Vite pass; live browser audited; no Playwright suite on disk |

---

## 2. Readiness Verdict & Justification

**Status:** **PARTIALLY READY — DOCUMENTED GAPS**

Part B has a working, evidence-backed end-to-end pipeline on the **81-workflow licence-verified subset (`part_b_verified_v1`, Experiment `#7`: `624` canonical executions, `876` findings, `206/206` SHA-256 raw outputs, `180` stratified finding samples)**. However, it is **not** ready for full Part B acceptance until:
1. `§23.2` API route mismatches (`/api/v1/metrics/corpus/*`, `/api/v1/capability`) and `/api/v1/finding-labels/queue` pagination are resolved.
2. `Finding` DB secret redaction (`normalise.py` / `runner.py`) is enforced.
3. Human finding-label submission UI, Cohen's kappa, R3 adjudication, and per-class precision (`§27.2`) are implemented (and human labels collected if precision is to be reported).
4. Repo-grouped batching (`§25.4`), idempotent `enqueue_part_b_scan` (`§23.4`), and any expansion beyond `15/388` checked repos are addressed.
