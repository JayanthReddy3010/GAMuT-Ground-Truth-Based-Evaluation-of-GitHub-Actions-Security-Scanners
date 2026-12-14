"""Safe YAML parsing and offline GitHub Actions workflow JSON Schema validation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft7Validator, FormatChecker, validators
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

MAX_WORKFLOW_BYTES = 512 * 1024
MAX_ALIAS_TOKENS = 64
MAX_YAML_DEPTH = 64
_ALIAS_OR_ANCHOR_RE = re.compile(r"(?:^|[\s\[{,])([&*][A-Za-z0-9_-]+)")
_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SCHEMA_PATH = _REPO_ROOT / "data" / "schemas" / "github-workflow.json"


@dataclass(frozen=True)
class SchemaCheckResult:
    """Result of safe YAML parsing or JSON Schema validation."""

    passed: bool
    reason: str
    errors: tuple[str, ...] = ()


class _YamlSafetyError(ValueError):
    """Raised when parsed YAML contains cyclic aliases or excessive nesting."""


def _to_json_compatible(
    value: Any,
    _seen: set[int] | None = None,
    _depth: int = 0,
) -> Any:
    """Normalize YAML-parsed Python structures with cycle and depth guards."""
    if _depth > MAX_YAML_DEPTH:
        raise _YamlSafetyError("yaml_nesting_depth_exceeded")
    seen = _seen if _seen is not None else set()
    if isinstance(value, dict):
        obj_id = id(value)
        if obj_id in seen:
            raise _YamlSafetyError("yaml_recursive_alias_detected")
        seen.add(obj_id)
        try:
            normalized: dict[str, Any] = {}
            for k, v in value.items():
                # YAML 1.1 unquoted `on:` parses as boolean True in some loaders.
                key = "on" if k is True else ("off" if k is False else str(k))
                normalized[key] = _to_json_compatible(v, seen, _depth + 1)
            return normalized
        finally:
            seen.discard(obj_id)
    if isinstance(value, list):
        obj_id = id(value)
        if obj_id in seen:
            raise _YamlSafetyError("yaml_recursive_alias_detected")
        seen.add(obj_id)
        try:
            return [_to_json_compatible(item, seen, _depth + 1) for item in value]
        finally:
            seen.discard(obj_id)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def parse_safe_yaml(workflow_yaml: str) -> tuple[dict[str, Any] | None, SchemaCheckResult]:
    """Parse YAML safely, rejecting arbitrary tags, YAML bombs, and non-mapping roots."""
    if not isinstance(workflow_yaml, str) or not workflow_yaml.strip():
        return None, SchemaCheckResult(passed=False, reason="empty_yaml")

    if len(workflow_yaml.encode("utf-8")) > MAX_WORKFLOW_BYTES:
        return None, SchemaCheckResult(passed=False, reason="yaml_size_limit_exceeded")

    if len(_ALIAS_OR_ANCHOR_RE.findall(workflow_yaml)) > MAX_ALIAS_TOKENS:
        return None, SchemaCheckResult(passed=False, reason="yaml_alias_limit_exceeded")

    yaml = YAML(typ="safe", pure=True)
    yaml.allow_duplicate_keys = False
    try:
        loaded = yaml.load(workflow_yaml)
    except YAMLError as exc:
        return None, SchemaCheckResult(
            passed=False,
            reason="yaml_parse_error",
            errors=(str(exc),),
        )

    if not isinstance(loaded, dict):
        return None, SchemaCheckResult(
            passed=False,
            reason="workflow_root_must_be_mapping",
        )

    try:
        normalized = _to_json_compatible(loaded)
    except _YamlSafetyError as exc:
        return None, SchemaCheckResult(
            passed=False,
            reason=str(exc),
        )
    return normalized, SchemaCheckResult(passed=True, reason="ok")


@lru_cache(maxsize=2)
def _load_validator(schema_path_str: str) -> Any:
    schema = json.loads(Path(schema_path_str).read_text(encoding="utf-8"))
    validator_cls = validators.validator_for(schema, default=Draft7Validator)
    validator_cls.check_schema(schema)
    return validator_cls(schema, format_checker=FormatChecker())


def validate_github_workflow_schema(
    workflow_yaml: str,
    schema_path: Path | None = None,
) -> SchemaCheckResult:
    """Validate a workflow YAML string against the vendored GitHub workflow JSON schema."""
    doc, parse_result = parse_safe_yaml(workflow_yaml)
    if not parse_result.passed or doc is None:
        return parse_result

    resolved_path = schema_path or DEFAULT_SCHEMA_PATH
    if not resolved_path.is_file():
        return SchemaCheckResult(
            passed=False,
            reason="schema_file_missing",
            errors=(str(resolved_path),),
        )

    validator = _load_validator(str(resolved_path))
    errors = sorted(validator.iter_errors(doc), key=lambda err: list(err.path))
    if errors:
        messages = tuple(
            f"{'.'.join(str(p) for p in err.path) or '<root>'}: {err.message}"
            for err in errors[:10]
        )
        return SchemaCheckResult(
            passed=False,
            reason="github_workflow_schema_invalid",
            errors=messages,
        )

    return SchemaCheckResult(passed=True, reason="ok")
