"""Closed, server-validated tool registry over the Stage 1 Evidence API."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from gamut.ai.evidence_api import (
    get_benchmark_overview,
    get_corpus_overview,
    get_scanner_class_matrix,
    get_scanner_disagreements,
    search_cases_or_findings,
    search_hybrid_evidence,
)
from gamut.ai.evidence_compaction import serialized_utf8_bytes
from gamut.ai.evidence_contracts import (
    MAX_PAGE_SIZE,
    BenchmarkOverviewRequest,
    CorpusOverviewRequest,
    HybridRetrievalRequest,
    ScannerClassMatrixRequest,
    ScannerDisagreementsRequest,
    SearchCasesOrFindingsRequest,
)
from gamut.ai.schemas import EvidenceError
from gamut.ai.service import _redact_obj
from gamut.match.models import ALLOWED_TOLERANCES
from gamut.mutate.registry import WEAKNESS_CLASSES

MAX_TOOL_RESULT_BYTES = 28000


@dataclass(frozen=True)
class RegisteredTool:
    name: str
    description: str
    request_model: type[BaseModel]
    parameters_schema: dict[str, Any]
    handler: Callable[[Session, Any], BaseModel]
    max_page_size: int = MAX_PAGE_SIZE


@dataclass(frozen=True)
class ToolExecutionOutput:
    tool_name: str
    validated_args: dict[str, Any]
    payload: dict[str, Any]
    byte_size: int
    evidence_refs: list[str]
    partial: bool
    limitations: list[str]


_WEAKNESS_CLASS_LIST = sorted(WEAKNESS_CLASSES)
_TOLERANCE_LIST = list(ALLOWED_TOLERANCES)

TOOL_REGISTRY: dict[str, RegisteredTool] = {
    "get_benchmark_overview": RegisteredTool(
        name="get_benchmark_overview",
        description=(
            "Retrieve a compact Controlled Benchmark summary including workflow count, "
            "variant count, accepted case count, scanner count, execution reliability, "
            "per-scanner evaluable recall summaries, and twin-control pass counts."
        ),
        request_model=BenchmarkOverviewRequest,
        parameters_schema={
            "type": "object",
            "properties": {
                "experiment_id": {
                    "type": "integer",
                    "description": "Optional Controlled Benchmark experiment ID.",
                },
                "tolerance": {
                    "type": "string",
                    "enum": _TOLERANCE_LIST,
                    "description": "Line-matching tolerance (default: overlap).",
                },
            },
        },
        handler=lambda db, req: get_benchmark_overview(db, req),
    ),
    "get_scanner_class_matrix": RegisteredTool(
        name="get_scanner_class_matrix",
        description=(
            "Retrieve capability-gated scanner-by-weakness-class recall, numerators, "
            "denominators, Wilson/bootstrap 95% intervals, and twin-control metrics "
            "for the Controlled Benchmark. Supports pagination (page_size <= 20)."
        ),
        request_model=ScannerClassMatrixRequest,
        parameters_schema={
            "type": "object",
            "properties": {
                "experiment_id": {
                    "type": "integer",
                    "description": "Optional Controlled Benchmark experiment ID.",
                },
                "tolerance": {
                    "type": "string",
                    "enum": _TOLERANCE_LIST,
                    "description": "Line-matching tolerance (default: overlap).",
                },
                "scanner_ids": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "Optional list of up to 8 scanner IDs.",
                },
                "weakness_classes": {
                    "type": "array",
                    "items": {"type": "string", "enum": _WEAKNESS_CLASS_LIST},
                    "description": "Optional list of weakness classes.",
                },
                "page": {
                    "type": "integer",
                    "description": "1-based page number (default: 1).",
                },
                "page_size": {
                    "type": "integer",
                    "description": "Items per page, 1..20 (default: 20).",
                },
            },
        },
        handler=lambda db, req: get_scanner_class_matrix(db, req),
    ),
    "get_scanner_disagreements": RegisteredTool(
        name="get_scanner_disagreements",
        description=(
            "Retrieve bounded case-level disagreements between two scanners in the "
            "Controlled Benchmark, or workflow-level pairwise Jaccard overlap in the "
            "Real-World Corpus."
        ),
        request_model=ScannerDisagreementsRequest,
        parameters_schema={
            "type": "object",
            "properties": {
                "scope": {
                    "type": "string",
                    "enum": ["part_a", "part_b"],
                    "description": "part_a for Controlled Benchmark, part_b for Real-World Corpus.",
                },
                "scanner_a": {
                    "type": "string",
                    "description": "First scanner name (e.g., zizmor) or numeric ID.",
                },
                "scanner_b": {
                    "type": "string",
                    "description": "Second scanner name (e.g., semgrep) or numeric ID.",
                },
                "experiment_id": {
                    "type": "integer",
                    "description": "Optional experiment ID matching the scope.",
                },
                "tolerance": {
                    "type": "string",
                    "enum": _TOLERANCE_LIST,
                    "description": "Line-matching tolerance for part_a (default: overlap).",
                },
                "weakness_class": {
                    "type": "string",
                    "enum": _WEAKNESS_CLASS_LIST,
                    "description": "Optional weakness class filter.",
                },
                "page": {
                    "type": "integer",
                    "description": "1-based page number (default: 1).",
                },
                "page_size": {
                    "type": "integer",
                    "description": "Items per page, 1..20 (default: 20).",
                },
            },
            "required": ["scanner_a", "scanner_b"],
        },
        handler=lambda db, req: get_scanner_disagreements(db, req),
    ),
    "get_corpus_overview": RegisteredTool(
        name="get_corpus_overview",
        description=(
            "Retrieve a compact Real-World Corpus summary including workflow counts, "
            "native finding counts, finding coverage by class, execution reliability, "
            "and pairwise workflow Jaccard agreement. Has no exhaustive ground truth."
        ),
        request_model=CorpusOverviewRequest,
        parameters_schema={
            "type": "object",
            "properties": {
                "experiment_id": {
                    "type": "integer",
                    "description": "Optional Real-World Corpus experiment ID.",
                },
                "dataset_id": {
                    "type": "string",
                    "description": "Optional corpus dataset identifier.",
                },
            },
        },
        handler=lambda db, req: get_corpus_overview(db, req),
    ),
    "search_cases_or_findings": RegisteredTool(
        name="search_cases_or_findings",
        description=(
            "Search bounded, provenance-gated workflows, accepted benchmark cases, "
            "or scanner findings (page_size <= 20). Excludes uploaded workflows."
        ),
        request_model=SearchCasesOrFindingsRequest,
        parameters_schema={
            "type": "object",
            "properties": {
                "scope": {
                    "type": "string",
                    "enum": ["part_a", "part_b"],
                    "description": "part_a for Controlled Benchmark, part_b for Real-World Corpus.",
                },
                "entity_kind": {
                    "type": "string",
                    "enum": ["workflow", "case", "finding"],
                    "description": "Entity type to search (default: case).",
                },
                "experiment_id": {"type": "integer"},
                "workflow_id": {"type": "integer"},
                "case_id": {"type": "integer"},
                "finding_id": {"type": "integer"},
                "scanner_id": {"type": "integer"},
                "weakness_class": {"type": "string", "enum": _WEAKNESS_CLASS_LIST},
                "query": {
                    "type": "string",
                    "description": "Optional safe substring filter.",
                },
                "page": {"type": "integer"},
                "page_size": {"type": "integer"},
            },
        },
        handler=lambda db, req: search_cases_or_findings(db, req),
    ),
    "search_hybrid_evidence": RegisteredTool(
        name="search_hybrid_evidence",
        description=(
            "Run provenance-gated hybrid retrieval (exact ID + PostgreSQL full-text + "
            "bge-m3 semantic vector RRF) over indexed documentation, scanner capabilities, "
            "and benchmark/corpus summaries for paraphrased or methodology questions."
        ),
        request_model=HybridRetrievalRequest,
        parameters_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural-language or keyword query."},
                "dashboard_id": {"type": "string"},
                "part": {"type": "string", "enum": ["A", "B", "lab", "reference"]},
                "experiment_id": {"type": "integer"},
                "workflow_id": {"type": "integer"},
                "case_id": {"type": "integer"},
                "finding_id": {"type": "integer"},
                "scanner_id": {"type": "integer"},
                "top_k": {"type": "integer", "description": "Max chunks 1..12 (default: 8)."},
                "use_semantic": {"type": "boolean"},
            },
            "required": ["query"],
        },
        handler=lambda db, req: search_hybrid_evidence(db, req),
    ),
}


def get_tool_declarations() -> list[dict[str, Any]]:
    """Return neutral function declarations for Gemini and Ollama tool adapters."""
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters_schema,
        }
        for tool in TOOL_REGISTRY.values()
    ]


def canonical_tool_call_key(tool_name: str, validated_args: dict[str, Any]) -> str:
    """Canonical deduplication key for a validated tool invocation."""
    return f"{tool_name}:{json.dumps(validated_args, sort_keys=True, separators=(',', ':'))}"


def execute_registered_tool(
    db: Session,
    tool_name: str,
    raw_args: dict[str, Any] | None,
) -> ToolExecutionOutput:
    """Validate tool name and arguments strictly, then execute the read-only Stage 1 handler."""
    tool = TOOL_REGISTRY.get(tool_name)
    if tool is None:
        raise EvidenceError(
            "unknown_tool",
            400,
            f"Tool {tool_name!r} is not in the approved closed registry.",
        )

    args_obj = raw_args if raw_args is not None else {}
    if not isinstance(args_obj, dict):
        raise EvidenceError("invalid_tool_arguments", 422, "Tool arguments must be a JSON object.")

    try:
        validated_model = tool.request_model(**args_obj)
    except ValidationError as exc:
        raise EvidenceError(
            "invalid_tool_arguments",
            422,
            f"Invalid arguments for tool {tool_name!r}.",
            {"errors": exc.errors()},
        ) from exc

    result_model = tool.handler(db, validated_model)
    raw_payload = _redact_obj(result_model.model_dump(mode="json"))
    byte_size = serialized_utf8_bytes(raw_payload)
    if byte_size > MAX_TOOL_RESULT_BYTES:
        raise EvidenceError(
            "evidence_too_large",
            413,
            f"Tool {tool_name!r} output exceeded {MAX_TOOL_RESULT_BYTES} bytes ({byte_size}).",
            {"bytes": byte_size, "max_bytes": MAX_TOOL_RESULT_BYTES},
        )

    return ToolExecutionOutput(
        tool_name=tool.name,
        validated_args=validated_model.model_dump(mode="json"),
        payload=raw_payload,
        byte_size=byte_size,
        evidence_refs=list(raw_payload.get("evidence_refs") or []),
        partial=bool(raw_payload.get("partial", False)),
        limitations=list(raw_payload.get("limitations") or []),
    )
