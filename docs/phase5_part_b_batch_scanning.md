# GAMuT Phase 5 — Part B: Batch Scanning & Failure Recovery

## 1. Frozen Scanner Scope (§6.1, §24)

Uses only the 8 frozen scanners in `scanners.lock`: `zizmor`, `poutine`, `actionlint`, `semgrep`, `scharf`, `gitleaks`, `scorecard`, `octoscan`.

## 2. Execution Architecture (`src/gamut/part_b/batch.py`)

- **File/directory-batched scanners (`zizmor`, `semgrep`, `actionlint`, `gitleaks`, `octoscan`, `scharf`):** `prepare_part_b_batch_workspace` writes each workflow as `.github/workflows/wf_<workflow_id>.yml` inside an isolated read-only mount (`/work:ro`), runs one container per batch, and splits findings back to each `workflow_id` via `split_findings_by_workflow`.
- **Repo-shaped scanners (`poutine`, `scorecard`):** Run on per-workflow isolated mini-repositories (`git init` + local commit) so findings attribute unambiguously to the owning workflow.
- **Security & Redaction:** No-network execution (`--network none`), read-only input mounts, hard per-scanner timeouts (`DEFAULT_TIMEOUTS`), secret redaction (`redact_secrets`), and no workflow execution.
- **Idempotency & Recovery:** `process_part_b_job` skips `(experiment_id, scanner_id, variant_id)` pairs that already have a terminal canonical `Execution` (`completed_with_findings`, `completed_zero_findings`, `unsupported`, `skipped`), and safely supersedes `incomplete`/`failed` canonical attempts on retry without creating duplicate canonical rows.
