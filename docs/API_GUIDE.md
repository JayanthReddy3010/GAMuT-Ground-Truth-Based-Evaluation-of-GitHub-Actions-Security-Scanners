# GAMuT REST API Guide

**Purpose:** Complete reference for GAMuT's `73` registered FastAPI endpoints under `/api/v1`, OpenAPI documentation, and error semantics.

- **Interactive OpenAPI / Swagger UI:** `http://127.0.0.1:8000/docs` (ReDoc: `http://127.0.0.1:8000/redoc`; OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`).
- **Authentication:** Local single-host research API; no user authentication layer is bundled (see [Security Guide](SECURITY.md)).

---

## 1. Complete Registered Endpoints (`src/gamut/api/`)

### Health & Mutations (`src/gamut/api/mutations.py`)
- `GET /api/v1/health` *(R5 runtime-verified: `200`)* — Backend, PostgreSQL, `source_fingerprint`, and embedded worker health (`503` if DB unavailable).
- `POST /api/v1/mutations/targets` — Discover valid mutation targets on a workflow.
- `POST /api/v1/mutations/preview` — Preview unified diff for a candidate mutation.
- `POST /api/v1/mutations/validate` — Validate custom workflow YAML against safe-YAML and schema rules.

### Part A Benchmark (`src/gamut/api/part_a.py`)
- `GET /api/v1/part-a/workflows` *(R5 runtime-verified: `200`)* — Paginated Part A base workflows.
- `GET /api/v1/part-a/workflows/{workflow_id}/cases` — Ground-truth cases for a base workflow.
- `GET /api/v1/part-a/cases/{case_id}/detail` — Case triplet YAML, targets, and match details.
- `GET /api/v1/part-a/guide-summary` *(R5 runtime-verified: `200`)* — Part A summary statistics for the Guide view.
- `GET /api/v1/part-a/scanner-execution-stats` *(R5 runtime-verified: `200`)* — Per-scanner Part A execution counts and durations.
- `GET /api/v1/part-a/reproducibility-manifest` *(R5 runtime-verified: `200`)* — Part A lock digests and manifest provenance.
- `GET /api/v1/part-a/findings/{finding_id}` — Detailed finding record.
- `GET /api/v1/part-a/audit-quality` — Ground-truth audit quality summary.
- `GET /api/v1/part-a/v1-vs-v2` — Part A v1 vs. v2 comparison metrics.
- `GET /api/v1/part-a/disagreements` — Cross-scanner disagreement cases.
- `GET /api/v1/part-a/exports/json` — Export Part A metrics as JSON.
- `GET /api/v1/part-a/exports/csv` — Export Part A metrics as CSV.

### Part B Corpus & Sampling (`src/gamut/api/corpus.py`)
- `GET /api/v1/corpus/overview` *(R5 runtime-verified: `200`)* — Part B corpus summary.
- `GET /api/v1/corpus/workflows` *(R5 runtime-verified: `200`)* — Paginated Part B corpus workflows.
- `GET /api/v1/corpus/workflows/{workflow_id}` — Corpus workflow metadata and YAML content.
- `GET /api/v1/corpus/workflows/{workflow_id}/findings` — Findings recorded for a corpus workflow.
- `POST /api/v1/corpus/scans` — Enqueue Part B batch corpus scan jobs.
- `GET /api/v1/corpus/metrics` *(R5 runtime-verified: `200`)* — Part B aggregate metrics.
- `GET /api/v1/metrics/corpus/coverage` *(R5 runtime-verified: `200`)* — Per-scanner Part B signal coverage.
- `GET /api/v1/metrics/corpus/agreement` — Pairwise Jaccard agreement matrix.
- `GET /api/v1/metrics/corpus/runtime` — Part B scanner runtime distributions.
- `GET /api/v1/metrics/corpus/reliability` — Part B completion/failure rates.
- `GET /api/v1/capability` — Scanner capability matrix (`truth/capability.yaml`).
- `GET /api/v1/corpus/capabilities` — Capability matrix scoped for Part B UI.
- `GET /api/v1/corpus/exports/json` — Export Part B metrics as JSON.
- `GET /api/v1/corpus/exports/csv` — Export Part B metrics as CSV.
- `POST /api/v1/finding-labels/sample` — Create stratified Part B finding review sample.
- `GET /api/v1/finding-labels/queue` — List pending Part B finding-label items.
- `POST /api/v1/finding-labels` — Submit a finding label.
- `POST /api/v1/finding-labels/adjudicate` — Adjudicate finding labels.
- `GET /api/v1/finding-labels/summary` — Summary of finding-label counts.

### Evaluation, Experiments & Worker (`src/gamut/api/evaluation.py`, `experiments.py`)
- `GET /api/v1/cases/{case_id}/evaluation` — Case-level triplet evaluation across tolerances.
- `GET /api/v1/metrics/benchmark` — Benchmark recall, Wilson 95% CIs, and cluster-bootstrap 95% CIs.
- `GET /api/v1/experiments` — List experiments.
- `POST /api/v1/experiments` — Enqueue a benchmark, interactive, or upload experiment (`202 Accepted`).
- `GET /api/v1/experiments/{experiment_id}` — Experiment metadata.
- `GET /api/v1/experiments/{experiment_id}/progress` — Job completion progress and worker status.
- `GET /api/v1/experiments/{experiment_id}/results` — Executions and normalized findings.
- `GET /api/v1/experiments/{experiment_id}/export` — Export experiment results.
- `POST /api/v1/experiments/{experiment_id}/promote` — Promote an interactive experiment.
- `GET /api/v1/executions/{execution_id}/raw` — Retrieve raw execution stdout/stderr/JSON.
- `GET /api/v1/scanners` — List registered scanners (`limit` query parameter).
- `GET /api/v1/jobs` — List job queue rows.
- `GET /api/v1/worker/status` — Embedded/worker liveness and processed job count.

### Interactive Lab, Uploads & Audit (`src/gamut/api/lab.py`, `uploads.py`, `audit.py`)
- `GET /api/v1/workflows` — List workflows.
- `POST /api/v1/workflows/filter` — Filter workflows by criteria.
- `GET /api/v1/workflows/{workflow_id}` — Workflow metadata.
- `GET /api/v1/workflows/{workflow_id}/content` — Raw workflow YAML content.
- `GET /api/v1/operators` — List the 14 deterministic mutation operators.
- `POST /api/v1/uploads` — Upload and validate a workflow YAML (`201 Created`).
- `DELETE /api/v1/uploads/{upload_id}` — Delete an uploaded workflow.
- `POST /api/v1/uploads/cleanup` — Purge expired upload workflows.
- `GET /api/v1/audit/queue` — List Part A audit queue items.
- `POST /api/v1/audit/labels` — Submit audit label.
- `POST /api/v1/audit/adjudicate` — Adjudicate audit disagreement.
- `GET /api/v1/audit/summary` — Audit summary counts.

### Advisory AI & Session Uploads (`src/gamut/api/ai.py`, `ai_uploads.py`)
- `GET /api/v1/ai/status` — Provider configuration status (never returns API keys).
- `POST /api/v1/ai/narrative` — Generate narrative benchmark summary.
- `POST /api/v1/ai/why-missed` — Advisory hypotheses for missed detections.
- `POST /api/v1/ai/filter` — Natural-language workflow filter validation.
- `POST /api/v1/ai/cluster` — Advisory finding clustering.
- `POST /api/v1/ai/mapping-draft` — Advisory rule-mapping draft.
- `GET /api/v1/ai/calls/{call_id}` — Inspect stored `ai_call` audit record.
- `POST /api/v1/ai/explain` — Grounded explanation endpoint.
- `GET /api/v1/ai/suggestions` — Context-aware follow-up suggestions.
- `POST /api/v1/ai/chat` — Conversational Evidence API orchestrator endpoint.
- `POST /api/v1/ai/uploads/sessions` — Create isolated AI upload session.
- `DELETE /api/v1/ai/uploads/sessions/current` — Delete current AI upload session.
- `POST /api/v1/ai/uploads/sessions/expire` — Expire stale AI upload sessions.
- `DELETE /api/v1/ai/uploads/{upload_uid}` — Delete a specific AI upload item.

---

## 2. Shared Error Semantics

- `400 Bad Request`: Malformed YAML or invalid UTF-8 (`yaml_parse_error`, `invalid_utf8` on upload/validation endpoints).
- `413 Content Too Large`: Upload exceeds `MAX_WORKFLOW_BYTES` (`upload_too_large`).
- `422 Unprocessable Content`: Pydantic request-validation or GitHub Actions workflow schema failure.
- `404 Not Found`: Unknown resource ID.
- `503 Service Unavailable`: `GET /api/v1/health` when PostgreSQL is unreachable.
