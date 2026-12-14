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


def _trigger_names(doc: dict[str, Any]) -> set[str]:
    on_block = doc.get("on")
    if isinstance(on_block, str):
        return {on_block}
    if isinstance(on_block, list):
        return {str(k) for k in on_block}
    if isinstance(on_block, dict):
        return {str(k) for k in on_block.keys()}
    return set()


def _is_context_valid_for_triggers(expr: str, triggers: set[str]) -> bool:
    """Verify attacker-controlled event context is populated by the workflow's triggers."""
    if "github.event.pull_request." in expr or "github.head_ref" in expr:
        return "pull_request" in triggers or "pull_request_target" in triggers
    if "github.event.comment." in expr:
        return "issue_comment" in triggers or "pull_request_review_comment" in triggers
    if "github.event.issue." in expr:
        return "issues" in triggers or "issue_comment" in triggers
    if "github.event.review." in expr:
        return "pull_request_review" in triggers
    if "github.event.review_comment." in expr:
        return "pull_request_review_comment" in triggers
    if "github.event.discussion." in expr:
        return "discussion" in triggers or "discussion_comment" in triggers
    return False


def _declared_dispatch_inputs(doc: dict[str, Any]) -> set[str]:
    on_block = doc.get("on")
    if not isinstance(on_block, dict):
        return set()
    wd = on_block.get("workflow_dispatch")
    if not isinstance(wd, dict):
        return set()
    inputs = wd.get("inputs")
    if not isinstance(inputs, dict):
        return set()
    return {str(k) for k in inputs.keys() if isinstance(k, str) and k}


def _is_dispatch_input_declared(expr: str, declared: set[str]) -> bool:
    for prefix in DISPATCH_INPUT_PREFIXES:
        if expr.startswith(prefix):
            name = expr[len(prefix) :].split(".", 1)[0].strip()
            return name in declared
    return False


def _has_unsafe_github_env_write(step: dict[str, Any], run_text: str) -> bool:
    """Return True if untrusted env var is written to GITHUB_ENV/OUTPUT without newline strip."""
    if "GITHUB_ENV" not in run_text and "GITHUB_OUTPUT" not in run_text:
        return False
    env = step.get("env")
    if not isinstance(env, dict):
        return False
    untrusted_vars = [
        str(k)
        for k, v in env.items()
        if isinstance(v, str)
        and any(_is_attacker_expr(e) or _is_dispatch_expr(e) for e in _expr_tokens(v))
    ]
    if not untrusted_vars:
        return False
    has_newline_strip = "tr " in run_text and ("\\n" in run_text or "\\r" in run_text)
    has_heredoc = "<<" in run_text
    for var in untrusted_vars:
        if f"${var}" in run_text or f"${{{var}}}" in run_text:
            if not (has_newline_strip and has_heredoc):
                return True
    return False


def _eval_injection(operator_id: str, doc: dict[str, Any], target_path: str) -> tuple[bool, str]:
    step = _resolve_step(doc, target_path)
    if step is None or not isinstance(step.get("run"), str):
        return False, "target_step_run_missing"
    run_text = step["run"]
    exprs = _expr_tokens(run_text)
    triggers = _trigger_names(doc)
    if operator_id == "I1":
        valid_attacker = [
            e for e in exprs if _is_attacker_expr(e) and _is_context_valid_for_triggers(e, triggers)
        ]
        hit = bool(valid_attacker)
        return hit, "attacker_context_in_run" if hit else "no_valid_attacker_context_in_run"
    if operator_id == "I2":
        declared = _declared_dispatch_inputs(doc)
        valid_dispatch = [
            e for e in exprs if _is_dispatch_expr(e) and _is_dispatch_input_declared(e, declared)
        ]
        hit = bool(valid_dispatch)
        return hit, "dispatch_input_in_run" if hit else "no_valid_dispatch_input_in_run"
    # I3: untrusted context written directly to GITHUB_ENV/OUTPUT, or unsanitized env var write
    writes_env = "GITHUB_ENV" in run_text or "GITHUB_OUTPUT" in run_text
    has_valid_untrusted = any(
        (_is_attacker_expr(e) and _is_context_valid_for_triggers(e, triggers))
        or (_is_dispatch_expr(e) and _is_dispatch_input_declared(e, _declared_dispatch_inputs(doc)))
        for e in exprs
    )
    if writes_env and has_valid_untrusted:
        return True, "untrusted_write_to_github_env"
    if _has_unsafe_github_env_write(step, run_text):
        return True, "unsanitized_github_env_write"
    return False, "no_untrusted_github_env_write"


def _effective_job_permissions(doc: dict[str, Any], job: dict[str, Any]) -> Any:
    """Return effective job permissions after merging workflow and job levels (§6.4.3)."""
    job_perms = job.get("permissions")
    if job_perms is not None:
        return job_perms
    return doc.get("permissions")


def _eval_permissions(operator_id: str, doc: dict[str, Any], target_path: str) -> tuple[bool, str]:
    if operator_id == "P1":
        perms = doc.get("permissions")
        hit = perms == "write-all"
        return hit, "workflow_write_all" if hit else "workflow_not_write_all"
    job = _resolve_job(doc, target_path)
    if job is None:
        return False, "target_job_missing"
    perms = _effective_job_permissions(doc, job)
    if perms == "write-all":
        return True, "effective_permissions_write_all"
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
    sink_re = re.compile(r"\b(?:echo|printf)\b|GITHUB_ENV|GITHUB_OUTPUT")
    heredoc_start_re = re.compile(
        r"<<-?\s*['\"]?([A-Za-z0-9_]+)['\"]?.*(?:GITHUB_ENV|GITHUB_OUTPUT)"
    )
    in_heredoc_delim: str | None = None
    hit = False
    for raw_line in run_text.splitlines():
        stripped = raw_line.strip()
        if in_heredoc_delim is not None:
            if stripped == in_heredoc_delim:
                in_heredoc_delim = None
                continue
            if any(e.startswith("secrets.") for e in _expr_tokens(raw_line)):
                hit = True
                break
            continue
        if not stripped or stripped.startswith("#"):
            continue
        hd = heredoc_start_re.search(raw_line)
        if hd:
            in_heredoc_delim = hd.group(1)
        if sink_re.search(raw_line) and any(
            e.startswith("secrets.") for e in _expr_tokens(raw_line)
        ):
            hit = True
            break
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
