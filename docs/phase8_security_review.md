# GAMuT — Phase 8 Security Review

**Scope:** Upload security, YAML parser safety, Docker isolation & container cleanup, PostgreSQL permissions, atomic promotion, source separation, application exposure, and secret handling.

---

## 1. Security Controls Verified

| Control | Implementation & Verification |
|---|---|
| **Upload size & encoding** | `POST /api/v1/uploads` reads bounded `MAX_WORKFLOW_BYTES + 1` (`512 KiB + 1`), returning HTTP `413` (`upload_too_large`) and HTTP `400` on invalid UTF-8. |
| **Safe YAML & recursive alias protection** | `parse_safe_yaml` uses `YAML(typ="safe", pure=True)` with `allow_duplicate_keys = False`, `MAX_ALIAS_TOKENS = 64`, active-ancestor cycle detection (`yaml_recursive_alias_detected`), and `MAX_YAML_DEPTH = 64` (`yaml_nesting_depth_exceeded`). Verified by tests for `!!python/object/apply`, YAML bombs, cyclic aliases, and 68-level nesting. |
| **Workflow schema & inert storage** | `validate_github_workflow_schema` validates against vendored offline JSON Schema (`422` on invalid). Uploaded YAML is stored inertly under `data/uploads/` and never executed; filenames are sanitized (`_SAFE_FILENAME_RE`). |
| **No uploaded content in logs** | `create_upload` logs only `upload workflow_id` and `expires_at` (verified via `caplog` in `test_phase8_upload_sandbox_security_and_retention`). |
| **Docker isolation & timeout cleanup** | `build_docker_argv` enforces `--network=none`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--read-only`, `--cpus`, `--memory`, `--pids-limit`, and `:ro` mounts. `run_docker_scanner` passes `--name gamut-scan-<uuid>` and on `TimeoutExpired` runs `docker stop -t 2` + `docker rm -f` on that exact container, preserving cleanup errors in `infra_error`. |
| **Database function permissions** | Migration `d4a1b2c3e5f6` runs `REVOKE ALL ON FUNCTION ... FROM PUBLIC` and `GRANT EXECUTE ... TO gamut_app` on both `gamut_delete_upload_workflow` and `gamut_promote_interactive_case` (verified via `has_function_privilege('public', ..., 'execute') == False`). |
| **Atomic promotion & audit integrity** | `gamut_promote_interactive_case` locks `experiment` and `"case"` (`FOR UPDATE`), whitelists `p_new_status = 'promoted_interactive'`, rejects non-interactive/custom-edit/invalid/already-promoted cases, updates `case.review_status`, and inserts `public.promotion_audit_log` (`UNIQUE(case_id)`) in one atomic transaction. |
| **Source separation** | `POST /api/v1/experiments` rejects cross-source mismatches (`benchmark` with Part B/custom/upload, `upload` with non-upload or mutations, `interactive` with upload workflows) with HTTP `409`. |
| **Application exposure & secrets** | `docker-compose.yml` binds Postgres to `127.0.0.1:5433:5432`. CORS allows `127.0.0.1:5173` / `localhost:5173` only. Local build has no authentication (§23.1) and must remain bound to `127.0.0.1`; authentication and TLS reverse-proxy controls are required before any public exposure. |
