"""Phase 1 validation tests for scanners.lock, vendored Semgrep rules, probes, and truth candidates."""

from __future__ import annotations

import hashlib
import json
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXPECTED_SCANNERS = {
    "zizmor",
    "poutine",
    "actionlint",
    "semgrep",
    "scharf",
    "gitleaks",
    "scorecard",
    "octoscan",
}
CORE_CLASSES = {
    "injection",
    "excessive_permissions",
    "unpinned_dependencies",
    "privileged_triggers",
    "secrets_exposure",
}
PROBE_IDS = [
    "empty",
    "clean",
    "malformed",
    "nonexistent",
    "vuln_injection",
    "vuln_permissions",
    "vuln_unpinned",
    "vuln_privileged_trigger",
    "vuln_secrets",
]


def test_scanners_lock_config_hashes_and_semgrep_rules() -> None:
    lock = yaml.safe_load((ROOT / "scanners.lock").read_text(encoding="utf-8"))
    assert lock["active_scanner_count"] == 8
    assert set(lock["scanners"].keys()) == EXPECTED_SCANNERS
    assert "frizbee" in lock["retired_scanners"]
    assert lock["scanners"]["zizmor"]["persona"] == "regular"
    assert "--persona=regular" in lock["scanners"]["zizmor"]["default_invocation"]

    for name, entry in lock["scanners"].items():
        assert entry["version"], f"{name} missing version"
        assert entry["image_digest"].startswith("sha256:"), f"{name} missing image_digest"
        cfg_obj = {
            "default_invocation": entry["default_invocation"],
            "input_shape": entry["input_shape"],
            "persona": entry.get("persona"),
        }
        expected_cfg_hash = hashlib.sha256(
            json.dumps(cfg_obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        assert entry["config_hash"] == expected_cfg_hash, f"{name} config_hash mismatch"

    rules_dir = ROOT / lock["semgrep_vendored_rules"]["vendored_path"]
    entries = []
    for f in sorted(rules_dir.rglob("*")):
        if f.is_file():
            rel = f.relative_to(rules_dir).as_posix()
            entries.append((rel, hashlib.sha256(f.read_bytes()).hexdigest()))
    assert len(entries) == lock["semgrep_vendored_rules"]["file_count"]
    manifest_hash = hashlib.sha256(
        "".join(f"{r}\t{d}\n" for r, d in entries).encode("utf-8")
    ).hexdigest()
    assert manifest_hash == lock["semgrep_vendored_rules"]["manifest_sha256"]


def test_capability_and_rule_mappings_candidate_schema() -> None:
    cap = yaml.safe_load((ROOT / "truth" / "capability.yaml").read_text(encoding="utf-8"))
    assert cap["review_status"] == "approved"
    assert cap["frozen"] is True
    assert set(cap["scanners"].keys()) == EXPECTED_SCANNERS
    assert cap["scanners"]["zizmor"]["classes"]["excessive_permissions"]["level"] == "no"
    assert cap["scanners"]["scharf"]["classes"]["unpinned_dependencies"]["level"] == "yes"

    for s_name, s_data in cap["scanners"].items():
        assert set(s_data["classes"].keys()) == CORE_CLASSES
        for cls_name, cls_data in s_data["classes"].items():
            assert cls_data["level"] in {"yes", "partial", "no"}, f"{s_name}.{cls_name}"
            assert cls_data["evidence_ref"]

        rm_path = ROOT / "truth" / "rule_mappings" / f"{s_name}.yaml"
        assert rm_path.exists(), f"Missing rule mapping for {s_name}"
        rm = yaml.safe_load(rm_path.read_text(encoding="utf-8"))
        assert rm["review_status"] == "approved"
        assert rm["frozen"] is True
        for m in rm["mappings"]:
            assert m["class"] is None or m["class"] in CORE_CLASSES

    retired_rm = yaml.safe_load((ROOT / "truth" / "rule_mappings" / "frizbee.yaml").read_text(encoding="utf-8"))
    assert retired_rm["status"] == "retired_replaced_by_scharf"
    assert retired_rm["review_status"] == "approved"
    assert retired_rm["frozen"] is True


def test_all_72_active_probe_results_and_hash_integrity() -> None:
    probes_dir = ROOT / "data" / "probes"
    results_dir = probes_dir / "results"
    for s_name in EXPECTED_SCANNERS:
        for p_id in PROBE_IDS:
            rf = results_dir / s_name / f"{p_id}.json"
            assert rf.exists(), f"Missing probe result {rf}"
            data = json.loads(rf.read_text(encoding="utf-8"))
            assert data["network"] == "none"
            assert data["timed_out"] is False
            if p_id != "nonexistent":
                expected_sha = hashlib.sha256((probes_dir / f"{p_id}.yml").read_bytes()).hexdigest()
                assert data["input_sha256"] == expected_sha

    # Verify scharf detected both @v4 and @main offline
    sc_unpinned = json.loads((results_dir / "scharf" / "vuln_unpinned.json").read_text(encoding="utf-8"))
    assert sc_unpinned["exit_code"] == 0
    sc_out = json.loads(sc_unpinned["stdout"])
    assert sc_out["status"] == "complete-with-findings"
    assert sc_out["violation_count"] == 2

    # Verify gitleaks detected synthetic token with redaction
    gl_secrets = json.loads((results_dir / "gitleaks" / "vuln_secrets.json").read_text(encoding="utf-8"))
    assert gl_secrets["exit_code"] == 1
    assert "ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456" not in gl_secrets["stdout"]
    findings = json.loads(gl_secrets["stdout"])
    assert len(findings) == 1 and findings[0]["RuleID"] == "github-pat"
