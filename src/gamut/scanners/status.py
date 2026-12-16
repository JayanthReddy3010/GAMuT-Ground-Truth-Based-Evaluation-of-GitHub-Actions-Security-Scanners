"""Scanner-specific execution status classification (§6.7) grounded in Phase 1 probes."""

from __future__ import annotations

import json
from typing import Any


def _parse_json_safe(text: str) -> tuple[Any, bool]:
    stripped = text.strip()
    if not stripped:
        return None, False
    try:
        return json.loads(stripped), True
    except json.JSONDecodeError:
        return None, False


def classify_scanner_status(
    *,
    scanner_name: str,
    exit_code: int | None,
    stdout: str,
    stderr: str,
    timed_out: bool = False,
    infra_error: str | None = None,
    skipped_reason: str | None = None,
    unsupported_reason: str | None = None,
) -> tuple[str, str | None, str | None]:
    """Return (status, machine_output_json_str, error_reason) using Phase 1 probe rules."""
    if skipped_reason is not None:
        return "skipped", None, skipped_reason
    if unsupported_reason is not None:
        return "unsupported", None, unsupported_reason
    if timed_out:
        return "timed_out", None, infra_error or "timeout"
    if infra_error is not None or exit_code is None:
        return "failed", None, infra_error or "execution_failed"

    parsed, ok = _parse_json_safe(stdout)

    if scanner_name == "zizmor":
        if exit_code in (0, 10, 11, 12, 13, 14) and ok and isinstance(parsed, list):
            st = "completed_with_findings" if len(parsed) > 0 else "completed_zero_findings"
            return st, stdout.strip(), None
        return "failed", None, stderr.strip() or f"zizmor_exit_{exit_code}"

    if scanner_name == "poutine":
        if (
            exit_code == 0
            and ok
            and isinstance(parsed, dict)
            and isinstance(parsed.get("findings"), list)
        ):
            st = (
                "completed_with_findings"
                if len(parsed["findings"]) > 0
                else "completed_zero_findings"
            )
            return st, stdout.strip(), None
        return "failed", None, stderr.strip() or f"poutine_exit_{exit_code}"

    if scanner_name == "actionlint":
        if exit_code in (0, 1) and ok and isinstance(parsed, list):
            st = "completed_with_findings" if len(parsed) > 0 else "completed_zero_findings"
            return st, stdout.strip(), None
        return "failed", None, stderr.strip() or f"actionlint_exit_{exit_code}"

    if scanner_name == "semgrep":
        if (
            exit_code in (0, 1)
            and ok
            and isinstance(parsed, dict)
            and isinstance(parsed.get("results"), list)
        ):
            st = (
                "completed_with_findings"
                if len(parsed["results"]) > 0
                else "completed_zero_findings"
            )
            return st, stdout.strip(), None
        return "failed", None, stderr.strip() or f"semgrep_exit_{exit_code}"

    if scanner_name == "scharf":
        if ok and isinstance(parsed, dict):
            if parsed.get("status") == "incomplete" or parsed.get("complete") is False:
                return "incomplete", stdout.strip(), "scharf_incomplete_output"
            if isinstance(parsed.get("findings"), list) and exit_code == 0:
                st = (
                    "completed_with_findings"
                    if len(parsed["findings"]) > 0
                    else "completed_zero_findings"
                )
                return st, stdout.strip(), None
        if "not a git repository" in stderr.lower():
            return "unsupported", None, "scharf_requires_git_repo"
        return "failed", None, stderr.strip() or f"scharf_exit_{exit_code}"

    if scanner_name == "gitleaks":
        if exit_code in (0, 1) and ok and isinstance(parsed, list):
            st = "completed_with_findings" if len(parsed) > 0 else "completed_zero_findings"
            return st, stdout.strip(), None
        return "failed", None, stderr.strip() or f"gitleaks_exit_{exit_code}"

    if scanner_name == "scorecard":
        if (
            exit_code == 0
            and ok
            and isinstance(parsed, dict)
            and isinstance(parsed.get("checks"), list)
        ):
            has_warn = any(
                isinstance(c, dict)
                and any(
                    isinstance(d, str) and d.startswith("Warn:")
                    for d in (c.get("details") or [])
                )
                for c in parsed["checks"]
            )
            st = "completed_with_findings" if has_warn else "completed_zero_findings"
            return st, stdout.strip(), None
        return "failed", None, stderr.strip() or f"scorecard_exit_{exit_code}"

    if scanner_name == "octoscan":
        if exit_code in (0, 2) and ok and isinstance(parsed, list):
            st = "completed_with_findings" if len(parsed) > 0 else "completed_zero_findings"
            return st, stdout.strip(), None
        return "failed", None, stderr.strip() or f"octoscan_exit_{exit_code}"

    return "failed", None, f"unknown_scanner:{scanner_name}"
