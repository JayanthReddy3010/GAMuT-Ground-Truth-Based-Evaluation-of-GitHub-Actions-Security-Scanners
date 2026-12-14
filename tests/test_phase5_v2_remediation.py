"""Regression tests for Phase 5 v2 root-cause remediation (RC-1 through RC-5)."""

from __future__ import annotations

import subprocess

from gamut.mutate.engine import generate_mutation
from gamut.mutate.registry import discover_targets
from gamut.validate.predicates import evaluate_semantic_predicate
from gamut.validate.validators import validate_mutation_artifact

DISPATCH_NO_INPUTS = """\
name: Dispatch No Inputs
on:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: echo "hello"
"""

DISPATCH_BOOL_ONLY = """\
name: Dispatch Bool Only
on:
  workflow_dispatch:
    inputs:
      smoke_test:
        type: boolean
        default: false
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: echo "hello"
"""

DISPATCH_WITH_STRING = """\
name: Dispatch With String
on:
  workflow_dispatch:
    inputs:
      image_tag:
        type: string
        required: true
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: echo "hello"
"""

ISSUE_COMMENT_WF = """\
name: Issue Comment Bot
on:
  issue_comment:
    types: [created]
permissions:
  contents: read
jobs:
  triage:
    runs-on: ubuntu-latest
    steps:
      - run: echo "triaging"
"""

ISSUES_WF = """\
name: Issues Bot
on:
  issues:
    types: [opened]
permissions:
  contents: read
jobs:
  triage:
    runs-on: ubuntu-latest
    steps:
      - run: echo "triaging"
"""

PR_WF = """\
name: PR Bot
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: echo "building"
"""

EXIT_STEP_WF = """\
name: Exit Step
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - name: Bail
        run: |
          blocked=1
          exit "$blocked"
"""

REUSABLE_CALLER_WF = """\
name: Reusable Caller
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  call-release:
    uses: example-org/release-pipelines/.github/workflows/publish.yml@a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2
    secrets:
      GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}
"""


def test_rc1_i2_excludes_missing_and_boolean_only_inputs() -> None:
    assert discover_targets(DISPATCH_NO_INPUTS, "I2") == []
    assert discover_targets(DISPATCH_BOOL_ONLY, "I2") == []

    targets = discover_targets(DISPATCH_WITH_STRING, "I2")
    assert len(targets) == 1
    assert targets[0].metadata["dispatch_input"] == "image_tag"

    artifact = generate_mutation(DISPATCH_WITH_STRING, "I2", targets[0].target_path)
    assert "github.event.inputs.image_tag" in artifact.mutant_yaml
    assert "github.event.inputs.target" not in artifact.mutant_yaml
    report = validate_mutation_artifact(artifact)
    assert report.valid is True


def test_rc1_i2_predicate_rejects_undeclared_dispatch_input() -> None:
    bad_mutant = DISPATCH_WITH_STRING.replace(
        'echo "hello"', 'echo "${{ github.event.inputs.target }}"'
    )
    ok, reason = evaluate_semantic_predicate(bad_mutant, "I2", "jobs.build.steps[0]")
    assert ok is False
    assert reason == "no_valid_dispatch_input_in_run"


def test_rc2_i1_and_i3_are_trigger_aware_for_issue_comment_and_issues() -> None:
    ic_targets = discover_targets(ISSUE_COMMENT_WF, "I1")
    assert len(ic_targets) == 1
    assert ic_targets[0].metadata["event_context"] == "github.event.comment.body"
    ic_art = generate_mutation(ISSUE_COMMENT_WF, "I1", ic_targets[0].target_path)
    assert "github.event.comment.body" in ic_art.mutant_yaml
    assert "pull_request.title" not in ic_art.mutant_yaml
    assert validate_mutation_artifact(ic_art).valid is True

    iss_targets = discover_targets(ISSUES_WF, "I1")
    assert iss_targets[0].metadata["event_context"] == "github.event.issue.title"
    iss_art = generate_mutation(ISSUES_WF, "I1", iss_targets[0].target_path)
    assert "github.event.issue.title" in iss_art.mutant_yaml
    assert validate_mutation_artifact(iss_art).valid is True

    # Invalid cross-trigger combo must be rejected by independent predicate
    bad_ic = ISSUE_COMMENT_WF.replace(
        'echo "triaging"', 'echo "${{ github.event.pull_request.title }}"'
    )
    ok, _ = evaluate_semantic_predicate(bad_ic, "I1", "jobs.triage.steps[0]")
    assert ok is False


def test_rc3_i3_safe_twin_prevents_newline_and_delimiter_injection(tmp_path) -> None:
    targets = discover_targets(PR_WF, "I3")
    assert len(targets) == 1
    art = generate_mutation(PR_WF, "I3", targets[0].target_path)
    report = validate_mutation_artifact(art)
    assert report.valid is True

    # Predicate must reject old unsafe echo "VAL=$PR_TITLE" >> "$GITHUB_ENV" twin
    unsafe_twin = PR_WF.replace(
        '      - run: echo "building"',
        '      - env:\n          PR_TITLE: ${{ github.event.pull_request.title }}\n        run: |\n          echo "building"\n          echo "VAL=$PR_TITLE" >> "$GITHUB_ENV"',
    )
    ok_old, reason_old = evaluate_semantic_predicate(unsafe_twin, "I3", "jobs.build.steps[0]")
    assert ok_old is True
    assert reason_old == "unsanitized_github_env_write"

    # Execute only the sanitized twin snippet in bash against adversarial payloads
    # (never executing the workflow YAML itself)
    from ruamel.yaml import YAML

    doc = YAML(typ="safe").load(art.twin_yaml)
    twin_run = doc["jobs"]["build"]["steps"][0]["run"]
    for payload in [
        "normal title",
        "evil\nLD_PRELOAD=/tmp/pwn.so\nEOF_GAMUT_SAFE_VALUE\nEXTRA=1",
        "cr\r\ninjection",
        "",
    ]:
        env_file = tmp_path / "github_env.txt"
        env_file.write_text("", encoding="utf-8")
        subprocess.run(
            ["bash", "-euo", "pipefail", "-c", twin_run],
            env={
                "PATH": "/usr/bin:/bin",
                "PR_TITLE": payload,
                "GITHUB_ENV": str(env_file),
            },
            capture_output=True,
            text=True,
            check=True,
        )
        content = env_file.read_text(encoding="utf-8")
        lines = content.splitlines()
        assert lines[0] == "VAL<<EOF_GAMUT_SAFE_VALUE"
        assert lines[-1] == "EOF_GAMUT_SAFE_VALUE"
        assert len(lines) == 3  # exactly VAL<<DELIM, 1 sanitized line, DELIM (no extra vars)


def test_rc4_s3_excludes_step_ending_with_exit() -> None:
    assert discover_targets(EXIT_STEP_WF, "S3") == []


def test_rc5_p2_excludes_reusable_workflow_caller_job() -> None:
    assert discover_targets(REUSABLE_CALLER_WF, "P2") == []
    # P3 still works on reusable caller jobs if needed, or non-reusable jobs work for P2
    pr_p2 = discover_targets(PR_WF, "P2")
    assert len(pr_p2) == 1


def test_def08_provenance_on_key_and_license_allowlist_alignment() -> None:
    import json

    import gamut.part_a.v2_validate as v2v
    from gamut.part_a.provenance import ALLOWED_SPDX_LICENSES, normalize_yaml_for_dedup

    norm = json.loads(normalize_yaml_for_dedup("name: CI\non: [push]\njobs: {}\n"))
    assert "on" in norm
    assert "True" not in norm
    assert v2v.ALLOWED_SPDX_LICENSES is ALLOWED_SPDX_LICENSES
    assert {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause"} <= ALLOWED_SPDX_LICENSES
