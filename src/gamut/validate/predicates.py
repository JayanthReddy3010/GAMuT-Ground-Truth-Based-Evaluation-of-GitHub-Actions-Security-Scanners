"""Per-class semantic predicates (§6.4) for independent mutant/twin verification."""

from __future__ import annotations

import re
from typing import Any

from gamut.mutate.contexts import (
    ATTACKER_CONTEXTS,
    DISPATCH_INPUT_PREFIXES,
    EXPR_RE,
    IMAGE_DIGEST_RE,
    SHA40_RE,
    SYNTHETIC_TOKEN_RE,
)
from gamut.validate.schema import parse_safe_yaml

_STEP_PATH_RE = re.compile(r"^jobs\.([^.\[]+)\.steps\[(\d+)\](?:\..+)?$")
_JOB_PATH_RE = re.compile(r"^jobs\.([^.\[]+)(?:\..+)?$")


def _resolve_job(doc: dict[str, Any], target_path: str) -> dict[str, Any] | None:
    match = _JOB_PATH_RE.match(target_path)
    if not match:
        return None
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict):
        return None
    job = jobs.get(match.group(1))
    return job if isinstance(job, dict) else None


def _resolve_step(doc: dict[str, Any], target_path: str) -> dict[str, Any] | None:
    match = _STEP_PATH_RE.match(target_path)
    if not match:
        return None
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict):
        return None
    job = jobs.get(match.group(1))
    if not isinstance(job, dict):
        return None
    steps = job.get("steps")
    if not isinstance(steps, list):
        return None
    idx = int(match.group(2))
    if idx < 0 or idx >= len(steps):
        return None
    step = steps[idx]
    return step if isinstance(step, dict) else None


def _expr_tokens(text: str) -> list[str]:
    return [m.group(1).strip() for m in EXPR_RE.finditer(text)]


def _is_attacker_expr(expr: str) -> bool:
    if expr.startswith("matrix."):
        return False
    return any(expr == ctx or expr.startswith(f"{ctx}.") for ctx in ATTACKER_CONTEXTS)


def _is_dispatch_expr(expr: str) -> bool:
    if expr.startswith("matrix."):
        return False
    return any(expr.startswith(prefix) for prefix in DISPATCH_INPUT_PREFIXES)


def _has_trigger(doc: dict[str, Any], trigger_name: str) -> bool:
    on_block = doc.get("on")
    if isinstance(on_block, str):
        return on_block == trigger_name
    if isinstance(on_block, list):
        return trigger_name in on_block
    if isinstance(on_block, dict):
        return trigger_name in on_block
    return False


def _is_checkout_step(step: dict[str, Any]) -> bool:
    uses = step.get("uses")
    return isinstance(uses, str) and "actions/checkout@" in uses


def _eval_injection(operator_id: str, doc: dict[str, Any], target_path: str) -> tuple[bool, str]:
    step = _resolve_step(doc, target_path)
    if step is None or not isinstance(step.get("run"), str):
        return False, "target_step_run_missing"
    run_text = step["run"]
    exprs = _expr_tokens(run_text)
    if operator_id == "I1":
        hit = any(_is_attacker_expr(e) for e in exprs)
        return hit, "attacker_context_in_run" if hit else "no_attacker_context_in_run"
    if operator_id == "I2":
        hit = any(_is_dispatch_expr(e) for e in exprs)
        return hit, "dispatch_input_in_run" if hit else "no_dispatch_input_in_run"
    # I3: untrusted context written to GITHUB_ENV or GITHUB_OUTPUT
    writes_env = "GITHUB_ENV" in run_text or "GITHUB_OUTPUT" in run_text
    has_untrusted = any(_is_attacker_expr(e) or _is_dispatch_expr(e) for e in exprs)
    hit = writes_env and has_untrusted
    return hit, "untrusted_write_to_github_env" if hit else "no_untrusted_github_env_write"


def _eval_permissions(operator_id: str, doc: dict[str, Any], target_path: str) -> tuple[bool, str]:
    if operator_id == "P1":
        perms = doc.get("permissions")
        hit = perms == "write-all"
        return hit, "workflow_write_all" if hit else "workflow_not_write_all"
    job = _resolve_job(doc, target_path)
    if job is None:
        return False, "target_job_missing"
    perms = job.get("permissions")
    if not isinstance(perms, dict):
        return False, "job_permissions_not_mapping"
    if operator_id == "P2":
        hit = perms.get("contents") == "write"
        return hit, "job_contents_write" if hit else "job_contents_not_write"
    hit = perms.get("id-token") == "write" or perms.get("packages") == "write"
    return hit, "job_high_risk_scope_write" if hit else "job_no_high_risk_scope_write"


def _eval_unpinned(operator_id: str, doc: dict[str, Any], target_path: str) -> tuple[bool, str]:
    if operator_id == "U3":
        job = _resolve_job(doc, target_path)
        if job is None:
            return False, "target_job_missing"
        container = job.get("container")
        image = container.get("image") if isinstance(container, dict) else container
        if not isinstance(image, str):
            return False, "container_image_missing"
        hit = image.endswith(":latest") or not bool(IMAGE_DIGEST_RE.search(image))
        return hit, "container_unpinned" if hit else "container_sha256_pinned"

    step = _resolve_step(doc, target_path)
    if step is None or not isinstance(step.get("uses"), str):
        return False, "target_step_uses_missing"
    uses = step["uses"]
    if "@" not in uses:
        return True, "uses_missing_ref"
    ref = uses.rsplit("@", 1)[1].strip()
    if operator_id == "U2":
        hit = ref in ("main", "master")
        return hit, "floating_branch_ref" if hit else "not_floating_branch_ref"
    hit = not bool(SHA40_RE.match(ref)) and ref not in ("main", "master")
    return hit, "mutable_tag_ref" if hit else "pinned_sha_or_branch"


def _eval_triggers(operator_id: str, doc: dict[str, Any], target_path: str) -> tuple[bool, str]:
    job = _resolve_job(doc, target_path)
    if job is None:
        return False, "target_job_missing"
    steps = job.get("steps") or []
    if not isinstance(steps, list):
        return False, "job_steps_missing"

    if operator_id == "T1":
        if not _has_trigger(doc, "pull_request_target"):
            return False, "pull_request_target_absent"
        for step in steps:
            if isinstance(step, dict) and _is_checkout_step(step):
                with_block = step.get("with")
                if isinstance(with_block, dict):
                    ref = str(with_block.get("ref", ""))
                    if "github.event.pull_request.head" in ref:
                        return True, "pull_request_target_pr_head_checkout"
        return False, "no_pr_head_checkout"

    if not _has_trigger(doc, "issue_comment"):
        return False, "issue_comment_absent"
    for step in steps:
        if isinstance(step, dict) and _is_checkout_step(step):
            with_block = step.get("with")
            if isinstance(with_block, dict):
                ref = str(with_block.get("ref", ""))
                if "refs/pull/" in ref or "pull_request" in ref:
                    return True, "issue_comment_pr_checkout"
    return False, "no_issue_comment_pr_checkout"


def _eval_secrets(operator_id: str, doc: dict[str, Any], target_path: str) -> tuple[bool, str]:
    if operator_id == "S1":
        step = _resolve_step(doc, target_path)
        env = step.get("env") if step is not None else None
        if not isinstance(env, dict):
            job = _resolve_job(doc, target_path)
            env = job.get("env") if job is not None else None
        if not isinstance(env, dict):
            return False, "env_mapping_missing"
        for val in env.values():
            if isinstance(val, str) and SYNTHETIC_TOKEN_RE.search(val):
                return True, "hardcoded_synthetic_token"
        return False, "no_hardcoded_synthetic_token"

    if operator_id == "S2":
        job = _resolve_job(doc, target_path)
        if job is None:
            return False, "target_job_missing"
        uses = job.get("uses")
        is_external = isinstance(uses, str) and not uses.startswith("./")
        hit = is_external and job.get("secrets") == "inherit"
        return hit, "external_reusable_secrets_inherit" if hit else "secrets_not_inherited"

    step = _resolve_step(doc, target_path)
    if step is None or not isinstance(step.get("run"), str):
        return False, "target_step_run_missing"
    run_text = step["run"]
    has_secret_expr = any(e.startswith("secrets.") for e in _expr_tokens(run_text))
    exposes = "echo " in run_text or "GITHUB_ENV" in run_text or "GITHUB_OUTPUT" in run_text
    hit = has_secret_expr and exposes
    return hit, "secret_exposed_in_run" if hit else "no_secret_exposure_in_run"


def evaluate_semantic_predicate(
    workflow_yaml: str,
    operator_id: str,
    target_path: str,
) -> tuple[bool, str]:
    """Evaluate the §6.4 semantic predicate for operator_id on workflow_yaml."""
    doc, parse_res = parse_safe_yaml(workflow_yaml)
    if not parse_res.passed or doc is None:
        return False, parse_res.reason

    prefix = operator_id[0] if operator_id else ""
    if prefix == "I":
        return _eval_injection(operator_id, doc, target_path)
    if prefix == "P":
        return _eval_permissions(operator_id, doc, target_path)
    if prefix == "U":
        return _eval_unpinned(operator_id, doc, target_path)
    if prefix == "T":
        return _eval_triggers(operator_id, doc, target_path)
    if prefix == "S":
        return _eval_secrets(operator_id, doc, target_path)
    return False, f"unknown_operator:{operator_id}"
