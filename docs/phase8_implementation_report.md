# GAMuT — Phase 8 Implementation Report

**Authoritative Plan:** `GAMuT_Final_Implementation_Plan_improved.md` (§8.4, §8.5, §13, §15, §16, §23, §24).  
**Status:** Implemented, Remediated, and Verified (Phase 9 not started).

---

## 1. Files Created and Changed

| File | Why It Changed | Exact Behaviour Implemented / Corrected |
|---|---|---|
| `src/gamut/api/lab.py` | Created for Stage B & H | `GET /api/v1/workflows` (SQL-level filtering for `part`, `org`, `repo`, `q`, `trigger`, `size`, `class`, `archetype`, `source`, SQL `COUNT(*)`, `LIMIT <= 200`, `OFFSET`), `GET /api/v1/workflows/{id}`, `GET /api/v1/workflows/{id}/content`, `GET /api/v1/operators` (14-operator catalogue + per-workflow eligibility/ineligibility reasons). |
| `src/gamut/api/uploads.py` | Created for Stage C | `POST /api/v1/uploads` (multipart, `512 KiB` limit / HTTP `413`, safe YAML + schema validation, no content logging, TTL `expires_at`), `DELETE /api/v1/uploads/{id}` (upload-only deletion via `gamut_delete_upload_workflow`), `POST /api/v1/uploads/cleanup`. |
| `src/gamut/api/experiments.py` | Modified for Stage B, F, G | Enforced strict server-side source separation (`benchmark` vs `interactive` vs `upload`, `409` on mismatches); separated `idempotency_hash` (`Experiment.manifest_hash`) from `reproducibility_manifest_hash` in `/export?format=json`; made `POST /api/v1/experiments/{id}/promote` atomic via `gamut_promote_interactive_case` + `promotion_audit_log`; added `GET /api/v1/experiments`, `GET /api/v1/executions/{id}/raw`, `GET /api/v1/experiments/{id}/export`. |
| `src/gamut/api/app.py` | Modified for Stage B & C | Registered `lab_router` and `uploads_router`. |
| `src/gamut/scanners/docker_runner.py` | Modified for Stage D | Added `--name gamut-scan-<uuid>` to `docker run` and `_cleanup_docker_container()` (`docker stop -t 2` + `docker rm -f`) on `subprocess.TimeoutExpired`, preserving cleanup errors in `infra_error`. |
| `src/gamut/validate/schema.py` | Modified for Stage E | Added active-ancestor cycle detection (`yaml_recursive_alias_detected`) and `MAX_YAML_DEPTH = 64` (`yaml_nesting_depth_exceeded`) in `_to_json_compatible`. |
| `alembic/versions/c3f9a12d4e80_phase8_upload_delete_and_promote_fns.py` | Created | Initial `gamut_delete_upload_workflow` and `gamut_promote_interactive_case` functions. |
| `alembic/versions/d4a1b2c3e5f6_phase8_remediation_hardening.py` | Created for Stage B & C | Additive migration: created `public.promotion_audit_log` (`UNIQUE(case_id)`), revoked `PUBLIC` execute on both `SECURITY DEFINER` functions, granted `EXECUTE` only to `gamut_app`, whitelisted `p_new_status = 'promoted_interactive'`, and atomically updates `case.review_status` + inserts `promotion_audit_log` in one transaction. |
| `frontend/src/components/LabTab.tsx` | Created for Stage D/J | 10-step progressive Lab, Custom Free Edit, and Secure Upload UI with 4-variant YAML viewer (`original`, `hardened`, `mutant`, `twin`), diffs, validation, slow-scanner toggle, 1.5s progress polling, raw evidence modal, JSON/CSV export, explicit promote, and required captions. |
| `frontend/src/App.tsx` | Modified | Added `Lab & Uploads` top-level tab preserving all 6 existing tabs. |
| `tests/test_phase8_lab_and_uploads.py` | Created & Expanded | Isolated `gamut_test` tests covering Lab, Upload sandbox, Docker isolation/timeout cleanup, recursive YAML/depth, source separation, SQL pagination, atomic promotion, and `PUBLIC` privilege revocation. |
| `tests/test_schema_and_constraints.py` | Updated | Added `ADDITIVE_TABLES = {"finding_sample_item", "promotion_audit_log"}` to `test_all_14_tables_exist`. |
| `pyproject.toml` / `uv.lock` | Modified | Added `python-multipart==0.0.34` for FastAPI multipart `UploadFile`. |

---

## 2. Remaining Limitations

- Live `gamut` PostgreSQL database has not had `alembic upgrade head` (`c3f9a12d4e80` -> `d4a1b2c3e5f6`) applied yet to keep the main database 100% untouched during remediation; apply `alembic upgrade head` before using live Lab promotion or upload deletion on `gamut`.
- Local build has no authentication and must remain bound to `127.0.0.1` (§23.1).
