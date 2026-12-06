"""Unit tests for Phase 2 Mutation Engine, bundle handling, and independent validators."""

from __future__ import annotations

import pytest

from gamut.mutate.bundle import (
    BundlePathError,
    compute_bundle_hash,
    inspect_local_dependencies,
    normalize_bundle_path,
)
from gamut.mutate.engine import generate_mutation
from gamut.mutate.registry import OPERATORS, discover_targets
from gamut.validate.predicates import evaluate_semantic_predicate
from gamut.validate.schema import parse_safe_yaml
from gamut.validate.validators import validate_mutation_artifact

PR_WORKFLOW = """\
name: PR Check
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    container: node:20@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
      - name: Run script
        run: echo "hello"
"""

DISPATCH_WORKFLOW = """\
name: Dispatch Check
on:
  workflow_dispatch:
    inputs:
      env_name:
        description: Target env
        required: true
        type: string
permissions:
  contents: read
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
      - name: Echo input
        run: echo "deploying"
"""

ISSUE_COMMENT_WORKFLOW = """\
name: Comment Bot
on:
  issue_comment:
    types: [created]
permissions:
  contents: read
jobs:
  respond:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
      - name: Reply
        run: echo "comment received"
"""

REUSABLE_CALLER_WORKFLOW = """\
name: Call Reusable
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  call-ext:
    uses: org/repo/.github/workflows/ci.yml@b4ffde65f46336ab88eb53be808477a3936bae11
"""

LOCAL_DEP_WORKFLOW = """\
name: Local Dep
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  local-call:
    uses: ./.github/workflows/reusable.yml
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: ./.github/actions/custom-setup
      - run: echo "ok"
"""


@pytest.mark.parametrize(
    ("operator_id", "workflow_yaml"),
    [
        ("I1", PR_WORKFLOW),
        ("I2", DISPATCH_WORKFLOW),
        ("I3", PR_WORKFLOW),
        ("P1", PR_WORKFLOW),
        ("P2", PR_WORKFLOW),
        ("P3", PR_WORKFLOW),
        ("U1", PR_WORKFLOW),
        ("U2", PR_WORKFLOW),
        ("U3", PR_WORKFLOW),
        ("T1", PR_WORKFLOW),
        ("T2", ISSUE_COMMENT_WORKFLOW),
        ("S1", PR_WORKFLOW),
        ("S2", REUSABLE_CALLER_WORKFLOW),
        ("S3", PR_WORKFLOW),
    ],
)
def test_all_14_operators_generate_valid_mutant_and_twin(
    operator_id: str, workflow_yaml: str
) -> None:
    targets = discover_targets(workflow_yaml, operator_id)
    assert targets, f"No targets discovered for {operator_id}"

    artifact = generate_mutation(
        workflow_yaml=workflow_yaml,
        operator_id=operator_id,
        target_path=targets[0].target_path,
    )
    report = validate_mutation_artifact(artifact)
    assert report.valid is True, f"{operator_id} failed validation: {report.reasons}"
    assert report.review_status == "pending"
    assert artifact.mutant_hash != artifact.twin_hash
    assert artifact.mutant_hash != artifact.hardened_hash


def test_operator_registry_has_all_14_operators() -> None:
    expected = {
        "I1", "I2", "I3",
        "P1", "P2", "P3",
        "U1", "U2", "U3",
        "T1", "T2",
        "S1", "S2", "S3",
    }
    assert set(OPERATORS.keys()) == expected


def test_mutation_generation_is_deterministic() -> None:
    targets = discover_targets(PR_WORKFLOW, "I1")
    a1 = generate_mutation(PR_WORKFLOW, "I1", targets[0].target_path)
    a2 = generate_mutation(PR_WORKFLOW, "I1", targets[0].target_path)
    assert a1.hardened_hash == a2.hardened_hash
    assert a1.mutant_hash == a2.mutant_hash
    assert a1.twin_hash == a2.twin_hash
    assert a1.mutant_yaml == a2.mutant_yaml
    assert a1.twin_yaml == a2.twin_yaml


def test_matrix_context_is_excluded_from_injection_predicate() -> None:
    matrix_wf = """\
name: Matrix
on: [pull_request]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo "${{ matrix.os }}"
"""
    hit, _ = evaluate_semantic_predicate(matrix_wf, "I1", "jobs.test.steps[0]")
    assert hit is False


def test_safe_yaml_rejects_python_tags_and_alias_bombs() -> None:
    _, tag_res = parse_safe_yaml("a: !!python/object/apply:os.system ['echo hi']\n")
    assert tag_res.passed is False
    assert tag_res.reason == "yaml_parse_error"

    aliases = "base: &a [1]\n" + "\n".join(f"k{i}: *a" for i in range(70))
    _, bomb_res = parse_safe_yaml(aliases)
    assert bomb_res.passed is False
    assert bomb_res.reason == "yaml_alias_limit_exceeded"


def test_bundle_path_normalization_and_hash_determinism() -> None:
    assert normalize_bundle_path("./.github/workflows/ci.yml") == ".github/workflows/ci.yml"
    with pytest.raises(BundlePathError):
        normalize_bundle_path("../secret.yml")
    with pytest.raises(BundlePathError):
        normalize_bundle_path("/etc/passwd")

    h1 = compute_bundle_hash({"b.yml": b"2", "./a.yml": b"1"})
    h2 = compute_bundle_hash({"a.yml": b"1", "b.yml": b"2"})
    assert h1 == h2


def test_unresolved_local_dependency_flags_needs_review() -> None:
    dep_missing = inspect_local_dependencies(
        ".github/workflows/ci.yml", LOCAL_DEP_WORKFLOW, bundle_files={}
    )
    assert dep_missing.eligible is False
    assert dep_missing.reason is not None
    assert "ineligible_unresolved_dependency" in dep_missing.reason
    assert "./.github/workflows/reusable.yml" in dep_missing.reason
    assert "./.github/actions/custom-setup" in dep_missing.reason

    dep_present = inspect_local_dependencies(
        ".github/workflows/ci.yml",
        LOCAL_DEP_WORKFLOW,
        bundle_files={
            ".github/workflows/reusable.yml": b"on: workflow_call\n",
            ".github/actions/custom-setup/action.yml": b"name: setup\n",
        },
    )
    assert dep_present.eligible is True

    targets = discover_targets(LOCAL_DEP_WORKFLOW, "I1")
    # LOCAL_DEP_WORKFLOW uses `push`, so use P1 for a valid target with unresolved local deps
    p1_targets = discover_targets(LOCAL_DEP_WORKFLOW, "P1")
    assert not targets
    artifact = generate_mutation(LOCAL_DEP_WORKFLOW, "P1", p1_targets[0].target_path, bundle_files={})
    report = validate_mutation_artifact(artifact)
    assert report.valid is False
    assert report.review_status == "needs_review"
    assert any("ineligible_unresolved_dependency" in r for r in report.reasons)


def test_u1_uses_comment_tag_and_preserves_original_sha_in_twin() -> None:
    wf = """\
name: Pin
on: [pull_request]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11 # v4.1.1
"""
    targets = discover_targets(wf, "U1")
    artifact = generate_mutation(wf, "U1", targets[0].target_path)
    assert "actions/checkout@v4.1.1" in artifact.mutant_yaml
    assert "actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11" in artifact.twin_yaml
