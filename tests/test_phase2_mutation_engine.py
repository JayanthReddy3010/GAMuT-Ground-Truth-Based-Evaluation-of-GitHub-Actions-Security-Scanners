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


def test_effective_job_permissions_merges_workflow_write_all() -> None:
    wf = """\
name: Perms
on: [push]
permissions: write-all
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: echo ok
"""
    hit, reason = evaluate_semantic_predicate(wf, "P2", "jobs.build.permissions")
    assert hit is True
    assert reason == "effective_permissions_write_all"


def test_changed_line_span_handles_single_multi_adjacent_noop_and_boundary() -> None:
    from gamut.mutate.engine import _changed_line_span, unified_diff_text

    # 1. Single-hunk: tight span (no 3-line diff context padding)
    a1 = "\n".join(f"line {i}" for i in range(1, 21)) + "\n"
    b1 = "\n".join(
        "MUTATED" if i == 10 else f"line {i}" for i in range(1, 21)
    ) + "\n"
    assert _changed_line_span(unified_diff_text(a1, b1, "h", "m"), 1, 20) == (10, 10)

    # 2. Two-hunk (e.g., T1 changing `on:` at line 2 and step at lines 35-36)
    a2 = "\n".join(f"line {i}" for i in range(1, 45)) + "\n"
    b2 = "\n".join(
        "on: pull_request_target"
        if i == 2
        else ("ref: head" if i in (35, 36) else f"line {i}")
        for i in range(1, 45)
    ) + "\n"
    assert _changed_line_span(unified_diff_text(a2, b2, "h", "m"), 34, 38) == (35, 36)

    # 3. Three-hunk: selects primary target hunk instead of spanning 2..42
    b3 = "\n".join(
        "hunk1"
        if i == 2
        else ("hunk2" if i == 20 else ("hunk3" if i == 42 else f"line {i}"))
        for i in range(1, 45)
    ) + "\n"
    assert _changed_line_span(unified_diff_text(a2, b3, "h", "m"), 19, 22) == (20, 20)

    # 4. Adjacent hunks both overlapping fallback target range merge tightly
    b_adj = "\n".join(
        "chg1" if i == 10 else ("chg2" if i == 19 else f"line {i}")
        for i in range(1, 30)
    ) + "\n"
    assert _changed_line_span(unified_diff_text(a2[: len(b_adj)], b_adj, "h", "m"), 9, 21) == (
        10,
        19,
    )

    # 5. No-op diff falls back to target span
    assert _changed_line_span("", 7, 11) == (7, 11)

    # 6. Pure deletion at boundary (line 1 deleted) clamps to >= 1
    diff_del = unified_diff_text("line 1\nline 2\nline 3\n", "line 2\nline 3\n", "h", "m")
    assert _changed_line_span(diff_del, 1, 2) == (1, 1)


def test_def06_harden_and_mutate_edge_cases() -> None:
    import pytest

    from gamut.harden.transforms import harden_workflow
    from gamut.mutate.contexts import SYNTHETIC_GITHUB_TOKEN

    # 1. I2 hardening rejects pre-existing dispatch input expression
    wf_i2 = """\
name: Dispatch
on:
  workflow_dispatch:
    inputs:
      env_name:
        type: string
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - run: echo "${{ inputs.env_name }}"
"""
    i2_targets = discover_targets(wf_i2, "I2")
    assert len(i2_targets) == 1
    with pytest.raises(ValueError, match="already contains untrusted expression"):
        harden_workflow(wf_i2, "I2", i2_targets[0])

    # 2. S1 hardening scrubs synthetic token in job.env
    wf_s1 = f"""\
name: Secrets
on: [push]
jobs:
  build:
    runs-on: ubuntu-latest
    env:
      GH_TOKEN: {SYNTHETIC_GITHUB_TOKEN}
    steps:
      - run: echo ok
"""
    s1_targets = discover_targets(wf_s1, "S1")
    assert len(s1_targets) == 1
    hardened_s1 = harden_workflow(wf_s1, "S1", s1_targets[0])
    assert SYNTHETIC_GITHUB_TOKEN not in hardened_s1
    assert "${{ secrets.GAMUT_TOKEN }}" in hardened_s1

    # 3. T1 with list `on:` and existing `with:` keys preserves `fetch-depth: 0`
    wf_t1 = """\
name: ListTrigger
on: [pull_request, push]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11
        with:
          fetch-depth: 0
"""
    t1_targets = discover_targets(wf_t1, "T1")
    assert len(t1_targets) == 1
    art_t1 = generate_mutation(wf_t1, "T1", t1_targets[0].target_path)
    assert "pull_request_target" in art_t1.mutant_yaml
    assert "fetch-depth: 0" in art_t1.mutant_yaml
    assert "github.event.pull_request.head.sha" in art_t1.mutant_yaml

    # 4. U3 with dict `container:` mutates image to :latest and preserves container.env
    wf_u3 = """\
name: DictContainer
on: [push]
jobs:
  build:
    runs-on: ubuntu-latest
    container:
      image: node:20@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
      env:
        NODE_ENV: test
    steps:
      - run: node -v
"""
    u3_targets = discover_targets(wf_u3, "U3")
    assert len(u3_targets) == 1
    art_u3 = generate_mutation(wf_u3, "U3", u3_targets[0].target_path)
    assert "node:latest" in art_u3.mutant_yaml
    assert "NODE_ENV: test" in art_u3.mutant_yaml
    assert "NODE_ENV: test" in art_u3.twin_yaml


def test_def07_s3_same_line_heredoc_and_context_trigger_validation() -> None:
    from gamut.validate.predicates import _is_context_valid_for_triggers

    # Unrelated / unknown context fails closed
    assert _is_context_valid_for_triggers("github.event.unknown.field", {"push"}) is False
    assert (
        _is_context_valid_for_triggers("github.event.pull_request.title", {"pull_request"})
        is True
    )
    assert _is_context_valid_for_triggers("github.event.pull_request.title", {"push"}) is False

    # S3 negative: unrelated echo + secret in comment or separate assignment does NOT trigger
    wf_neg = """\
name: S3Neg
on: [push]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: |
          echo "starting"
          # ${{ secrets.GAMUT_TOKEN }}
          curl -H "Authorization: Bearer ${{ secrets.GAMUT_TOKEN }}" https://example.com
"""
    hit, _ = evaluate_semantic_predicate(wf_neg, "S3", "jobs.build.steps[0]")
    assert hit is False

    # S3 positive: echo on same line
    wf_pos = """\
name: S3Pos
on: [push]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: |
          echo "${{ secrets.GAMUT_TOKEN }}"
"""
    hit_pos, _ = evaluate_semantic_predicate(wf_pos, "S3", "jobs.build.steps[0]")
    assert hit_pos is True

    # S3 positive: heredoc into GITHUB_ENV
    wf_heredoc = """\
name: S3Heredoc
on: [push]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: |
          cat <<EOF >> "$GITHUB_ENV"
          TOKEN=${{ secrets.GAMUT_TOKEN }}
          EOF
"""
    hit_hd, _ = evaluate_semantic_predicate(wf_heredoc, "S3", "jobs.build.steps[0]")
    assert hit_hd is True
