"""Scanner-specific JSON parsers and finding normalisation (§6.8, §12)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from gamut.runs.evidence import redact_secrets
from gamut.scanners.models import NormalisedFinding
from gamut.scanners.registry import load_rule_mappings


def _redact_obj(val: Any) -> Any:
    if isinstance(val, str):
        return redact_secrets(val)
    if isinstance(val, dict):
        return {k: _redact_obj(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_redact_obj(v) for v in val]
    return val

_SCORECARD_LOC_RE = re.compile(r":\s*([^\s:]+\.ya?ml):(\d+)\s*$")


def _norm_path(raw_path: str | None) -> str:
    if not raw_path:
        return "<unknown>"
    p = raw_path.strip()
    if p.startswith("/work/"):
        p = p[len("/work/") :]
    elif p.startswith("./"):
        p = p[2:]
    return p or "<unknown>"


def _norm_lines(start: Any, end: Any = None) -> tuple[int | None, int | None]:
    if not isinstance(start, int) or isinstance(start, bool) or start < 1:
        return None, None
    if isinstance(end, int) and not isinstance(end, bool) and end >= start:
        return start, end
    return start, start


def _map_rule(
    scanner_name: str,
    rule_id: str,
    message: str,
    mappings_dir: Path | None = None,
) -> str | None:
    if scanner_name == "scorecard" and rule_id == "Dangerous-Workflow":
        low = message.lower()
        if "script injection with untrusted input" in low:
            return "injection"
        if "untrusted code checkout" in low:
            return "privileged_triggers"
        return None
    mapping = load_rule_mappings(scanner_name, mappings_dir)
    return mapping.get(rule_id)


def _normalise_zizmor(
    data: list[Any], raw_ref: str, mappings_dir: Path | None
) -> list[NormalisedFinding]:
    out: list[NormalisedFinding] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("ident") or "")
        if not rule_id:
            continue
        msg = str(item.get("desc") or "")
        det = item.get("determinations") or {}
        severity = str(det.get("severity")) if det.get("severity") else None
        locs = item.get("locations") or []
        loc0 = locs[0] if locs and isinstance(locs[0], dict) else {}
        sym = loc0.get("symbolic") or {}
        key_local = ((sym.get("key") or {}).get("Local") or {})
        fpath = _norm_path(key_local.get("verbatim_path"))
        conc_loc = ((loc0.get("concrete") or {}).get("location") or {})
        sp = conc_loc.get("start_point") or {}
        ep = conc_loc.get("end_point") or {}
        raw_s = sp.get("row") + 1 if isinstance(sp.get("row"), int) else None
        raw_e = ep.get("row") + 1 if isinstance(ep.get("row"), int) else None
        ls, le = _norm_lines(raw_s, raw_e)
        out.append(
            NormalisedFinding(
                scanner="zizmor",
                rule_id=rule_id,
                message=msg,
                severity=severity,
                file=fpath,
                line_start=ls,
                line_end=le,
                mapped_class=_map_rule("zizmor", rule_id, msg, mappings_dir),
                raw_ref=raw_ref,
                raw_json=item,
            )
        )
    return out


def _normalise_poutine(
    data: dict[str, Any], raw_ref: str, mappings_dir: Path | None
) -> list[NormalisedFinding]:
    out: list[NormalisedFinding] = []
    for item in data.get("findings") or []:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("rule_id") or "")
        if not rule_id:
            continue
        meta = item.get("meta") or {}
        msg = str(meta.get("details") or rule_id)
        ls, le = _norm_lines(meta.get("line"))
        out.append(
            NormalisedFinding(
                scanner="poutine",
                rule_id=rule_id,
                message=msg,
                severity=None,
                file=_norm_path(meta.get("path")),
                line_start=ls,
                line_end=le,
                mapped_class=_map_rule("poutine", rule_id, msg, mappings_dir),
                raw_ref=raw_ref,
                raw_json=item,
            )
        )
    return out


def _normalise_line_list(
    scanner_name: str, data: list[Any], raw_ref: str, mappings_dir: Path | None
) -> list[NormalisedFinding]:
    """Normalise actionlint and octoscan list outputs."""
    out: list[NormalisedFinding] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("kind") or "")
        if not rule_id:
            continue
        msg = str(item.get("message") or "")
        ls, le = _norm_lines(item.get("line"))
        out.append(
            NormalisedFinding(
                scanner=scanner_name,
                rule_id=rule_id,
                message=msg,
                severity=None,
                file=_norm_path(item.get("filepath")),
                line_start=ls,
                line_end=le,
                mapped_class=_map_rule(scanner_name, rule_id, msg, mappings_dir),
                raw_ref=raw_ref,
                raw_json=item,
            )
        )
    return out


def _normalise_semgrep(
    data: dict[str, Any], raw_ref: str, mappings_dir: Path | None
) -> list[NormalisedFinding]:
    out: list[NormalisedFinding] = []
    for item in data.get("results") or []:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("check_id") or "")
        if not rule_id:
            continue
        extra = item.get("extra") or {}
        msg = str(extra.get("message") or "")
        sev = str(extra.get("severity")) if extra.get("severity") else None
        ls, le = _norm_lines(
            (item.get("start") or {}).get("line"),
            (item.get("end") or {}).get("line"),
        )
        out.append(
            NormalisedFinding(
                scanner="semgrep",
                rule_id=rule_id,
                message=msg,
                severity=sev,
                file=_norm_path(item.get("path")),
                line_start=ls,
                line_end=le,
                mapped_class=_map_rule("semgrep", rule_id, msg, mappings_dir),
                raw_ref=raw_ref,
                raw_json=item,
            )
        )
    return out


def _normalise_scharf(
    data: dict[str, Any], raw_ref: str, mappings_dir: Path | None
) -> list[NormalisedFinding]:
    out: list[NormalisedFinding] = []
    for item in data.get("findings") or []:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("rule_id") or "")
        if not rule_id:
            continue
        ref = item.get("reference") or {}
        msg = str(ref.get("description") or item.get("description") or rule_id)
        sev = str(item.get("severity")) if item.get("severity") else None
        ls, le = _norm_lines(ref.get("line"))
        fpath = _norm_path(item.get("file") or ref.get("file"))
        out.append(
            NormalisedFinding(
                scanner="scharf",
                rule_id=rule_id,
                message=msg,
                severity=sev,
                file=fpath,
                line_start=ls,
                line_end=le,
                mapped_class=_map_rule("scharf", rule_id, msg, mappings_dir),
                raw_ref=raw_ref,
                raw_json=item,
            )
        )
    return out


def _normalise_gitleaks(
    data: list[Any], raw_ref: str, mappings_dir: Path | None
) -> list[NormalisedFinding]:
    out: list[NormalisedFinding] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("RuleID") or "")
        if not rule_id:
            continue
        msg = str(item.get("Description") or rule_id)
        ls, le = _norm_lines(item.get("StartLine"), item.get("EndLine"))
        out.append(
            NormalisedFinding(
                scanner="gitleaks",
                rule_id=rule_id,
                message=msg,
                severity=None,
                file=_norm_path(item.get("File")),
                line_start=ls,
                line_end=le,
                mapped_class=_map_rule("gitleaks", rule_id, msg, mappings_dir),
                raw_ref=raw_ref,
                raw_json=item,
            )
        )
    return out


def _normalise_scorecard(
    data: dict[str, Any], raw_ref: str, mappings_dir: Path | None
) -> list[NormalisedFinding]:
    out: list[NormalisedFinding] = []
    for chk in data.get("checks") or []:
        if not isinstance(chk, dict):
            continue
        rule_id = str(chk.get("name") or "")
        if not rule_id:
            continue
        for detail in chk.get("details") or []:
            if not isinstance(detail, str) or not detail.startswith("Warn:"):
                continue
            loc_match = _SCORECARD_LOC_RE.search(detail)
            fpath = _norm_path(loc_match.group(1)) if loc_match else "<repo>"
            ls, le = _norm_lines(int(loc_match.group(2))) if loc_match else (None, None)
            out.append(
                NormalisedFinding(
                    scanner="scorecard",
                    rule_id=rule_id,
                    message=detail,
                    severity=None,
                    file=fpath,
                    line_start=ls,
                    line_end=le,
                    mapped_class=_map_rule("scorecard", rule_id, detail, mappings_dir),
                    raw_ref=raw_ref,
                    raw_json={"check": rule_id, "detail": detail, "score": chk.get("score")},
                )
            )
    return out


def normalise_scanner_output(
    *,
    scanner_name: str,
    machine_output: str | None,
    raw_ref: str,
    mappings_dir: Path | None = None,
) -> list[NormalisedFinding]:
    """Parse native scanner JSON into common NormalisedFinding records (§6.8)."""
    if not machine_output or not machine_output.strip():
        return []
    try:
        parsed = json.loads(machine_output)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON output from {scanner_name}: {exc}") from exc

    out_findings: list[NormalisedFinding]
    if scanner_name == "zizmor" and isinstance(parsed, list):
        out_findings = _normalise_zizmor(parsed, raw_ref, mappings_dir)
    elif scanner_name == "poutine" and isinstance(parsed, dict):
        out_findings = _normalise_poutine(parsed, raw_ref, mappings_dir)
    elif scanner_name in ("actionlint", "octoscan") and isinstance(parsed, list):
        out_findings = _normalise_line_list(scanner_name, parsed, raw_ref, mappings_dir)
    elif scanner_name == "semgrep" and isinstance(parsed, dict):
        out_findings = _normalise_semgrep(parsed, raw_ref, mappings_dir)
    elif scanner_name == "scharf" and isinstance(parsed, dict):
        out_findings = _normalise_scharf(parsed, raw_ref, mappings_dir)
    elif scanner_name == "gitleaks" and isinstance(parsed, list):
        out_findings = _normalise_gitleaks(parsed, raw_ref, mappings_dir)
    elif scanner_name == "scorecard" and isinstance(parsed, dict):
        out_findings = _normalise_scorecard(parsed, raw_ref, mappings_dir)
    else:
        raise ValueError(f"Unexpected JSON root type for {scanner_name}: {type(parsed).__name__}")

    return [
        NormalisedFinding(
            scanner=nf.scanner,
            rule_id=nf.rule_id,
            message=redact_secrets(nf.message),
            severity=nf.severity,
            file=nf.file,
            line_start=nf.line_start,
            line_end=nf.line_end,
            mapped_class=nf.mapped_class,
            raw_ref=nf.raw_ref,
            raw_json=_redact_obj(nf.raw_json),
        )
        for nf in out_findings
    ]
