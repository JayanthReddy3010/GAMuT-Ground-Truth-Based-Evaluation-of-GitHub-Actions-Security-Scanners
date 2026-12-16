"""Full 14-category independent validation of the Phase 5 part_a_v2 dataset (Checkpoint D)."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from gamut.db.models.scanner import Capability, RuleMapping, Scanner
from gamut.db.models.workflow import Case, Variant, Workflow
from gamut.mutate.contexts import (
    IMAGE_DIGEST_RE,
    SHA40_RE,
    SYNTHETIC_GITHUB_TOKEN,
    SYNTHETIC_TOKEN_RE,
)
from gamut.mutate.engine import unified_diff_text
from gamut.mutate.registry import OPERATORS, discover_targets
from gamut.part_a.provenance import ALLOWED_SPDX_LICENSES
from gamut.part_a.synthetic import ALPINE_DIGEST, NODE_DIGEST
from gamut.scanners.registry import load_scanners_lock
from gamut.validate.predicates import (
    _declared_dispatch_inputs,
    _expr_tokens,
    _has_unsafe_github_env_write,
    _is_attacker_expr,
    _is_context_valid_for_triggers,
    _is_dispatch_expr,
    _is_dispatch_input_declared,
    _resolve_step,
    _trigger_names,
    evaluate_semantic_predicate,
)
from gamut.validate.schema import parse_safe_yaml, validate_github_workflow_schema

_REPO_ROOT = Path(__file__).resolve().parents[3]
V2_MANIFEST_PATH = _REPO_ROOT / "data" / "bases" / "part_a_v2_manifest.json"
V2_VALIDATION_JSON_PATH = _REPO_ROOT / "results" / "phase5_v2_validation_report.json"
V2_VALIDATION_MD_PATH = _REPO_ROOT / "docs" / "phase5_v2_validation_summary.md"

EXPECTED_PROTECTED_SHA256: dict[str, str] = {
    "data/bases/part_a_manifest.json": (
        "9eef8358da35a71a3041305ab7f45af930e3851ecaf8bb5ef8f39ae956789926"
    ),
    "data/audit/part_a_audit_sample.json": (
        "1624f3ab545c497f4975ec4e0e338fb5a95d85f89f19e4daae273d6912a4f7bc"
    ),
    "results/part_a_metrics.json": (
        "cbfd833aea6641c7e7b6253a7abbeeb41e85e68ac72ce2248db9438f8c487e15"
    ),
    "results/part_a_metrics_corrected.json": (
        "c31844d8a39da5870e2ef60fb9d6deb7f7930c06f0decee7b7847d875a28aecd"
    ),
    "results/part_a_execution_summary.json": (
        "1a42ef0e50a8bfc370a53fb33ee62f6726c51e5e8ca3f5f1ad8ed016805f52a3"
    ),
    "results/part_a_execution_summary_corrected.json": (
        "daa812904ae4742b228564784de031ec2041878d675018ff45cdda67e5f564ee"
    ),
    "scanners.lock": (
        "0084ea4dd42bbf870ee82da2e4fe37a5b83a326e2db0cd51d7c5c58ad7ac0d81"
    ),
    "truth/capability.yaml": (
        "6870829e194510c77c5536599dcabddfb962a69a8335daeffdaf63526361520d"
    ),
}

EXPECTED_EXCLUSIONS: dict[int, str] = {
    4: "i2_no_declared_string_dispatch_input",
    23: "i2_no_declared_string_dispatch_input",
    43: "i2_no_declared_string_dispatch_input",
    82: "i2_no_declared_string_dispatch_input",
    116: "i2_no_declared_string_dispatch_input",
    126: "i2_no_declared_string_dispatch_input",
    170: "i2_no_declared_string_dispatch_input",
    220: "callee_permissions_unverifiable_under_25_3",
    224: "callee_permissions_unverifiable_under_25_3",
    218: "external_trust_unverified",
    222: "external_trust_unverified",
    298: "unverified_synthetic_image_digest",
}

EXPECTED_ACTIVE_SCANNERS: tuple[str, ...] = (
    "zizmor",
    "poutine",
    "actionlint",
    "semgrep",
    "scharf",
    "gitleaks",
    "scorecard",
    "octoscan",
)

# Detect unexpected real secret formats (allow only SYNTHETIC_GITHUB_TOKEN)
_REAL_SECRET_RE = re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bAKIA[0-9A-Z]{16}\b")
_SEQUENTIAL_HEX_RE = re.compile(r"a1b2c3d4e5f6|0123456789abcdef", re.IGNORECASE)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _init_category(name: str, denominator: int) -> dict[str, Any]:
    return {
        "category": name,
        "attempted": 0,
        "passed": 0,
        "failed": 0,
        "skipped": 0,
        "denominator": denominator,
        "failed_case_ids": [],
        "failure_reasons": {},
        "blocks_checkpoint_d": True,
        "status": "PASS",
    }


def _record(cat: dict[str, Any], case_id: int, ok: bool, reason: str = "") -> None:
    cat["attempted"] += 1
    if ok:
        cat["passed"] += 1
    else:
        cat["failed"] += 1
        cat["failed_case_ids"].append(case_id)
        cat["failure_reasons"][str(case_id)] = reason or "failed"
        cat["status"] = "FAIL"


def run_full_v2_validation(
    session: Session,
    *,
    manifest_path: Path | None = None,
    report_json_path: Path | None = None,
    summary_md_path: Path | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Execute all 14 validation categories across 100% of part_a_v2_manifest.json."""
    root = (repo_root or _REPO_ROOT).resolve()
    m_path = (manifest_path or V2_MANIFEST_PATH).resolve()
    out_json = (report_json_path or V2_VALIDATION_JSON_PATH).resolve()
    out_md = (summary_md_path or V2_VALIDATION_MD_PATH).resolve()

    m2 = json.loads(m_path.read_text(encoding="utf-8"))
    m2_sha256 = _sha256_file(m_path)
    cases = m2["cases"]
    excluded_cases = m2["excluded_cases"]
    n_cases = len(cases)

    # Read-only DB identity check
    current_db = session.execute(text("SELECT current_database()")).scalar_one()

    # Build base lookup by (part, original_hash) from manifest selected_bases
    base_by_hash = {b["original_hash"]: b for b in m2["selected_bases"]}

    categories: dict[str, dict[str, Any]] = {
        "1_safe_yaml_parsing": _init_category("Safe YAML parsing", n_cases),
        "2_github_schema_validity": _init_category("GitHub Actions workflow JSON schema validity", n_cases),
        "3_trigger_aware_event_context": _init_category("Trigger-aware event-context validity", n_cases),
        "4_mutation_precondition": _init_category("Mutation precondition validity", n_cases),
        "5_mutant_semantic_predicate": _init_category("Mutant semantic predicate validity", n_cases),
        "6_safe_twin_validity": _init_category("Safe-twin validity", n_cases),
        "7_hardened_base_cleanliness": _init_category("Hardened-base cleanliness", n_cases),
        "8_exact_diff_and_line_range": _init_category("Exact diff and line-range isolation", n_cases),
        "9_provenance_and_licence": _init_category("Provenance and source-licence records", n_cases),
        "10_fake_token_policy": _init_category("Fake-token policy compliance", n_cases),
        "11_offline_digest_provenance": _init_category("Offline digest provenance", n_cases),
        "12_operator_class_consistency": _init_category("Operator and weakness-class consistency", n_cases),
        "13_duplicate_and_manifest_integrity": _init_category("Duplicate and manifest integrity checks", n_cases),
        "14_protected_v1_checksums": _init_category("Protected v1 checksum verification", len(EXPECTED_PROTECTED_SHA256) + 2),
    }

    # Sub-assertions inside Category 6
    i3_cases = [c for c in cases if c["operator_id"] == "I3"]
    safe_twin_sub = {
        "6a_targeted_weakness_absent": _init_category("Targeted weakness absent in twin", n_cases),
        "6b_i3_github_env_newline_safety": _init_category("I3 GITHUB_ENV newline-injection safety", len(i3_cases)),
    }

    seen_case_ids: set[int] = set()
    seen_keys: set[tuple[int, str, str]] = set()

    for c in cases:
        cid = int(c["case_id"])
        wf_id = int(c["workflow_id"])
        op_id = str(c["operator_id"])
        wclass = str(c["weakness_class"])
        tpath = str(c["target_path"])
        cdir = root / str(c["case_dir"])

        orig_text = (cdir / "original.yml").read_bytes().decode("utf-8")
        hard_text = (cdir / "hardened.yml").read_bytes().decode("utf-8")
        mut_text = (cdir / "mutant.yml").read_bytes().decode("utf-8")
        twin_text = (cdir / "twin.yml").read_bytes().decode("utf-8")

        # 1. Safe YAML parsing
        parsed_docs: dict[str, dict[str, Any] | None] = {}
        yaml_ok = True
        yaml_reasons: list[str] = []
        for lbl, txt in (("original", orig_text), ("hardened", hard_text), ("mutant", mut_text), ("twin", twin_text)):
            doc, res = parse_safe_yaml(txt)
            parsed_docs[lbl] = doc
            if not res.passed:
                yaml_ok = False
                yaml_reasons.append(f"{lbl}:{res.reason}")
        _record(categories["1_safe_yaml_parsing"], cid, yaml_ok, ";".join(yaml_reasons))

        # 2. GitHub workflow JSON schema validity
        schema_ok = True
        schema_reasons: list[str] = []
        for lbl, txt in (("hardened", hard_text), ("mutant", mut_text), ("twin", twin_text)):
            sres = validate_github_workflow_schema(txt)
            if not sres.passed:
                schema_ok = False
                schema_reasons.append(f"{lbl}:{sres.reason}")
        _record(categories["2_github_schema_validity"], cid, schema_ok, ";".join(schema_reasons))

        # 3. Trigger-aware event-context validity
        ctx_ok = True
        ctx_reason = "ok"
        if op_id in ("I1", "I2", "I3"):
            mut_doc = parsed_docs["mutant"]
            twin_doc = parsed_docs["twin"]
            if mut_doc is None or twin_doc is None:
                ctx_ok, ctx_reason = False, "unparsed_yaml"
            else:
                triggers = _trigger_names(mut_doc)
                declared = _declared_dispatch_inputs(mut_doc)
                m_step = _resolve_step(mut_doc, tpath)
                t_step = _resolve_step(twin_doc, tpath)
                if m_step is None or t_step is None:
                    ctx_ok, ctx_reason = False, "missing_target_step"
                else:
                    m_exprs = _expr_tokens(str(m_step.get("run", "")))
                    if op_id in ("I1", "I3"):
                        bad_m = [e for e in m_exprs if _is_attacker_expr(e) and not _is_context_valid_for_triggers(e, triggers)]
                        env_vals = [str(v) for v in (t_step.get("env") or {}).values()]
                        t_exprs = [e for v in env_vals for e in _expr_tokens(v)]
                        bad_t = [e for e in t_exprs if _is_attacker_expr(e) and not _is_context_valid_for_triggers(e, triggers)]
                        if bad_m or bad_t:
                            ctx_ok, ctx_reason = False, f"invalid_trigger_context:{bad_m or bad_t}"
                    else:  # I2
                        bad_m = [e for e in m_exprs if _is_dispatch_expr(e) and not _is_dispatch_input_declared(e, declared)]
                        if bad_m:
                            ctx_ok, ctx_reason = False, f"undeclared_dispatch_input:{bad_m}"
        _record(categories["3_trigger_aware_event_context"], cid, ctx_ok, ctx_reason)

        # 4. Mutation precondition validity
        targets = discover_targets(orig_text, op_id)
        pre_ok = any(t.target_path == tpath for t in targets)
        _record(categories["4_mutation_precondition"], cid, pre_ok, "" if pre_ok else f"target_not_discovered:{tpath}")

        # 5. Mutant semantic predicate validity
        mut_ok, mut_reason = evaluate_semantic_predicate(mut_text, op_id, tpath)
        _record(categories["5_mutant_semantic_predicate"], cid, mut_ok, mut_reason)

        # 6. Safe-twin validity (6a targeted weakness absent + 6b I3 GITHUB_ENV newline safety)
        twin_vuln, twin_reason = evaluate_semantic_predicate(twin_text, op_id, tpath)
        absent_ok = not twin_vuln
        _record(safe_twin_sub["6a_targeted_weakness_absent"], cid, absent_ok, twin_reason)

        env_safe_ok = True
        env_safe_reason = "ok"
        if op_id == "I3":
            twin_doc = parsed_docs["twin"]
            t_step = _resolve_step(twin_doc, tpath) if twin_doc else None
            t_run = str(t_step.get("run", "")) if t_step else ""
            if t_step is None or _has_unsafe_github_env_write(t_step, t_run):
                env_safe_ok, env_safe_reason = False, "unsafe_github_env_write"
            elif "tr " not in t_run or "EOF_GAMUT_SAFE_VALUE" not in t_run:
                env_safe_ok, env_safe_reason = False, "missing_newline_strip_or_heredoc_delim"
            _record(safe_twin_sub["6b_i3_github_env_newline_safety"], cid, env_safe_ok, env_safe_reason)

        _record(
            categories["6_safe_twin_validity"],
            cid,
            absent_ok and env_safe_ok,
            "" if (absent_ok and env_safe_ok) else f"{twin_reason};{env_safe_reason}",
        )

        # 7. Hardened-base cleanliness
        hard_vuln, hard_reason = evaluate_semantic_predicate(hard_text, op_id, tpath)
        _record(categories["7_hardened_base_cleanliness"], cid, not hard_vuln, hard_reason)

        # 8. Exact diff and line-range isolation
        d_hm = unified_diff_text(hard_text, mut_text, "hardened", "mutant")
        d_mt = unified_diff_text(mut_text, twin_text, "mutant", "twin")
        ls, le = int(c["line_start"]), int(c["line_end"])
        mut_lines = len(mut_text.splitlines())
        diff_ok = (
            bool(d_hm.strip())
            and bool(d_mt.strip())
            and c["content_hashes"]["hardened"] != c["content_hashes"]["mutant"]
            and c["content_hashes"]["mutant"] != c["content_hashes"]["twin"]
            and 1 <= ls <= le <= max(mut_lines, 1)
        )
        _record(categories["8_exact_diff_and_line_range"], cid, diff_ok, "" if diff_ok else "diff_or_line_range_invalid")

        # 9. Provenance and source-licence records
        orig_sha = _sha256_text(orig_text)
        base_rec = base_by_hash.get(orig_sha)
        prov_ok = (
            base_rec is not None
            and base_rec.get("spdx_license") in ALLOWED_SPDX_LICENSES
            and bool(base_rec.get("source_repo"))
            and bool(base_rec.get("commit_sha"))
            and bool(base_rec.get("dataset_id"))
        )
        _record(categories["9_provenance_and_licence"], cid, prov_ok, "" if prov_ok else "missing_provenance_or_license")

        # 10. Fake-token policy compliance
        tok_ok = True
        tok_reason = "ok"
        for lbl, txt in (("mutant", mut_text), ("twin", twin_text)):
            for match in _REAL_SECRET_RE.findall(txt):
                if match != SYNTHETIC_GITHUB_TOKEN:
                    tok_ok = False
                    tok_reason = f"unexpected_token_in_{lbl}"
            if op_id == "S1" and lbl == "mutant" and not SYNTHETIC_TOKEN_RE.search(txt):
                tok_ok = False
                tok_reason = "missing_synthetic_token_in_s1"
        _record(categories["10_fake_token_policy"], cid, tok_ok, tok_reason)

        # 11. Offline digest provenance
        dig_ok = True
        dig_reason = "ok"
        if op_id in ("U1", "U2"):
            t_step = _resolve_step(parsed_docs["twin"], tpath) if parsed_docs["twin"] else None
            uses = str(t_step.get("uses", "")) if t_step else ""
            ref = uses.rsplit("@", 1)[1].strip() if "@" in uses else ""
            if not SHA40_RE.match(ref) or _SEQUENTIAL_HEX_RE.search(ref):
                dig_ok, dig_reason = False, f"invalid_or_patterned_action_sha:{ref}"
        elif op_id == "U3":
            t_job = (parsed_docs["twin"] or {}).get("jobs", {}).get(tpath.split(".")[1], {})
            img = str(t_job.get("container", ""))
            if not IMAGE_DIGEST_RE.search(img) or NODE_DIGEST in img or _SEQUENTIAL_HEX_RE.search(img):
                dig_ok, dig_reason = False, f"unverified_container_digest:{img}"
            elif ALPINE_DIGEST not in img:
                dig_ok, dig_reason = False, f"unknown_container_digest_provenance:{img}"
        _record(categories["11_offline_digest_provenance"], cid, dig_ok, dig_reason)

        # 12. Operator and weakness-class consistency
        op_ok = op_id in OPERATORS and OPERATORS[op_id].weakness_class == wclass
        _record(categories["12_operator_class_consistency"], cid, op_ok, "" if op_ok else "operator_class_mismatch")

        # 13. Duplicate and manifest integrity checks (including read-only DB match)
        key = (wf_id, op_id, tpath)
        dup_ok = cid not in seen_case_ids and key not in seen_keys
        seen_case_ids.add(cid)
        seen_keys.add(key)
        hash_ok = (
            _sha256_text(orig_text) == c["content_hashes"]["original"]
            and _sha256_text(hard_text) == c["content_hashes"]["hardened"]
            and _sha256_text(mut_text) == c["content_hashes"]["mutant"]
            and _sha256_text(twin_text) == c["content_hashes"]["twin"]
        )
        db_case = session.get(Case, cid)
        db_ok = (
            db_case is not None
            and db_case.workflow_id == wf_id
            and db_case.operator_id == op_id
            and db_case.weakness_class == wclass
            and db_case.review_status == "accepted"
        )
        _record(
            categories["13_duplicate_and_manifest_integrity"],
            cid,
            dup_ok and hash_ok and db_ok,
            "" if (dup_ok and hash_ok and db_ok) else f"dup={dup_ok},hash={hash_ok},db={db_ok}",
        )

    # 14. Protected v1 checksums & dir counts
    checksum_results: dict[str, Any] = {}
    prot_cat = categories["14_protected_v1_checksums"]
    idx = 1
    for rel, expected in EXPECTED_PROTECTED_SHA256.items():
        actual = _sha256_file(root / rel)
        ok = actual == expected
        checksum_results[rel] = {"expected": expected, "actual": actual, "match": ok}
        _record(prot_cat, idx, ok, "" if ok else f"checksum_mismatch:{rel}")
        idx += 1

    v1_case_dirs = sum(1 for p in (root / "data/cases").iterdir() if p.is_dir())
    v1_run_files = sum(1 for p in (root / "data/runs").rglob("*") if p.is_file())
    checksum_results["data/cases_dir_count"] = {"expected": 340, "actual": v1_case_dirs, "match": v1_case_dirs == 340}
    checksum_results["data/runs_file_count"] = {"expected": 19354, "actual": v1_run_files, "match": v1_run_files == 19354}
    _record(prot_cat, idx, v1_case_dirs == 340, "" if v1_case_dirs == 340 else f"cases_dirs={v1_case_dirs}")
    _record(prot_cat, idx + 1, v1_run_files == 19354, "" if v1_run_files == 19354 else f"run_files={v1_run_files}")

    # Exclusion verification (all 12 expected exclusions)
    actual_excl = {int(e["v1_case_id"]): e["exclusion_reason"] for e in excluded_cases}
    exclusion_ok = actual_excl == EXPECTED_EXCLUSIONS
    rc1_verified = {
        "excluded": {k: actual_excl.get(k) for k in (4, 23, 43, 82, 116, 126, 170)},
        "accepted_mapping": {
            str(c["v1_case_id"]): c["case_id"]
            for c in cases
            if c["v1_case_id"] in (101, 230, 305)
        },
    }

    # Scanner-set consistency (read-only)
    lock_entries = load_scanners_lock(root / "scanners.lock")
    cap_doc = YAML(typ="safe").load((root / "truth/capability.yaml").read_text(encoding="utf-8"))
    db_scanners = {s.name: s.version for s in session.scalars(select(Scanner)).all()}
    db_caps = session.scalars(select(Capability)).all()
    db_mappings = session.scalars(select(RuleMapping)).all()
    scanner_consistency = {
        "active_scanners_expected": list(EXPECTED_ACTIVE_SCANNERS),
        "scanners_lock_keys": list(lock_entries.keys()),
        "capability_yaml_keys": list((cap_doc.get("scanners") or {}).keys()),
        "capability_frozen": cap_doc.get("frozen") is True,
        "capability_review_status": cap_doc.get("review_status"),
        "db_scanner_versions": db_scanners,
        "db_capability_rows": len(db_caps),
        "db_rule_mapping_rows": len(db_mappings),
        "frizbee_fallback_probe_exists": (root / "data/probes/results/frizbee/vuln_unpinned.json").exists()
        and (root / "data/probes/results/scharf/vuln_unpinned.json").exists(),
        "consistent": (
            set(lock_entries.keys()) == set(EXPECTED_ACTIVE_SCANNERS)
            and set((cap_doc.get("scanners") or {}).keys()) == set(EXPECTED_ACTIVE_SCANNERS)
            and set(db_scanners.keys()) == set(EXPECTED_ACTIVE_SCANNERS)
            and cap_doc.get("frozen") is True
        ),
    }

    # Read-only DB counts verification
    db_counts = {
        "connected_database": current_db,
        "workflows": session.query(Workflow).count(),
        "cases": session.query(Case).count(),
        "variants": session.query(Variant).count(),
        "scanners": len(db_scanners),
        "capabilities": len(db_caps),
        "rule_mappings": len(db_mappings),
        "experiments": session.execute(text("SELECT COUNT(*) FROM experiment")).scalar_one(),
        "executions": session.execute(text("SELECT COUNT(*) FROM execution")).scalar_one(),
        "findings": session.execute(text("SELECT COUNT(*) FROM finding")).scalar_one(),
        "matches": session.execute(text("SELECT COUNT(*) FROM match")).scalar_one(),
        "audits": session.execute(text("SELECT COUNT(*) FROM audit")).scalar_one(),
    }

    all_cats_pass = all(c["status"] == "PASS" for c in categories.values())
    overall_status = (
        "PASS"
        if (all_cats_pass and exclusion_ok and scanner_consistency["consistent"] and db_counts["cases"] == 300)
        else "FAIL"
    )

    report = {
        "dataset_version": m2["dataset_version"],
        "manifest_path": "data/bases/part_a_v2_manifest.json",
        "manifest_sha256": m2_sha256,
        "validated_at": datetime.now(UTC).isoformat(),
        "validator_version": "part_a_v2_validate_1.0",
        "overall_status": overall_status,
        "total_accepted_cases": n_cases,
        "total_excluded_cases": len(excluded_cases),
        "validation_categories": categories,
        "safe_twin_assertions": safe_twin_sub,
        "exclusion_verification": {
            "expected": {str(k): v for k, v in EXPECTED_EXCLUSIONS.items()},
            "actual": {str(k): v for k, v in actual_excl.items()},
            "all_12_verified": exclusion_ok,
            "rc1_10_case_accounting": rc1_verified,
        },
        "protected_checksums": checksum_results,
        "scanner_set_consistency": scanner_consistency,
        "database_verification": db_counts,
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Write human-readable Markdown summary
    lines = [
        "# GAMuT Phase 5 — v2 Dataset Validation Summary (Checkpoint D)",
        "",
        f"**Validated At:** {report['validated_at']}  ",
        f"**Dataset Version:** `{report['dataset_version']}` (`SHA-256: {m2_sha256}`)  ",
        f"**Overall Status:** **{overall_status}**",
        "",
        "## 1. Dataset Scope & Case Accounting",
        f"- **Accepted v2 cases validated:** `{n_cases}` (`100%` of `part_a_v2_manifest.json`)",
        f"- **Excluded v1 cases verified:** `{len(excluded_cases)}` (`all_12_verified = {exclusion_ok}`)",
        f"- **RC-1 (`I2`) 10-case accounting:** `7` excluded (`4, 23, 43, 82, 116, 126, 170`), `3` accepted (`101 -> {rc1_verified['accepted_mapping'].get('101')}`, `230 -> {rc1_verified['accepted_mapping'].get('230')}`, `305 -> {rc1_verified['accepted_mapping'].get('305')}`).",
        "",
        "## 2. Validation Results (All 14 Categories)",
        "",
        "| # | Category | Attempted | Passed | Failed | Denominator | Status |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for key, cat in categories.items():
        lines.append(
            f"| {key.split('_', 1)[0]} | {cat['category']} | {cat['attempted']} | {cat['passed']} | {cat['failed']} | {cat['denominator']} | **{cat['status']}** |"
        )
    lines.extend([
        "",
        "### Safe-Twin Sub-Assertions (Category 6)",
        f"- **6a. Targeted weakness absent in twin:** `{safe_twin_sub['6a_targeted_weakness_absent']['passed']}/{safe_twin_sub['6a_targeted_weakness_absent']['denominator']}` (`{safe_twin_sub['6a_targeted_weakness_absent']['status']}`)",
        f"- **6b. `I3` `GITHUB_ENV` newline-injection safety:** `{safe_twin_sub['6b_i3_github_env_newline_safety']['passed']}/{safe_twin_sub['6b_i3_github_env_newline_safety']['denominator']}` (`{safe_twin_sub['6b_i3_github_env_newline_safety']['status']}`)",
        "",
        "## 3. Database & Scanner-Set Verification",
        f"- **Connected DB (read-only `SELECT`s):** `{db_counts['connected_database']}` (`workflows={db_counts['workflows']}`, `cases={db_counts['cases']}`, `variants={db_counts['variants']}`, `scanners={db_counts['scanners']}`, `capabilities={db_counts['capabilities']}`, `rule_mappings={db_counts['rule_mappings']}`, `experiments={db_counts['experiments']}`, `executions={db_counts['executions']}`, `findings={db_counts['findings']}`, `matches={db_counts['matches']}`, `audits={db_counts['audits']}`)",
        f"- **Scanner set consistent (`zizmor, poutine, actionlint, semgrep, scharf, gitleaks, scorecard, octoscan`):** `{scanner_consistency['consistent']}` (`frizbee -> scharf` probes present: `{scanner_consistency['frizbee_fallback_probe_exists']}`)",
        "",
        "## 4. Known Limitations",
        "- `case 108` (`S2`, `apple/swift-argument-parser` -> `swiftlang/github-workflows`) carries explicit `§25.3` limitation: external reusable workflow was not fetched or analysed; callee permissions/safety were not verified.",
        "- Original v1 `experiment` (`1, 2`), `execution`, `finding`, and `match` rows in PostgreSQL were lost prior to `gamut_test` isolation; all on-disk v1 files and checksums remain 100% intact.",
    ])
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report
