# GAMuT Scanner Setup & Pinned Configuration

All scanner images, versions, digests, and configuration hashes are pinned in `scanners.lock` and registered via `.venv/bin/gamut sync-scanners`.

> **Safety:** Scanner containers run offline (`--network=none`), with `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--cpus=1.0`, `--memory=1g`, `--pids-limit=128`, read-only `/work:ro` mounts, and hard per-scanner timeouts (`src/gamut/scanners/docker_runner.py`). Never run unapproved full-corpus scans.

## Critical Plan Discrepancy: `frizbee` -> `scharf 1.4.2`

- **Original Plan (`§5`):** Listed `frizbee` as the specialised unpinned-dependencies scanner.
- **Actual Implementation:** `frizbee 0.1.12` failed its offline probe (`data/probes/results/frizbee/vuln_unpinned.json`, exit `2` with a Go `SIGSEGV` panic under `--network=none`). Per the Phase 1 fallback rule, `frizbee` was retired (`status: retired_replaced_by_scharf` in `scanners.lock`) and replaced by **`scharf 1.4.2`**.
- **Verification Status:** `scharf 1.4.2` is verified offline (`data/probes/results/scharf/vuln_unpinned.json`) and executed in both Part A (Experiment `#3`) and Part B (Experiment `#7`). `docker/frizbee/Dockerfile` and `data/probes/results/frizbee/` remain preserved as historical probe evidence.

## All Eight Plan Entries

| # | Plan Entry | Implemented Scanner | Version | Input Shape | Timeout | Network | Dockerfile |
|---|---|---|---|---|---:|---|---|
| 1 | `zizmor` | `zizmor` | `1.33.1` | `file` | `60s` | `--network=none` (`--offline`) | `docker/zizmor/Dockerfile` |
| 2 | `poutine` | `poutine` | `1.1.6` | `repo` | `60s` | `--network=none` | `docker/poutine/Dockerfile` |
| 3 | `actionlint` | `actionlint` | `1.7.12` | `file` | `60s` | `--network=none` | `docker/actionlint/Dockerfile` |
| 4 | `Semgrep` | `semgrep` | `1.188.0` | `file` | `180s` | `--network=none` (`SEMGREP_SEND_METRICS=off`) | `docker/semgrep/Dockerfile` |
| 5 | `frizbee` | **`scharf`** *(replaces retired `frizbee 0.1.12`)* | `1.4.2` | `repo` | `60s` | `--network=none` | `docker/scharf/Dockerfile` (`docker/frizbee/Dockerfile` archived) |
| 6 | `Gitleaks` | `gitleaks` | `8.30.1` | `file` | `60s` | `--network=none` (`--redact`) | `docker/gitleaks/Dockerfile` |
| 7 | `OpenSSF Scorecard` | `scorecard` | `5.7.0` | `repo` | `120s` | `--network=none` (`--local`) | `docker/scorecard/Dockerfile` |
| 8 | `Octoscan` | `octoscan` | `0.1.7` | `file` | `60s` | `--network=none` | `docker/octoscan/Dockerfile` |

## Building & Verifying Scanner Images

Use `./gamut.sh verify-scanners` to inspect all 8 active scanner images (`exact_lock_digest` or `local_build_verified` via `org.gamut.build_input_hash`) and verify the 27 Semgrep rules. Missing or stale images are built automatically by `./gamut.sh setup` (or manually below):

Build any pinned image from its `docker/<name>/Dockerfile` using the image tags expected in `scanners.lock`:

```bash
docker build -t gamut-zizmor:phase1 docker/zizmor
docker build -t gamut-poutine:phase1 docker/poutine
docker build -t gamut-actionlint:phase1 docker/actionlint
docker build -t gamut-semgrep:phase1 docker/semgrep
docker build -t gamut-scharf:phase1 docker/scharf
docker build -t gamut-gitleaks:phase1 docker/gitleaks
docker build -t gamut-scorecard:phase1 docker/scorecard
docker build -t gamut-octoscan:phase1 docker/octoscan
```

For **Semgrep**, retrieve the pinned `github-actions` ruleset (`Semgrep Rules License v1.0`, commit `8eb1ac1eaf0926a8b0434a68552f74edcda40db4` from `https://github.com/semgrep/semgrep-rules`) before running Semgrep scans:

```bash
.venv/bin/python scripts/fetch_semgrep_rules.py
```

Verify adapter/normaliser tests (no Docker required) and live probe tests (Docker required):

```bash
# Non-Docker adapter & normaliser tests
.venv/bin/pytest tests/test_phase3_adapters_and_normalise.py -v

# Live Docker probe & scanner tests (requires built local images)
.venv/bin/pytest tests/test_phase1_probes.py tests/test_phase3_real_scanners.py -v
```

### Invocation & Limitation Notes
- **zizmor:** `zizmor --offline --persona=regular --format json /work/<rel>`; archive & binary SHA-256 verified.
- **poutine:** `poutine analyze_local --format json --disable-version-check /work`; requires `git init` repo layout; 5 rules in `truth/capability.yaml` marked `unconfirmed_catalogue_candidate`.
- **actionlint:** `actionlint -format '{{json .}}' /work/<rel>`; archive & binary SHA-256 verified.
- **semgrep:** `semgrep --config /rules --json --metrics=off --disable-version-check /work/<rel>` with vendored `data/semgrep_rules/github-actions` mounted `:ro` (`manifest_sha256` verified at runtime). Note: `docker/semgrep/Dockerfile` installs via `pip install "semgrep==1.188.0"` (`archive_sha256: null`, `binary_sha256: null` in `scanners.lock`).
- **scharf:** `scharf audit --out json /work`; requires `git init` repo layout; supports `incomplete` status.
- **gitleaks:** `gitleaks dir --report-format json --report-path - --redact --no-banner /work/<rel>`.
- **scorecard:** `scorecard --local /work --format json --show-details --checks=Dangerous-Workflow,Pinned-Dependencies,Token-Permissions`; requires `git init` repo layout.
- **octoscan:** `octoscan scan --format json /work/<rel>`; compiled from pinned source archive (`CGO_ENABLED=0`); skips online repo-jacking rule cleanly offline.
