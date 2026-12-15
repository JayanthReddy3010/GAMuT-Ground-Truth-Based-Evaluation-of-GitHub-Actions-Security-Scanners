# GAMuT Part B — Checkpoint 4: Corpus Expansion Preparation & Approval Gate

**Repository:** `/home/gjaya/gamut`
**Status:** **WAITING FOR OWNER APPROVAL** (No new corpus files have been fetched, imported, or scanned.)

---

## 1. Verified Baseline (Experiment #7 — Preserved Unchanged)

- **Imported Part B Workflows:** `81` (`78` `valid = True`, `3` `valid = False`) across `9` repositories (`5` organisations).
- **Canonical Executions (Experiment #7):** `624` (`78` workflows × `8` scanners):
  - `completed_with_findings`: `253`
  - `completed_zero_findings`: `371`
  - `failed`: `0`, `timed_out`: `0`, `unsupported`: `0`
- **Noncanonical Attempts:** `78` `octoscan` attempt-1 failures, all superseded by `78` canonical `octoscan` attempt-2 completions.

---

## 2. Source Dataset & Licence Verification (`data/corpus/manifests/`)

- **Catalog (`sparkrew_workflow_diversity_features.csv`):** `2,722` workflows across `388` repositories (`13` organisations).
- **Licence Decisions (`part_b_licence_decisions.json`):**
  - `15` repositories checked (`12` permissive eligible = `515` catalog workflows; `3` excluded as `NOASSERTION`: `Tencent/ncnn`, `NVIDIA/cccl`, `NVIDIA/Megatron-LM`).
  - `373` repositories remain unverified (`unverified_api_budget_limit`) and are **not** included in this candidate batch.
- **Already-Verified Permissive Repositories Not Yet Fully Imported (`434` remaining workflows):**
  - `microsoft/promptflow` (MIT, `33a68c9d3c`): `120` catalog, `0` imported, `120` remaining
  - `Azure/azure-rest-api-specs` (MIT, `99aa1b09f5`): `45` catalog, `4` imported, `41` remaining
  - `Azure/Azure-Sentinel` (MIT, `0309771b45`): `43` catalog, `10` imported, `33` remaining
  - `aws/aws-cdk` (Apache-2.0, `2b5c370074`): `42` catalog, `10` imported, `32` remaining
  - `microsoft/onnxruntime` (MIT, `b416cef17b`): `42` catalog, `10` imported, `32` remaining
  - `Tencent/Hippy` (Apache-2.0, `673984dd38`): `40` catalog, `8` imported, `32` remaining
  - `google/or-tools` (Apache-2.0, `c678df2f12`): `34` catalog, `9` imported, `25` remaining
  - `microsoft/agent-lightning` (MIT, `6a48944cbf`): `33` catalog, `0` imported, `33` remaining
  - `microsoft/react-native-macos` (MIT, `08bb337d46`): `29` catalog, `0` imported, `29` remaining
  - `aws/karpenter-provider-aws` (Apache-2.0, `0d26bcdd78`): `29` catalog, `10` imported, `19` remaining
  - `microsoft/genaiscript` (MIT, `58c3659578`): `29` catalog, `10` imported, `19` remaining
  - `microsoft/msquic` (MIT, `52cd4a7521`): `29` catalog, `10` imported, `19` remaining

---

## 3. Recommended First Expansion Batch (Batch 2)

- **Recommended Batch Size:** **`62` candidate workflows** from **`2` already-verified MIT repositories** (`0` unverified licences, `0` excluded licences):
  1. `microsoft/agent-lightning` — `33` workflows (MIT, pinned commit `6a48944cbf`)
  2. `microsoft/react-native-macos` — `29` workflows (MIT, pinned commit `08bb337d46`)
- **Resource & Runtime Rationale:**
  - **Storage:** `953 GiB` available on `/home/gjaya/gamut`.
  - **WSL2 Memory:** `7.6 GiB` total (`6.2 GiB` available, `2.0 GiB` swap).
  - **Experiment #7 Observed Scanner Runtimes:** `actionlint` avg `324 ms` (`359 ms` max), `octoscan` avg `354 ms` (`362 ms` max), `scorecard` avg `468 ms` (`844 ms` max), `poutine` avg `512 ms` (`801 ms` max), `zizmor` avg `535 ms` (`565 ms` max), `scharf` avg `657 ms` (`884 ms` max), `gitleaks` avg `686 ms` (`701 ms` max), `semgrep` avg `4,420 ms` (`5,021 ms` max).
  - **Estimated Workload:** Up to `62 × 8 = 496` canonical scanner executions (fewer if any candidates are invalid YAML or normalised duplicates), running in ~1–3 minutes under repo-grouped batching with `Experiment #7` untouched and a new `Experiment` created.

---

## 4. Approval Gate (Required Before Checkpoint 5)

Owner approval is requested for:
1. Fetching the `62` pinned-commit YAML files for `microsoft/agent-lightning` (`33`) and `microsoft/react-native-macos` (`29`) into `data/corpus/workflows/`.
2. Running dry-run YAML validation, normalised-hash deduplication against existing `81` workflows, and unresolved-local-ref tagging, then importing valid/duplicate provenance records transactionally into `gamut`.
3. Enqueueing and executing the `8` pinned scanners (`scanners.lock`, `scharf` fallback) on **only** the newly imported eligible unique workflows in a new Part B experiment (`Experiment #7` preserved unchanged).
