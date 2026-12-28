# GAMuT Interactive Lab & Upload Sandbox

**Purpose:** Explains how to run exploratory mutation and workflow-upload scans in GAMuT without contaminating canonical Part A or Part B benchmark metrics.

---

## 1. Exploratory Modes vs. Canonical Benchmark

The Dashboard provides three Interactive Lab views (`frontend/src/App.tsx`):
1. **Operator Mutation Lab:** Select an existing base workflow, discover valid mutation targets (`POST /api/v1/mutations/targets`), preview a unified diff (`POST /api/v1/mutations/preview`), and execute any subset of the 8 scanners (`source='interactive'`).
2. **Custom Free Edit:** Edit workflow YAML directly with optional expected weakness-class/region labels (`custom_unvalidated_ground_truth`), validated via safe-YAML and GitHub Actions JSON Schema (`POST /api/v1/mutations/validate`).
3. **Upload Workflow YAML:** Upload a standalone `.yml`/`.yaml` file (`POST /api/v1/uploads`), producing `native_scanner_findings_no_ground_truth` (`source='upload'`).

> **Scientific Boundary:** Exploratory Lab and upload experiments **never** enter Part A recall/match evaluations or Part B corpus metrics, and are **not** written into the canonical `gamut_seed.sql.gz` archive.

---

## 2. Upload Validation, Encoding & Ephemeral Lifecycle (`src/gamut/api/uploads.py`)

- **Size & Encoding:** Uploads are bounded by `MAX_WORKFLOW_BYTES` (`413 upload_too_large`) and must be valid UTF-8 (`400 invalid_utf8`).
  - *Windows Note:* Standard UTF-8 without BOM works directly. PowerShell 5.1 `Set-Content -Encoding UTF8` prepends a UTF-8 BOM (`\xef\xbb\xbf`), which `zizmor` rejects; write BOM-free UTF-8 if generating test YAMLs from PowerShell.
- **Validation:** `parse_safe_yaml` (`400`) and `validate_github_workflow_schema` (`422`) reject malformed or non-workflow YAML before persisting to `data/uploads/` (gitignored).
- **Expiration:** Uploaded workflows carry a configurable `ttl_hours` (`1–168`, default `24` hours) and can be deleted via `DELETE /api/v1/uploads/{upload_id}` or `POST /api/v1/uploads/cleanup`.

---

## 3. Asynchronous Job Execution & Failure Handling

1. Submit an experiment via the UI or `POST /api/v1/experiments` (`202 Accepted` with `experiment_id` and `job_ids`).
2. The `WorkerManager` claims queued jobs via `SELECT ... FOR UPDATE SKIP LOCKED` and executes the selected `--network=none` scanner containers.
3. Poll `GET /api/v1/experiments/{experiment_id}/progress` until `all_terminal: true`.
4. Inspect parsed findings via `GET /api/v1/experiments/{experiment_id}/results` and raw outputs via `GET /api/v1/executions/{execution_id}/raw`.
5. **Failure Isolation:** Invalid YAML returns `400`/`422` immediately; scanner container errors mark the individual execution `failed` without crashing the worker or blocking subsequent jobs.
