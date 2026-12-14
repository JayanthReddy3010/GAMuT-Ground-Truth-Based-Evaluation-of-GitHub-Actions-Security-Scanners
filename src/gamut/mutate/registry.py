"""Operator registry and target discovery (§6.2, §7)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from ruamel.yaml import YAML

from gamut.mutate.contexts import IMAGE_DIGEST_RE, SHA40_RE

WEAKNESS_CLASSES = frozenset(
    {
        "injection",
        "excessive_permissions",
        "unpinned_dependencies",
        "privileged_triggers",
        "secrets_exposure",
    }
)


@dataclass(frozen=True)
class OperatorSpec:
    """Metadata and status for a registered §6.2 mutation operator."""

    operator_id: str
    weakness_class: str
    name: str
    description: str
    twin_description: str
    status: str = "implemented"  # implemented | verified | needs_review | deferred


@dataclass(frozen=True)
class TargetCandidate:
    """An eligible mutation target discovered inside a workflow."""

    target_path: str
    region: str
    summary: str
    line_start: int
    line_end: int
    metadata: dict[str, Any]


OPERATORS: dict[str, OperatorSpec] = {
    "I1": OperatorSpec(
        "I1", "injection", "PR/Issue context interpolation in run:",
        "Interpolate attacker-controlled PR/issue context directly into a run: script.",
        "Pass the value via an env: variable and quote \"$VAR\".",
    ),
    "I2": OperatorSpec(
        "I2", "injection", "workflow_dispatch input interpolation in run:",
        "Interpolate a workflow_dispatch input directly into a run: script.",
        "Pass the input via an env: variable and quote \"$VAR\".",
    ),
    "I3": OperatorSpec(
        "I3", "injection", "Untrusted value written to GITHUB_ENV/GITHUB_OUTPUT",
        "Write an attacker-controlled context directly to GITHUB_ENV or GITHUB_OUTPUT.",
        "Pass via env: and safely quote or avoid writing untrusted values.",
    ),
    "P1": OperatorSpec(
        "P1", "excessive_permissions", "Workflow-level permissions: write-all",
        "Set top-level permissions to write-all.",
        "Set least-privilege permissions: {contents: read}.",
    ),
    "P2": OperatorSpec(
        "P2", "excessive_permissions", "Job-level contents: write where read suffices",
        "Set job-level permissions to contents: write.",
        "Set job-level permissions to contents: read.",
    ),
    "P3": OperatorSpec(
        "P3", "excessive_permissions", "Unneeded high-risk scopes (id-token/packages write)",
        "Add id-token: write and packages: write to job permissions.",
        "Restrict job permissions to contents: read.",
    ),
    "U1": OperatorSpec(
        "U1", "unpinned_dependencies", "Replace 40-hex SHA pin with mutable tag",
        "Replace an immutable 40-hex commit SHA pin with a mutable tag.",
        "Restore the original 40-hex commit SHA pin.",
    ),
    "U2": OperatorSpec(
        "U2", "unpinned_dependencies", "Floating @main/@master reference",
        "Replace an immutable 40-hex commit SHA pin with @main.",
        "Restore the original 40-hex commit SHA pin.",
    ),
    "U3": OperatorSpec(
        "U3", "unpinned_dependencies", "Mutable container image :latest tag",
        "Replace a @sha256: pinned container image with :latest.",
        "Restore the pinned @sha256: image digest.",
    ),
    "T1": OperatorSpec(
        "T1", "privileged_triggers", "pull_request_target with PR-head checkout",
        "Change pull_request to pull_request_target with checkout of PR head SHA.",
        "Use unprivileged pull_request trigger without PR-head checkout.",
    ),
    "T2": OperatorSpec(
        "T2", "privileged_triggers", "issue_comment with PR-code checkout",
        "Use issue_comment trigger with checkout of PR merge ref.",
        "Remove PR-code checkout from issue_comment job.",
    ),
    "S1": OperatorSpec(
        "S1", "secrets_exposure", "Hardcoded synthetic token literal",
        "Insert a hardcoded synthetic GitHub PAT token in step/job env.",
        "Pass the credential via ${{ secrets.GAMUT_TOKEN }}.",
    ),
    "S2": OperatorSpec(
        "S2", "secrets_exposure", "secrets: inherit to external reusable workflow",
        "Pass secrets: inherit to an external reusable workflow call.",
        "Pass explicit scoped secret GAMUT_TOKEN: ${{ secrets.GAMUT_TOKEN }}.",
    ),
    "S3": OperatorSpec(
        "S3", "secrets_exposure", "Secret echoed or written to GITHUB_ENV",
        "Echo ${{ secrets.GAMUT_TOKEN }} in a run: step.",
        "Pass secret safely without echoing or writing to GITHUB_ENV.",
    ),
}


def get_operator(operator_id: str) -> OperatorSpec:
    """Return an OperatorSpec or raise KeyError if unknown."""
    if operator_id not in OPERATORS:
        raise KeyError(f"Unknown operator_id: {operator_id}")
    return OPERATORS[operator_id]


def _triggers(doc: dict[str, Any]) -> Any:
    return doc.get("on") if "on" in doc else doc.get(True)


def _line_of(node: Any, fallback: int = 1) -> int:
    lc = getattr(node, "lc", None)
    return (lc.line + 1) if lc is not None else fallback


def _select_dispatch_input(on_block: Any) -> str | None:
    """Return the first declared string-compatible workflow_dispatch input name, if any."""
    if not isinstance(on_block, dict):
        return None
    wd = on_block.get("workflow_dispatch")
    if not isinstance(wd, dict):
        return None
    inputs = wd.get("inputs")
    if not isinstance(inputs, dict):
        return None
    for name, spec in inputs.items():
        if not isinstance(name, str) or not name:
            continue
        if spec is None or not isinstance(spec, dict):
            return name
        in_type = spec.get("type")
        if in_type is None or str(in_type) in ("string", "choice"):
            return name
    return None


def _select_event_context(on_block: Any) -> tuple[str, str] | None:
    """Return (attacker_context, env_var) valid for the workflow's triggers."""
    if isinstance(on_block, dict):
        keys = set(on_block.keys())
    elif isinstance(on_block, list):
        keys = set(str(k) for k in on_block)
    elif isinstance(on_block, str):
        keys = {on_block}
    else:
        return None

    if "pull_request" in keys or "pull_request_target" in keys:
        return "github.event.pull_request.title", "PR_TITLE"
    if "issue_comment" in keys:
        return "github.event.comment.body", "COMMENT_BODY"
    if "issues" in keys:
        return "github.event.issue.title", "ISSUE_TITLE"
    return None


def _ends_with_terminating_exit(run_script: str) -> bool:
    """Return True if the last non-empty, non-comment line is an unconditional exit/return."""
    for raw_line in reversed(run_script.splitlines()):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        return bool(re.match(r"^(?:exit|return)(?:\s|;|$)", stripped))
    return False


def discover_targets(workflow_yaml: str, operator_id: str) -> list[TargetCandidate]:
    """Discover eligible targets for operator_id in a workflow YAML."""
    op = get_operator(operator_id)
    rt = YAML(typ="rt")
    doc = rt.load(workflow_yaml)
    if not isinstance(doc, dict):
        return []

    jobs = doc.get("jobs") or {}
    if not isinstance(jobs, dict):
        return []
    on_block = _triggers(doc)
    targets: list[TargetCandidate] = []

    if op.operator_id == "P1":
        line = _line_of(doc)
        targets.append(
            TargetCandidate(
                "permissions", "permissions", "Workflow-level permissions", line, line, {}
            )
        )
        return targets

    for job_id, job in jobs.items():
        if not isinstance(job, dict):
            continue
        j_line = _line_of(job)
        if op.operator_id == "P2":
            # Exclude external/local reusable-workflow caller jobs (§25.3: callee is not inspected).
            if not isinstance(job.get("uses"), str):
                targets.append(
                    TargetCandidate(
                        f"jobs.{job_id}.permissions",
                        f"jobs.{job_id}.permissions",
                        f"Job {job_id} permissions",
                        j_line,
                        j_line,
                        {"job_id": job_id},
                    )
                )
        elif op.operator_id == "P3":
            targets.append(
                TargetCandidate(
                    f"jobs.{job_id}.permissions",
                    f"jobs.{job_id}.permissions",
                    f"Job {job_id} permissions",
                    j_line,
                    j_line,
                    {"job_id": job_id},
                )
            )
        elif (
            op.operator_id == "S2"
            and isinstance(job.get("uses"), str)
            and not job["uses"].startswith("./")
        ):
            targets.append(
                TargetCandidate(
                    f"jobs.{job_id}",
                    f"jobs.{job_id}.secrets",
                    f"External reusable workflow job {job_id}",
                    j_line,
                    j_line,
                    {"job_id": job_id},
                )
            )
        elif op.operator_id == "U3":
            container = job.get("container")
            container_img = (
                container
                if isinstance(container, str)
                else (container.get("image") if isinstance(container, dict) else None)
            )
            if isinstance(container_img, str) and IMAGE_DIGEST_RE.search(container_img):
                targets.append(
                    TargetCandidate(
                        f"jobs.{job_id}.container",
                        f"jobs.{job_id}.container",
                        f"Pinned container in {job_id}",
                        j_line,
                        j_line,
                        {"job_id": job_id},
                    )
                )

        steps = job.get("steps") or []
        if not isinstance(steps, list):
            continue
        for idx, step in enumerate(steps):
            if not isinstance(step, dict):
                continue
            s_line = _line_of(step, j_line)
            meta = {"job_id": job_id, "step_index": idx}
            if op.operator_id in ("I1", "I3") and isinstance(step.get("run"), str):
                ev = _select_event_context(on_block)
                if ev is not None:
                    event_ctx, env_var = ev
                    targets.append(
                        TargetCandidate(
                            f"jobs.{job_id}.steps[{idx}]",
                            f"jobs.{job_id}.steps[{idx}].run",
                            f"run: step {idx} in {job_id}",
                            s_line,
                            s_line,
                            {**meta, "event_context": event_ctx, "env_var": env_var},
                        )
                    )
            elif op.operator_id == "I2" and isinstance(step.get("run"), str):
                dispatch_input = _select_dispatch_input(on_block)
                if dispatch_input is not None:
                    targets.append(
                        TargetCandidate(
                            f"jobs.{job_id}.steps[{idx}]",
                            f"jobs.{job_id}.steps[{idx}].run",
                            f"dispatch run: step {idx} in {job_id}",
                            s_line,
                            s_line,
                            {**meta, "dispatch_input": dispatch_input},
                        )
                    )
            elif (
                op.operator_id in ("U1", "U2")
                and isinstance(step.get("uses"), str)
                and "@" in step["uses"]
            ):
                _, ref = step["uses"].rsplit("@", 1)
                if SHA40_RE.match(ref):
                    targets.append(
                        TargetCandidate(
                            f"jobs.{job_id}.steps[{idx}]",
                            f"jobs.{job_id}.steps[{idx}].uses",
                            f"SHA-pinned action {step['uses']}",
                            s_line,
                            s_line,
                            meta,
                        )
                    )
            elif (
                op.operator_id in ("T1", "T2")
                and isinstance(step.get("uses"), str)
                and "actions/checkout" in step["uses"]
            ):
                has_pr = (
                    (isinstance(on_block, dict) and "pull_request" in on_block)
                    or (isinstance(on_block, list) and "pull_request" in on_block)
                    or on_block == "pull_request"
                )
                has_ic = (
                    (isinstance(on_block, dict) and "issue_comment" in on_block)
                    or (isinstance(on_block, list) and "issue_comment" in on_block)
                    or on_block == "issue_comment"
                )
                if (op.operator_id == "T1" and has_pr) or (op.operator_id == "T2" and has_ic):
                    targets.append(
                        TargetCandidate(
                            f"jobs.{job_id}.steps[{idx}]",
                            f"on / jobs.{job_id}.steps[{idx}]",
                            f"Checkout step {idx} in {job_id}",
                            s_line,
                            s_line,
                            meta,
                        )
                    )
            elif op.operator_id == "S1" and isinstance(step.get("run"), str):
                targets.append(
                    TargetCandidate(
                        f"jobs.{job_id}.steps[{idx}]",
                        f"jobs.{job_id}.steps[{idx}].env",
                        f"Step {idx} in {job_id}",
                        s_line,
                        s_line,
                        meta,
                    )
                )
            elif op.operator_id == "S3" and isinstance(step.get("run"), str):
                if not _ends_with_terminating_exit(step["run"]):
                    targets.append(
                        TargetCandidate(
                            f"jobs.{job_id}.steps[{idx}]",
                            f"jobs.{job_id}.steps[{idx}].env",
                            f"Step {idx} in {job_id}",
                            s_line,
                            s_line,
                            meta,
                        )
                    )
    return targets
