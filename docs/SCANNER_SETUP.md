# GAMuT Scanner Setup & Provisioning

**Purpose:** Documents all eight active pinned GitHub Actions scanners in [`scanners.lock`](../scanners.lock), their offline Docker execution protocol, and Semgrep vendored rule verification.

---

## 1. Active Pinned Scanners (`scanners.lock`)

All active containers target `linux/amd64` and run with `--network=none` via `src/gamut/scanners/docker_runner.py`:

| Scanner | Version | Tier | Licence | Input Shape | Image Tag | Lock Digest (`sha256:`) |
|---|---|---|---|---|---|---|
| **zizmor** | `1.33.1` | `general_purpose` | MIT | `file` | `gamut-zizmor:phase1` | `80e8c4ec238c86cbeaa54e0816b9120ed0b61f52f1c8a75f9234c76e6bb343d3` |
| **poutine** | `1.1.6` | `general_purpose` | Apache-2.0 | `repo` | `gamut-poutine:phase1` | `2bb41205e4cf73e464666ce2c077fc1ec39d8c8db93aae219c02379c5bb4da47` |
| **actionlint** | `1.7.12` | `general_purpose` | MIT | `file` | `gamut-actionlint:phase1` | `fb55da7e1d92701a1343e1fae3ad030ec66c500d299e164eba15e8e7a77fd863` |
| **semgrep** | `1.188.0` | `general_purpose` | LGPL-2.1 | `file` | `gamut-semgrep:phase1` | `3d783f8aedc5d9315ab087c8bc51089c8ef339742503b67ef72f967fe33a668b` |
| **scharf** | `1.4.2` | `specialised` | Apache-2.0 | `repo` | `gamut-scharf:phase1` | `b6c2b98c37044df7db5e023e2302247a60a487565f77c20b6fe6821decb95c0a` |
| **gitleaks** | `8.30.1` | `specialised` | MIT | `file` | `gamut-gitleaks:phase1` | `01878c672dbd7b4d9053c5f2bf320a7f03f103d3ea4aa527fab833b9ba6e226d` |
| **scorecard** | `5.7.0` | `specialised` | Apache-2.0 | `repo` | `gamut-scorecard:phase1` | `a22cb5dfe76e8cabd82084b2bb6cdb594b333fa131119c632ba878abb495d457` |
| **octoscan** | `0.1.7` | `specialised` | GPL-3.0 | `file` | `gamut-octoscan:phase1` | `8b0dea72d53776b7854b1ed8d42ccadc763e049ce1e244ac9a973c14b4b7aec0` |

- **Retired Scanner (`docker/frizbee/`):** `frizbee` (`0.1.12`) is retired in `scanners.lock` because `actions --dry-run` panics offline; it was replaced by `scharf` (`1.4.2`).

---

## 2. Scanner Scope & Adapter Behavior (`src/gamut/scanners/`)

Each scanner has a dedicated adapter (`adapters.py`) and normalizer (`normalise.py`) producing normalized `finding` rows:
- **General-purpose workflow analyzers:**
  - `zizmor`: `zizmor --offline --persona=regular --format json <file>` (requires valid BOM-free UTF-8 YAML).
  - `poutine`: `poutine analyze_local --format json --disable-version-check <repo_dir>`.
  - `actionlint`: `actionlint -format '{{json .}}' <file>` (YAML/expression/syntax checks).
  - `semgrep`: `semgrep --config /rules --json --metrics=off --disable-version-check <file>` using vendored GitHub Actions rules.
- **Specialized analyzers:**
  - `scharf`: `scharf audit --out json <repo_dir>` (unpinned actions & workflow supply-chain checks).
  - `gitleaks`: `gitleaks dir --report-format json --report-path - --redact --no-banner <file>` (secret-pattern detection).
  - `scorecard`: `scorecard --local <repo_dir> --format json --show-details --checks=Dangerous-Workflow,Pinned-Dependencies,Token-Permissions` (local mode without live GitHub API calls).
  - `octoscan`: `octoscan scan --format json <file>` (skips online repo-jacking rule cleanly under `--network=none`).

---

## 3. Vendored Semgrep Rules

- **Source & Pin (`scanners.lock`):** `https://github.com/semgrep/semgrep-rules`, commit `8eb1ac1eaf0926a8b0434a68552f74edcda40db4` (`27` files under `data/semgrep_rules/github-actions/`, `manifest_sha256: 256f3e9fa4e5c649ba63fc7fde523e4e8f64c908d19768cb52ac44f45fd24401`).
- **Verification & Retrieval (`scripts/setup_lib/scanners.py`):** If `data/semgrep_rules/github-actions` is missing or fails checksum verification, setup downloads the pinned archive from GitHub and verifies all `27` rule files before mounting `/rules` read-only into `gamut-semgrep:phase1`.

---

## 4. Provisioning & Verification Commands

```bash
# Ubuntu
./gamut.sh verify-scanners
./gamut.sh setup --rebuild-scanners   # Force rebuild all 8 Dockerfiles if needed
```

```powershell
# Windows PowerShell
.\gamut.ps1 verify-scanners
.\gamut.ps1 setup --rebuild-scanners
```

`verify-scanners` checks image existence, verifies each image against `scanners.lock` (`exact_lock_digest` or verified local-build input hash), and validates the 27 Semgrep rule files.
