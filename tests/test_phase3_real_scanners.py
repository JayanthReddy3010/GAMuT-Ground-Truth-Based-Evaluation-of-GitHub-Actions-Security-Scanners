"""End-to-end real Docker execution smoke tests for all 8 pinned Phase 1 scanners."""

from __future__ import annotations

import pathlib

import pytest

from gamut.runs.evidence import store_raw_evidence, verify_evidence_hash
from gamut.scanners.adapters import run_scanner_adapter
from gamut.scanners.normalise import normalise_scanner_output
from gamut.scanners.registry import load_scanners_lock
from gamut.scanners.workspace import prepare_workspace

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROBES = ROOT / "data" / "probes"


@pytest.mark.parametrize(
    ("scanner_name", "probe_name", "expected_class"),
    [
        ("zizmor", "vuln_injection.yml", "injection"),
        ("poutine", "vuln_injection.yml", "injection"),
        ("actionlint", "vuln_injection.yml", "injection"),
        ("semgrep", "vuln_injection.yml", "injection"),
        ("scharf", "vuln_unpinned.yml", "unpinned_dependencies"),
        ("gitleaks", "vuln_secrets.yml", "secrets_exposure"),
        ("scorecard", "vuln_unpinned.yml", "unpinned_dependencies"),
        ("octoscan", "vuln_injection.yml", "injection"),
    ],
)
def test_real_docker_scanner_end_to_end(
    scanner_name: str,
    probe_name: str,
    expected_class: str,
    tmp_path: pathlib.Path,
) -> None:
    specs = load_scanners_lock()
    spec = specs[scanner_name]
    wf_yaml = (PROBES / probe_name).read_text(encoding="utf-8")

    ws = prepare_workspace(
        workflow_yaml=wf_yaml,
        input_shape=spec.input_shape,
        primary_rel_path=f".github/workflows/{probe_name}",
        base_tmp_dir=tmp_path,
    )
    try:
        res = run_scanner_adapter(
            scanner_name=scanner_name,
            workspace=ws,
            verify_digest=True,
        )
    finally:
        ws.cleanup()

    assert res.status == "completed_with_findings", (
        f"{scanner_name} returned {res.status} (ec={res.exit_code}, err={res.error})"
    )
    evidence = store_raw_evidence(res, runs_root=tmp_path / "runs")
    assert verify_evidence_hash(evidence.run_dir, evidence.raw_output_hash) is True

    findings = normalise_scanner_output(
        scanner_name=scanner_name,
        machine_output=res.machine_output,
        raw_ref=evidence.raw_output_hash,
    )
    assert findings
    assert any(f.mapped_class == expected_class for f in findings), (
        f"{scanner_name} did not map any finding to {expected_class}: {findings}"
    )
