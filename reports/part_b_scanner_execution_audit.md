# GAMuT — Part B Scanner & Execution Audit

**Audit Mode:** Strictly Read-Only
**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (`§§5, 6.6–6.7, 8.2, 20, 24, 25.4, 26.3`)

---

## 1. Eight-Scanner Inventory & `frizbee -> scharf` Fallback

| # | Scanner | Version | Role | Input Shape | Timeout | Image Digest (`scanners.lock`) | Binary / Archive SHA-256 | Config Hash |
|---|---|---|---|---|---:|---|---|---|
| 1 | `zizmor` | `1.33.1` | Active (`general_purpose`) | `file` | `60s` | `sha256:80e8c4ec...` | Both recorded & Dockerfile-verified | `ac32cd9a...` |
| 2 | `poutine` | `1.1.6` | Active (`general_purpose`) | `repo` | `60s` | `sha256:2bb41205...` | Both recorded & Dockerfile-verified | `bdeab02d...` |
| 3 | `actionlint` | `1.7.12` | Active (`general_purpose`) | `file` | `60s` | `sha256:fb55da7e...` | Both recorded & Dockerfile-verified | `d23079b2...` |
| 4 | `semgrep` | `1.188.0` | Active (`general_purpose`) | `file` | `180s` | `sha256:3d783f8a...` | `null` (`pip install` in Dockerfile; 27 rules `manifest_sha256: 256f3e9f...` verified) | `c107d4ce...` |
| 5 | `scharf` *(replaces `frizbee`)* | `1.4.2` | Active (`specialised`) | `repo` | `60s` | `sha256:b6c2b98c...` | Both recorded & Dockerfile-verified | `e02b41f7...` |
| — | `frizbee` | `0.1.12` | **Retired** | `file` | — | `sha256:e47858fa...` | Replaced due to offline `SIGSEGV` panic (`data/probes/results/frizbee/vuln_unpinned.json`, exit `2`) | — |
| 6 | `gitleaks` | `8.30.1` | Active (`specialised`) | `file` | `60s` | `sha256:01878c67...` | Both recorded & Dockerfile-verified | `9e5cc91a...` |
| 7 | `scorecard` | `5.7.0` | Active (`specialised`) | `repo` | `120s` | `sha256:a22cb5df...` | Both recorded & Dockerfile-verified | `fad594b0...` |
| 8 | `octoscan` | `0.1.7` | Active (`specialised`) | `file` | `60s` | `sha256:8b0dea72...` | Source archive + Go binary SHA-256 verified | `8c5372a6...` |

**Container Isolation (`src/gamut/scanners/docker_runner.py:41-76`, `adapters.py:51`):**
- `--rm`, `--network=none`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--cpus=1.0`, `--memory=1g`, `--pids-limit=128`, `:ro` workspace mount.
- Telemetry/version checks disabled (`--offline` for `zizmor`, `--disable-version-check` for `poutine`, `SEMGREP_SEND_METRICS=off` / `SEMGREP_ENABLE_VERSION_CHECK=0` for `semgrep`, `--no-banner --redact` for `gitleaks`).

---

## 2. Section 24.3 Probe Protocol Compliance

- All 5 probe categories (`empty`, `clean`, `vulnerable` across 5 classes, `malformed`, `nonexistent`) exist under `data/probes/` (`9` inputs).
- All `81` probe result files (`9` inputs × `9` scanners including retired `frizbee`) exist under `data/probes/results/<scanner>/<probe_id>.json`.
- **7-Status Classification (`src/gamut/scanners/status.py:19-128`):** Distinguishes `completed_with_findings`, `completed_zero_findings`, `unsupported`, `skipped`, `failed`, `timed_out`, and `incomplete` (`scharf`).

---

## 3. Experiment `#7` (`part_b_verified_v1`) Execution Completeness Matrix

**Database:** `gamut` | **Experiment ID:** `7` | **Jobs:** `254` `completed` (`0` queued/failed) | **Eligible Workflows:** `78` (`81` imported minus `3` invalid YAML: IDs `137`, `141`, `153`)

| Scanner | Eligible | Canonical Completed (`with_findings`) | Canonical Completed (`zero_findings`) | Non-Canonical (`failed`) | Unsupported / Skipped / Timed Out | Canonical Total | Native Findings |
|---|---:|---:|---:|---:|---:|---:|---:|
| `actionlint` | 78 | 20 | 58 | 0 | 0 | 78 | 32 |
| `gitleaks` | 78 | 0 | 78 | 0 | 0 | 78 | 0 |
| `octoscan` | 78 | 0 | 78 | 78 | 0 | 78 | 0 |
| `poutine` | 78 | 23 | 55 | 0 | 0 | 78 | 64 |
| `scharf` | 78 | 35 | 43 | 0 | 0 | 78 | 90 |
| `scorecard` | 78 | 56 | 22 | 0 | 0 | 78 | 156 |
| `semgrep` | 78 | 45 | 33 | 0 | 0 | 78 | 141 |
| `zizmor` | 78 | 74 | 4 | 0 | 0 | 78 | 393 |
| **Total** | **624** | **253** | **371** | **78** | **0** | **624** | **876** |

- **Raw Evidence Verification:** `206 / 206` unique `(scanner, raw_output_hash)` artifacts exist under `data/runs/part_b/exp_7/<scanner>/<hash>.*` and match their SHA-256 digests (`0` missing).
- **Note on `octoscan`:** Initially had `78` `failed` executions (superseded by retry; `is_canonical=False`), followed by `78` canonical `completed_zero_findings`.

---

## 4. Batch Execution, Normalisation & Redaction Findings

1. **Batching (`src/gamut/part_b/batch.py`):**
   - File-shaped scanners (`zizmor`, `actionlint`, `semgrep`, `gitleaks`, `octoscan`) batch by directory (`batch_size=25`, `4` batches for `78` workflows) and split findings by `.github/workflows/wf_<id>.yml`.
   - Repo-shaped scanners (`poutine`, `scorecard`, `scharf`) force `eff_batch = 1` (`batch.py:343`) in isolated single-file `git init` mini-repos rather than grouping by `source_repo` (`§25.4`).
   - Dead branch at `batch.py:203-204` (`elif spec.name == "scharf":` inside `input_shape == "file"`).
2. **Idempotency & Enqueue Caching (`batch.py:319-329, 418-425`):**
   - `enqueue_part_b_scan` embeds `created_at` inside `manifest` before hashing `manifest_hash`, preventing manifest-level deduplication (`§23.4`).
   - Execution reuse checks `(experiment_id, scanner_id, variant_id)` rather than cross-experiment `(file_hash, image_digest, config_hash)` (`§8.2`).
3. **Finding Normalisation & DB Secret Redaction:**
   - `src/gamut/runs/evidence.py` and `batch.py:239-240` redact secrets on disk, **but `src/gamut/scanners/normalise.py` does not run `redact_secrets()`, and `src/gamut/worker/runner.py:134-152` persists unredacted `Finding.message` / `Finding.raw` to PostgreSQL**.
