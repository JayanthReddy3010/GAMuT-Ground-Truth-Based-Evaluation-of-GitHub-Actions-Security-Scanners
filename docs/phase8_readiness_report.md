# GAMuT — Phase 8 Readiness Report

**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (§8.4, §8.5, §15, §16, §23).  
**Pre-Implementation Preservation Baseline:** Verified via `read_only_audit.py` on `gamut` (`workflow=57`, `case=300`, `variant=1200`, `experiment=1`, `execution=7200`, `finding=7877`, `match=9284`, `audit=0`, `finding_label=0`, `job=7200`; all protected v1/v2/F/G SHA-256 hashes intact).

---

## Stage A — Readiness Matrix

| Requirement | Existing Implementation | Missing Work | Evidence |
|---|---|---|---|
| **Workflow selection & filtering** (§8.4, §23.2) | `Workflow` ORM model (`part IN ('A', 'B', 'upload', 'synthetic')`, `source_repo`, `archetype`, `eligibility`, `categories`), `GET /api/v1/part-a/workflows` (Part A only) | General `GET /api/v1/workflows` (filters: `part`, `org`, `repo`/`q`, `trigger`, `size`, `class`, `source`, `limit`, `offset`), `GET /api/v1/workflows/{id}`, `GET /api/v1/workflows/{id}/content` | `src/gamut/db/models/workflow.py`, `src/gamut/api/part_a.py` |
| **Operator catalogue & target discovery** (§8.4, §23.2) | `OPERATORS`, `discover_targets`, `POST /api/v1/mutations/targets` | `GET /api/v1/operators?class=` and ineligibility explanations for operators with 0 targets on a workflow | `src/gamut/mutate/registry.py`, `src/gamut/api/mutations.py` |
| **Pure live mutation preview** (§8.4, §23.2) | `POST /api/v1/mutations/preview` (returns original/hardened/mutant/twin, diffs, validation; stores nothing) | None (reuse directly) | `src/gamut/api/mutations.py` (`L134–L216`) |
| **Independent validation & Free-edit** (§8.4, §23.2) | `validate_mutation_artifact`, `POST /api/v1/mutations/validate` (`ground_truth_status="custom_unvalidated_ground_truth"`) | Wire into Lab UI and `POST /api/v1/experiments` custom-edit persistence (excluded from benchmark metrics) | `src/gamut/api/mutations.py` (`L219–L293`), `src/gamut/validate/schema.py` |
| **Scanner selection & execution sandbox** (§8.4, §16, §24) | `GET /api/v1/scanners`, `docker_runner.py` (`--network=none`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--cpus`, `--memory`, `--pids-limit`, `--read-only`, `:ro` mounts, hard timeouts), worker queue | Slow-scanner toggle in Lab UI; raw-output/log retrieval endpoint `GET /api/v1/executions/{id}/raw` | `src/gamut/scanners/docker_runner.py`, `src/gamut/api/experiments.py` |
| **Async experiment creation, progress, results** (§8.4, §23.2) | `POST /api/v1/experiments` (HTTP 202, idempotent on `manifest_hash`), `GET /api/v1/experiments/{id}/progress`, `GET /api/v1/experiments/{id}/results` | Support `upload_id` and `case_spec` (operator mutation or `custom_edit`) variant/case materialization; include match outcomes in `/results`; `GET /api/v1/experiments` list with pagination | `src/gamut/api/experiments.py` (`L43–L266`) |
| **Experiment export & promotion** (§8.4, §23.2) | `Case` & `Audit` ORM models; Part A export in `part_a.py` | `GET /api/v1/experiments/{id}/export?format=json\|csv` with manifest; `POST /api/v1/experiments/{id}/promote` (valid case only, explicit audit log) | `src/gamut/api/experiments.py`, `src/gamut/db/models/audit.py` |
| **Secure workflow upload sandbox** (§8.5, §16, §23.2) | `parse_safe_yaml` (`512 KiB`, `64` alias tokens, `YAML(typ="safe", pure=True)`, no duplicate keys), `validate_github_workflow_schema`, `Workflow.expires_at` | `POST /api/v1/uploads` (multipart, HTTP 413 on >512 KiB, safe YAML + schema check, no content logging, TTL), `DELETE /api/v1/uploads/{id}` (upload-only deletion, 404 on missing) | `src/gamut/validate/schema.py`, `src/gamut/db/models/workflow.py` |
| **Frontend Lab & Upload UI** (§8.4, §8.5, §15) | 6 existing tabs (`Guide`, `Benchmark (Part A)`, `Scanners`, `Audit & Quality`, `v1 vs v2`, `Corpus (Part B)`) | `LabTab.tsx` (10-step progressive flow: workflow/upload, operator/free-edit, targets, preview, validate, scanners, run, poll progress, inspect results, export/promote) | `frontend/src/App.tsx` |
