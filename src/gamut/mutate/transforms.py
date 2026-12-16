"""Mutant and safe-twin YAML round-trip transforms for all §6.2 operators."""

from __future__ import annotations

import io
import re
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

from gamut.mutate.contexts import SYNTHETIC_GITHUB_TOKEN
from gamut.mutate.registry import TargetCandidate

TAG_COMMENT_RE = re.compile(r"#\s*(v\d+(?:\.\d+)*)")


def _rt_yaml() -> YAML:
    y = YAML(typ="rt")
    y.preserve_quotes = True
    y.width = 4096
    return y


def _dump_rt(y: YAML, doc: Any) -> str:
    buf = io.StringIO()
    y.dump(doc, buf)
    return buf.getvalue()


def _ensure_env(step: CommentedMap) -> CommentedMap:
    if not isinstance(step.get("env"), dict):
        step["env"] = CommentedMap()
    return step["env"]


def build_mutant_and_twin(
    hardened_yaml: str, operator_id: str, target: TargetCandidate
) -> tuple[str, str, str, str]:
    """Return (mutant_yaml, twin_yaml, original_value, mutated_value)."""
    y = _rt_yaml()
    m_doc = y.load(hardened_yaml)
    t_doc = y.load(hardened_yaml)
    meta = target.metadata

    if operator_id == "I1":
        m_step = m_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        t_step = t_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        orig_run = str(m_step["run"])
        event_ctx = meta.get("event_context", "github.event.pull_request.title")
        env_var = meta.get("env_var", "PR_TITLE")
        mut_run = f'{orig_run.rstrip()}\necho "Input: ${{{{ {event_ctx} }}}}"'
        twin_run = f'{orig_run.rstrip()}\necho "Input: ${env_var}"'
        m_step["run"] = mut_run
        _ensure_env(t_step)[env_var] = f"${{{{ {event_ctx} }}}}"
        t_step["run"] = twin_run
        return _dump_rt(y, m_doc), _dump_rt(y, t_doc), orig_run, mut_run

    if operator_id == "I2":
        m_step = m_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        t_step = t_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        orig_run = str(m_step["run"])
        dispatch_input = meta.get("dispatch_input")
        if not dispatch_input:
            raise ValueError(
                "I2 requires a declared workflow_dispatch string input in target metadata"
            )
        mut_run = (
            f"{orig_run.rstrip()}\n"
            f'echo "Input: ${{{{ github.event.inputs.{dispatch_input} }}}}"'
        )
        twin_run = f'{orig_run.rstrip()}\necho "Input: $DISPATCH_TARGET"'
        m_step["run"] = mut_run
        _ensure_env(t_step)["DISPATCH_TARGET"] = f"${{{{ github.event.inputs.{dispatch_input} }}}}"
        t_step["run"] = twin_run
        return _dump_rt(y, m_doc), _dump_rt(y, t_doc), orig_run, mut_run

    if operator_id == "I3":
        m_step = m_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        t_step = t_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        orig_run = str(m_step["run"])
        event_ctx = meta.get("event_context", "github.event.pull_request.title")
        env_var = meta.get("env_var", "PR_TITLE")
        mut_run = (
            f"{orig_run.rstrip()}\n"
            f'echo "VAL=${{{{ {event_ctx} }}}}" >> "$GITHUB_ENV"'
        )
        # Strip CR/LF before writing with a dedicated heredoc delimiter so attacker-controlled
        # newlines or delimiter strings cannot inject extra environment variables into GITHUB_ENV.
        twin_run = (
            f"{orig_run.rstrip()}\n"
            f'SAFE_VAL="$(printf \'%s\' "${env_var}" | tr \'\\r\\n\' \'  \')"\n'
            f"{{\n"
            f'  echo "VAL<<EOF_GAMUT_SAFE_VALUE"\n'
            f"  printf '%s\\n' \"$SAFE_VAL\"\n"
            f'  echo "EOF_GAMUT_SAFE_VALUE"\n'
            f'}} >> "$GITHUB_ENV"'
        )
        m_step["run"] = mut_run
        _ensure_env(t_step)[env_var] = f"${{{{ {event_ctx} }}}}"
        t_step["run"] = twin_run
        return _dump_rt(y, m_doc), _dump_rt(y, t_doc), orig_run, mut_run

    if operator_id == "P1":
        orig_val = str(m_doc.get("permissions", ""))
        m_doc["permissions"] = "write-all"
        p_safe = CommentedMap({"contents": "read"})
        t_doc["permissions"] = p_safe
        return _dump_rt(y, m_doc), _dump_rt(y, t_doc), orig_val, "write-all"

    if operator_id == "P2":
        m_job = m_doc["jobs"][meta["job_id"]]
        t_job = t_doc["jobs"][meta["job_id"]]
        orig_val = str(m_job.get("permissions", ""))
        m_job["permissions"] = CommentedMap({"contents": "write"})
        t_job["permissions"] = CommentedMap({"contents": "read"})
        return _dump_rt(y, m_doc), _dump_rt(y, t_doc), orig_val, "contents: write"

    if operator_id == "P3":
        m_job = m_doc["jobs"][meta["job_id"]]
        t_job = t_doc["jobs"][meta["job_id"]]
        orig_val = str(m_job.get("permissions", ""))
        m_job["permissions"] = CommentedMap(
            {"contents": "read", "id-token": "write", "packages": "write"}
        )
        t_job["permissions"] = CommentedMap({"contents": "read"})
        return _dump_rt(y, m_doc), _dump_rt(y, t_doc), orig_val, "id-token: write, packages: write"

    if operator_id in ("U1", "U2"):
        m_step = m_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        t_step = t_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        orig_uses = str(m_step["uses"])
        action_name, _ = orig_uses.rsplit("@", 1)
        if operator_id == "U2":
            new_ref = "main"
        else:
            comment_tokens = getattr(getattr(m_step, "ca", None), "items", {}).get("uses")
            comment_str = (
                " ".join(str(tok.value) for tok in comment_tokens if tok is not None)
                if comment_tokens
                else ""
            )
            tag_match = TAG_COMMENT_RE.search(comment_str)
            new_ref = tag_match.group(1) if tag_match else "v4"
        mut_uses = f"{action_name}@{new_ref}"
        m_step["uses"] = mut_uses
        t_step["uses"] = orig_uses
        return _dump_rt(y, m_doc), _dump_rt(y, t_doc), orig_uses, mut_uses

    if operator_id == "U3":
        m_job = m_doc["jobs"][meta["job_id"]]
        t_job = t_doc["jobs"][meta["job_id"]]
        c_val = m_job["container"]
        if isinstance(c_val, dict):
            orig_img = str(c_val["image"])
            repo_part = orig_img.split("@sha256:", 1)[0].split(":", 1)[0]
            mut_img = f"{repo_part}:latest"
            m_job["container"]["image"] = mut_img
            t_job["container"]["image"] = orig_img
        else:
            orig_img = str(c_val)
            repo_part = orig_img.split("@sha256:", 1)[0].split(":", 1)[0]
            mut_img = f"{repo_part}:latest"
            m_job["container"] = mut_img
            t_job["container"] = orig_img
        return _dump_rt(y, m_doc), _dump_rt(y, t_doc), orig_img, mut_img

    if operator_id == "T1":
        on_key = "on" if "on" in m_doc else True
        on_val = m_doc[on_key]
        if isinstance(on_val, dict) and "pull_request" in on_val:
            pr_cfg = on_val.pop("pull_request")
            on_val["pull_request_target"] = pr_cfg
        elif isinstance(on_val, list) and "pull_request" in on_val:
            on_val[on_val.index("pull_request")] = "pull_request_target"
        elif on_val == "pull_request":
            m_doc[on_key] = "pull_request_target"
        m_step = m_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        if not isinstance(m_step.get("with"), dict):
            m_step["with"] = CommentedMap()
        m_step["with"]["ref"] = "${{ github.event.pull_request.head.sha }}"
        return (
            _dump_rt(y, m_doc),
            _dump_rt(y, t_doc),
            "pull_request",
            "pull_request_target + PR head checkout",
        )

    if operator_id == "T2":
        m_step = m_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        if not isinstance(m_step.get("with"), dict):
            m_step["with"] = CommentedMap()
        m_step["with"]["ref"] = "refs/pull/${{ github.event.issue.number }}/merge"
        return (
            _dump_rt(y, m_doc),
            _dump_rt(y, t_doc),
            "issue_comment",
            "issue_comment + PR code checkout",
        )

    if operator_id == "S1":
        m_step = m_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        t_step = t_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        _ensure_env(m_step)["GAMUT_TOKEN"] = SYNTHETIC_GITHUB_TOKEN
        _ensure_env(t_step)["GAMUT_TOKEN"] = "${{ secrets.GAMUT_TOKEN }}"
        return (
            _dump_rt(y, m_doc),
            _dump_rt(y, t_doc),
            "${{ secrets.GAMUT_TOKEN }}",
            "[SYNTHETIC_GITHUB_TOKEN]",
        )

    if operator_id == "S2":
        m_job = m_doc["jobs"][meta["job_id"]]
        t_job = t_doc["jobs"][meta["job_id"]]
        orig_sec = str(m_job.get("secrets", ""))
        m_job["secrets"] = "inherit"
        t_job["secrets"] = CommentedMap({"GAMUT_TOKEN": "${{ secrets.GAMUT_TOKEN }}"})
        return _dump_rt(y, m_doc), _dump_rt(y, t_doc), orig_sec, "secrets: inherit"

    if operator_id == "S3":
        m_step = m_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        t_step = t_doc["jobs"][meta["job_id"]]["steps"][meta["step_index"]]
        orig_run = str(m_step["run"])
        mut_run = f'{orig_run.rstrip()}\necho "${{{{ secrets.GAMUT_TOKEN }}}}"'
        m_step["run"] = mut_run
        t_step["run"] = orig_run
        return _dump_rt(y, m_doc), _dump_rt(y, t_doc), orig_run, mut_run

    raise KeyError(f"Unsupported operator_id: {operator_id}")
