"""Unit tests for Phase 3 scanner adapters, 7 statuses, raw evidence, and 8 normalisers."""

from __future__ import annotations

import json
import pathlib
from datetime import UTC, datetime
from unittest.mock import patch

import pytest

from gamut.runs.evidence import redact_secrets, store_raw_evidence, verify_evidence_hash
from gamut.scanners.adapters import run_scanner_adapter, verify_semgrep_rules_manifest
from gamut.scanners.docker_runner import DockerRunOutput
from gamut.scanners.models import AdapterResult, ExecutionConfig
from gamut.scanners.normalise import normalise_scanner_output
from gamut.scanners.registry import load_scanners_lock
from gamut.scanners.status import classify_scanner_status
from gamut.scanners.workspace import prepare_workspace

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROBES_RESULTS = ROOT / "data" / "probes" / "results"

SIMPLE_WF = "name: CI\non: [push]\npermissions:\n  contents: read\njobs:\n  b:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n"


def test_semgrep_rules_manifest_verified() -> None:
    assert verify_semgrep_rules_manifest() is True


@pytest.mark.parametrize(
    "scanner_name",
    ["zizmor", "poutine", "actionlint", "semgrep", "scharf", "gitleaks", "scorecard", "octoscan"],
)
def test_adapter_command_construction_and_timeout(scanner_name: str, tmp_path: pathlib.Path) -> None:
    specs = load_scanners_lock()
    spec = specs[scanner_name]
    ws = prepare_workspace(
        workflow_yaml=SIMPLE_WF,
        input_shape=spec.input_shape,
        base_tmp_dir=tmp_path,
    )
    try:
        fake_out = DockerRunOutput(
            argv=("docker", "run", "--rm", spec.image),
            started_at=datetime.now(UTC),
            runtime_ms=12,
            exit_code=None,
            stdout="",
            stderr="",
            timed_out=True,
            infra_error="timeout_after_5s",
        )
        with patch("gamut.scanners.adapters.run_docker_scanner", return_value=fake_out):
            res = run_scanner_adapter(
                scanner_name=scanner_name,
                workspace=ws,
                config=ExecutionConfig(timeout_seconds=5),
                verify_digest=False,
            )
        assert res.scanner_name == scanner_name
        assert res.scanner_version == spec.version
        assert res.image_digest == spec.image_digest
        assert res.config_hash == spec.config_hash
        assert res.status == "timed_out"
    finally:
        ws.cleanup()
    assert not ws.root.exists()


def test_all_seven_execution_statuses_distinct() -> None:
    assert classify_scanner_status(
        scanner_name="actionlint", exit_code=1, stdout='[{"kind":"expression","message":"x","filepath":"a.yml","line":1}]', stderr=""
    )[0] == "completed_with_findings"
    assert classify_scanner_status(
        scanner_name="actionlint", exit_code=0, stdout="[]", stderr=""
    )[0] == "completed_zero_findings"
    assert classify_scanner_status(
        scanner_name="actionlint", exit_code=0, stdout="not-json", stderr=""
    )[0] == "failed"
    assert classify_scanner_status(
        scanner_name="actionlint", exit_code=None, stdout="", stderr="", timed_out=True
    )[0] == "timed_out"
    assert classify_scanner_status(
        scanner_name="scharf", exit_code=1, stdout="", stderr="fatal: not a git repository"
    )[0] == "unsupported"
    assert classify_scanner_status(
        scanner_name="scharf", exit_code=0, stdout="", stderr="", skipped_reason="disabled"
    )[0] == "skipped"
    assert classify_scanner_status(
        scanner_name="scharf", exit_code=1, stdout='{"status":"incomplete","complete":false}', stderr=""
    )[0] == "incomplete"


@pytest.mark.parametrize(
    ("scanner_name", "probe_file", "expected_rule", "expected_class"),
    [
        ("zizmor", "vuln_injection.json", "template-injection", "injection"),
        ("poutine", "vuln_injection.json", "injection", "injection"),
        ("actionlint", "vuln_injection.json", "expression", "injection"),
        ("semgrep", "vuln_injection.json", "rules.security.run-shell-injection", "injection"),
        ("scharf", "vuln_unpinned.json", "SCHARF001", "unpinned_dependencies"),
        ("gitleaks", "vuln_secrets.json", "github-pat", "secrets_exposure"),
        ("scorecard", "vuln_unpinned.json", "Pinned-Dependencies", "unpinned_dependencies"),
        ("octoscan", "vuln_injection.json", "expression-injection", "injection"),
    ],
)
def test_normalisers_on_real_phase1_probe_fixtures(
    scanner_name: str, probe_file: str, expected_rule: str, expected_class: str
) -> None:
    probe = json.loads((PROBES_RESULTS / scanner_name / probe_file).read_text(encoding="utf-8"))
    st, machine_out, _ = classify_scanner_status(
        scanner_name=scanner_name,
        exit_code=probe["exit_code"],
        stdout=probe["stdout"],
        stderr=probe.get("stderr") or "",
    )
    assert st == "completed_with_findings"
    findings = normalise_scanner_output(
        scanner_name=scanner_name,
        machine_output=machine_out,
        raw_ref="a" * 64,
    )
    assert findings
    matched = [f for f in findings if f.rule_id == expected_rule]
    assert matched, f"Expected {expected_rule} in {findings}"
    assert matched[0].mapped_class == expected_class
    assert not matched[0].file.startswith("/work/")


def test_normalise_preserves_unmapped_and_rejects_malformed_json() -> None:
    # zizmor artipacked has class: null in frozen mapping -> preserved with mapped_class=None
    probe = json.loads((PROBES_RESULTS / "zizmor" / "clean.json").read_text(encoding="utf-8"))
    findings = normalise_scanner_output(
        scanner_name="zizmor", machine_output=probe["stdout"], raw_ref="b" * 64
    )
    assert any(f.rule_id == "artipacked" and f.mapped_class is None for f in findings)

    # scorecard Dangerous-Workflow dual mapping
    sc_out = json.dumps({
        "checks": [
            {"name": "Dangerous-Workflow", "score": 0, "details": ["Warn: script injection with untrusted input: .github/workflows/ci.yml:12"]},
            {"name": "Dangerous-Workflow", "score": 0, "details": ["Warn: untrusted code checkout: .github/workflows/ci.yml:8"]},
        ]
    })
    sc_findings = normalise_scanner_output(
        scanner_name="scorecard", machine_output=sc_out, raw_ref="c" * 64
    )
    assert [f.mapped_class for f in sc_findings] == ["injection", "privileged_triggers"]

    with pytest.raises(ValueError, match="Malformed JSON"):
        normalise_scanner_output(scanner_name="zizmor", machine_output="{bad", raw_ref="d" * 64)


def test_raw_evidence_storage_redaction_and_hash_verification(tmp_path: pathlib.Path) -> None:
    fake_tok = "ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456"
    assert fake_tok not in redact_secrets(f"found token {fake_tok} here")

    res = AdapterResult(
        scanner_name="gitleaks",
        scanner_version="8.30.1",
        image_digest="sha256:01878c672dbd7b4d9053c5f2bf320a7f03f103d3ea4aa527fab833b9ba6e226d",
        adapter_version="1.0.0",
        config_hash="9" * 64,
        argv=("docker", "run"),
        env={},
        mounts=(),
        timeout_seconds=60,
        cpus="1.0",
        memory="1g",
        network="none",
        output_format="json",
        input_hash="1" * 64,
        started_at=datetime.now(UTC),
        runtime_ms=10,
        exit_code=1,
        files_analysed=1,
        status="completed_with_findings",
        stdout=f'[{{"RuleID":"github-pat","Secret":"{fake_tok}"}}]',
        stderr=f"leak {fake_tok}",
        machine_output=f'[{{"RuleID":"github-pat","Secret":"{fake_tok}"}}]',
    )
    stored = store_raw_evidence(res, runs_root=tmp_path)
    assert fake_tok not in stored.stdout_path.read_text(encoding="utf-8")
    assert fake_tok not in stored.stderr_path.read_text(encoding="utf-8")
    assert stored.result_path is not None
    assert fake_tok not in stored.result_path.read_text(encoding="utf-8")
    assert stored.metadata_path.is_file()
    assert verify_evidence_hash(stored.run_dir, stored.raw_output_hash) is True

    # Modifying an evidence file must cause hash verification to fail
    stored.result_path.write_text('[{"tampered": true}]', encoding="utf-8")
    assert verify_evidence_hash(stored.run_dir, stored.raw_output_hash) is False


def test_raw_evidence_metadata_redacts_argv_env_and_error(tmp_path: pathlib.Path) -> None:
    fake_ghp = "ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456"
    fake_aws = "AKIA1234567890ABCDEF"
    res = AdapterResult(
        scanner_name="gitleaks",
        scanner_version="8.30.1",
        image_digest="sha256:01878c672dbd7b4d9053c5f2bf320a7f03f103d3ea4aa527fab833b9ba6e226d",
        adapter_version="1.0.0",
        config_hash="9" * 64,
        argv=("docker", "run", "-e", f"TOK={fake_ghp}"),
        env={"AWS_KEY": fake_aws, "SAFE": "ok"},
        mounts=(),
        timeout_seconds=60,
        cpus="1.0",
        memory="1g",
        network="none",
        output_format="json",
        input_hash="2" * 64,
        started_at=datetime.now(UTC),
        runtime_ms=10,
        exit_code=1,
        files_analysed=1,
        status="failed",
        stdout="",
        stderr="",
        machine_output=None,
        error=f"command failed with token {fake_ghp} and {fake_aws}",
    )
    stored = store_raw_evidence(res, runs_root=tmp_path)
    meta_text = stored.metadata_path.read_text(encoding="utf-8")
    assert fake_ghp not in meta_text
    assert fake_aws not in meta_text
    assert "[REDACTED_SECRET]" in meta_text
    assert verify_evidence_hash(stored.run_dir, stored.raw_output_hash) is True
