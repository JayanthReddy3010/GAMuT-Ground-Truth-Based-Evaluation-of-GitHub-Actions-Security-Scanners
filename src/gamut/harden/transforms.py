"""Conservative, class-specific deterministic hardening transforms (§6.3)."""

from __future__ import annotations

import io
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

from gamut.mutate.contexts import (
    ATTACKER_CONTEXTS,
    DISPATCH_INPUT_PREFIXES,
    EXPR_RE,
    SYNTHETIC_TOKEN_RE,
)
from gamut.mutate.registry import TargetCandidate, get_operator


def _rt_yaml() -> YAML:
    y = YAML(typ="rt")
    y.preserve_quotes = True
    y.width = 4096
    return y


def _dump_rt(y: YAML, doc: Any) -> str:
    buf = io.StringIO()
    y.dump(doc, buf)
    return buf.getvalue()


def _least_privilege_map() -> CommentedMap:
    m = CommentedMap()
    m["contents"] = "read"
    return m


def harden_workflow(
    workflow_yaml: str, operator_id: str, target: TargetCandidate
) -> str:
    """Return a hardened base clean for operator's class at the target region."""
    op = get_operator(operator_id)
    y = _rt_yaml()
    doc = y.load(workflow_yaml)
    if not isinstance(doc, dict):
        raise ValueError("Workflow root must be a YAML mapping")

    cls = op.weakness_class
    meta = target.metadata
    jobs = doc.get("jobs") or {}

    if cls == "excessive_permissions":
        if op.operator_id == "P1":
            doc["permissions"] = _least_privilege_map()
        else:
            job = jobs[meta["job_id"]]
            job["permissions"] = _least_privilege_map()
    elif cls == "injection":
        step = jobs[meta["job_id"]]["steps"][meta["step_index"]]
        run_val = step.get("run", "")
        for expr in EXPR_RE.findall(run_val):
            if any(ctx in expr for ctx in ATTACKER_CONTEXTS) or any(
                p in expr for p in DISPATCH_INPUT_PREFIXES
            ):
                raise ValueError(
                    f"Target {target.target_path} already contains untrusted expression: {expr}"
                )
    elif cls == "unpinned_dependencies":
        # Precondition already verified 40-hex SHA or @sha256: digest on original.
        pass
    elif cls == "privileged_triggers":
        step = jobs[meta["job_id"]]["steps"][meta["step_index"]]
        with_block = step.get("with")
        if isinstance(with_block, dict) and "ref" in with_block:
            del with_block["ref"]
            if not with_block:
                del step["with"]
    elif cls == "secrets_exposure":
        if op.operator_id == "S2":
            job = jobs[meta["job_id"]]
            if job.get("secrets") == "inherit":
                sc = CommentedMap()
                sc["GAMUT_TOKEN"] = "${{ secrets.GAMUT_TOKEN }}"
                job["secrets"] = sc
        else:
            job = jobs[meta["job_id"]]
            step = job["steps"][meta["step_index"]]
            for env_map in (doc.get("env"), job.get("env"), step.get("env")):
                if isinstance(env_map, dict):
                    for k, v in list(env_map.items()):
                        if isinstance(v, str) and SYNTHETIC_TOKEN_RE.search(v):
                            env_map[k] = "${{ secrets.GAMUT_TOKEN }}"

    return _dump_rt(y, doc)
