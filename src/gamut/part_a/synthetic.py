"""Hand-written synthetic base workflows covering §6.1 archetypes and operator gaps."""

from __future__ import annotations

from dataclasses import dataclass

# Real public 40-hex commit SHAs for common actions (no floating tags in synthetic bases)
CHECKOUT_SHA = "b4ffde65f46336ab88eb53be808477a3936bae11"
SETUP_PYTHON_SHA = "82c7e631bb3cdc910f68e0081d67478d79c6982d"
SETUP_NODE_SHA = "60edb5dd545a775178f52524783378180af0d1f8"
DOCKER_BUILDX_SHA = "f95dbdac13993b71378202c324f275c6332f5e6f"
UPLOAD_ARTIFACT_SHA = "65462800fd760344b1a7b4382951275a0abb4808"
EXTERNAL_REUSABLE_SHA = "a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2"
ALPINE_DIGEST = "sha256:6457d53fb065d6f250e1504b9bc42d5b6c65941d57532c072d929dd0628977d0"
NODE_DIGEST = "sha256:98f8c7a8d4e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7"


@dataclass(frozen=True)
class SyntheticWorkflowSpec:
    """Definition of one hand-written synthetic base workflow."""

    slug: str
    archetype: str
    workflow_path: str
    yaml_content: str


SYNTHETIC_WORKFLOWS: tuple[SyntheticWorkflowSpec, ...] = (
    SyntheticWorkflowSpec(
        slug="syn_pr_simple_ci",
        archetype="simple_ci",
        workflow_path=".github/workflows/syn_pr_simple_ci.yml",
        yaml_content=f"""name: Synthetic PR Simple CI
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - uses: actions/setup-python@{SETUP_PYTHON_SHA}
        with:
          python-version: "3.12"
      - name: Run unit tests
        run: echo "Running pytest"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_pr_matrix_build",
        archetype="matrix_build",
        workflow_path=".github/workflows/syn_pr_matrix_build.yml",
        yaml_content=f"""name: Synthetic Matrix Build
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        node: ["18", "20"]
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - uses: actions/setup-node@{SETUP_NODE_SHA}
        with:
          node-version: ${{{{ matrix.node }}}}
      - name: Build package
        run: echo "Building node ${{{{ matrix.node }}}}"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_issue_comment_triage",
        archetype="issue_comment_automation",
        workflow_path=".github/workflows/syn_issue_comment_triage.yml",
        yaml_content=f"""name: Synthetic Issue Comment Triage
on:
  issue_comment:
    types: [created]
permissions:
  issues: read
  contents: read
jobs:
  triage:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Inspect comment
        run: echo "Triaging issue comment"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_issue_comment_labeler",
        archetype="pr_comment_labeler",
        workflow_path=".github/workflows/syn_issue_comment_labeler.yml",
        yaml_content=f"""name: Synthetic Issue Comment Labeler
on:
  issue_comment:
    types: [created, edited]
permissions:
  contents: read
jobs:
  label:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Apply triage label
        run: echo "Evaluating labels"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_issue_comment_docs",
        archetype="issue_comment_automation",
        workflow_path=".github/workflows/syn_issue_comment_docs.yml",
        yaml_content=f"""name: Synthetic Issue Comment Docs Preview
on:
  issue_comment:
    types: [created]
permissions:
  contents: read
jobs:
  docs-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Check docs links
        run: echo "Checking documentation links"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_issue_comment_bench",
        archetype="issue_comment_automation",
        workflow_path=".github/workflows/syn_issue_comment_bench.yml",
        yaml_content=f"""name: Synthetic Issue Comment Benchmark
on:
  issue_comment:
    types: [created]
permissions:
  contents: read
jobs:
  bench:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Print benchmark note
        run: echo "Benchmark trigger received"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_docker_container_ci",
        archetype="docker_build_push",
        workflow_path=".github/workflows/syn_docker_container_ci.yml",
        yaml_content=f"""name: Synthetic Docker Container CI
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  verify-image:
    runs-on: ubuntu-latest
    container: alpine@{ALPINE_DIGEST}
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Verify container environment
        run: echo "Container smoke check"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_docker_node_container",
        archetype="docker_build_push",
        workflow_path=".github/workflows/syn_docker_node_container.yml",
        yaml_content=f"""name: Synthetic Docker Node Container
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  lint-in-container:
    runs-on: ubuntu-latest
    container: node@{NODE_DIGEST}
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - uses: docker/setup-buildx-action@{DOCKER_BUILDX_SHA}
      - name: Check buildx
        run: echo "Checking buildx"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_docker_push_release",
        archetype="docker_build_push",
        workflow_path=".github/workflows/syn_docker_push_release.yml",
        yaml_content=f"""name: Synthetic Docker Push Release
on:
  workflow_dispatch:
    inputs:
      image_tag:
        description: Tag to validate
        required: true
        type: string
permissions:
  contents: read
jobs:
  package:
    runs-on: ubuntu-latest
    container: alpine@{ALPINE_DIGEST}
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Validate release tag
        run: echo "Preparing container build"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_reusable_caller_deploy",
        archetype="reusable_workflow",
        workflow_path=".github/workflows/syn_reusable_caller_deploy.yml",
        yaml_content=f"""name: Synthetic Reusable Caller Deploy
on:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  call-deploy:
    uses: example-org/shared-workflows/.github/workflows/deploy.yml@{EXTERNAL_REUSABLE_SHA}
    secrets:
      GAMUT_TOKEN: ${{{{ secrets.GAMUT_TOKEN }}}}
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_reusable_caller_release",
        archetype="release_publish",
        workflow_path=".github/workflows/syn_reusable_caller_release.yml",
        yaml_content=f"""name: Synthetic Reusable Caller Release
on:
  workflow_dispatch:
    inputs:
      release_channel:
        description: Release channel
        required: true
        type: string
permissions:
  contents: read
jobs:
  call-release:
    uses: example-org/release-pipelines/.github/workflows/publish.yml@{EXTERNAL_REUSABLE_SHA}
    secrets:
      GAMUT_TOKEN: ${{{{ secrets.GAMUT_TOKEN }}}}
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_cloud_deploy",
        archetype="cloud_deploy",
        workflow_path=".github/workflows/syn_cloud_deploy.yml",
        yaml_content=f"""name: Synthetic Cloud Deploy
on:
  workflow_dispatch:
    inputs:
      environment_name:
        description: Target environment
        required: true
        type: string
permissions:
  contents: read
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Dry-run deploy
        run: echo "Validating deployment manifest"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_scheduled_cron",
        archetype="scheduled_cron",
        workflow_path=".github/workflows/syn_scheduled_cron.yml",
        yaml_content=f"""name: Synthetic Scheduled Cron Audit
on:
  schedule:
    - cron: "0 3 * * 1"
permissions:
  contents: read
jobs:
  nightly-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - uses: actions/setup-python@{SETUP_PYTHON_SHA}
        with:
          python-version: "3.12"
      - name: Run scheduled audit
        run: echo "Scheduled check complete"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_multi_job_artifacts",
        archetype="multi_job_artifacts",
        workflow_path=".github/workflows/syn_multi_job_artifacts.yml",
        yaml_content=f"""name: Synthetic Multi-Job Artifacts
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Build artifact
        run: echo "artifact-data" > report.txt
      - uses: actions/upload-artifact@{UPLOAD_ARTIFACT_SHA}
        with:
          name: build-report
          path: report.txt
  verify:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Verify build output
        run: echo "Verification complete"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_pr_comment_bot",
        archetype="pr_comment_labeler",
        workflow_path=".github/workflows/syn_pr_comment_bot.yml",
        yaml_content=f"""name: Synthetic PR Comment Bot
on:
  pull_request:
    types: [opened, synchronize]
permissions:
  contents: read
jobs:
  comment:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Format PR summary
        run: echo "Prepared PR summary"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_release_publish_tag",
        archetype="release_publish",
        workflow_path=".github/workflows/syn_release_publish_tag.yml",
        yaml_content=f"""name: Synthetic Release Publish
on:
  push:
    tags: ["v*"]
permissions:
  contents: read
jobs:
  publish:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - uses: actions/setup-node@{SETUP_NODE_SHA}
        with:
          node-version: "20"
      - name: Dry-run package publish
        run: echo "Validating package tarball"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_pr_lint_check",
        archetype="simple_ci",
        workflow_path=".github/workflows/syn_pr_lint_check.yml",
        yaml_content=f"""name: Synthetic PR Lint Check
on:
  pull_request:
    types: [opened, synchronize]
permissions:
  contents: read
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Run linter
        run: echo "Running lint checks"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_pr_security_audit",
        archetype="security_code_quality",
        workflow_path=".github/workflows/syn_pr_security_audit.yml",
        yaml_content=f"""name: Synthetic PR Security Audit
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  audit:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Check dependencies
        run: echo "Auditing dependencies"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_issue_comment_assign",
        archetype="issue_comment_automation",
        workflow_path=".github/workflows/syn_issue_comment_assign.yml",
        yaml_content=f"""name: Synthetic Issue Comment Assign
on:
  issue_comment:
    types: [created]
permissions:
  contents: read
jobs:
  assign:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Assign reviewer
        run: echo "Processing assignment command"
""",
    ),
    SyntheticWorkflowSpec(
        slug="syn_pr_docs_verify",
        archetype="simple_ci",
        workflow_path=".github/workflows/syn_pr_docs_verify.yml",
        yaml_content=f"""name: Synthetic PR Docs Verify
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  docs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@{CHECKOUT_SHA}
      - name: Verify markdown
        run: echo "Verifying markdown docs"
""",
    ),
)
