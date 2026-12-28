"""Server-side context validation and entity resolution for Stage C chat."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.ai.chat_schemas import ChatDashboardContext, ChatHistoryTurn
from gamut.ai.provenance import assert_ai_evidence_allowed, classify_workflow_provenance
from gamut.ai.schemas import EvidenceError
from gamut.db.models.execution import Execution, Finding
from gamut.db.models.ops import Experiment
from gamut.db.models.scanner import Scanner
from gamut.db.models.workflow import Case, Variant, Workflow

_WORKFLOW_RE = re.compile(r"\bworkflow\s*#?\s*(\d+)\b", re.IGNORECASE)
_CASE_RE = re.compile(r"\bcase\s*#?\s*(\d+)\b", re.IGNORECASE)
_FINDING_RE = re.compile(r"\bfinding\s*#?\s*(\d+)\b", re.IGNORECASE)
_EXPERIMENT_RE = re.compile(r"\bexperiment\s*#?\s*(\d+)\b", re.IGNORECASE)

_ALLOWED_ROUTES: dict[str, str] = {
    "guide": "/",
    "benchmark": "/benchmark",
    "scanners": "/scanners",
    "dataset_quality": "/dataset-quality",
    "corpus": "/corpus",
    "lab_operator": "/lab/operator",
    "lab_custom": "/lab/custom-edit",
    "lab_upload": "/lab/upload",
    "ai": "/ai",
    "about": "/about",
}


@dataclass
class ResolvedChatContext:
    dashboard_id: str
    route: str
    tolerance: str
    experiment_id: int | None = None
    workflow_id: int | None = None
    case_id: int | None = None
    finding_id: int | None = None
    scanner_id: int | None = None
    scanner_ids: list[int] = field(default_factory=list)
    active_filters: dict[str, Any] = field(default_factory=dict)
    conflict_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "dashboard_id": self.dashboard_id,
            "route": self.route,
            "tolerance": self.tolerance,
            "experiment_id": self.experiment_id,
            "workflow_id": self.workflow_id,
            "case_id": self.case_id,
            "finding_id": self.finding_id,
            "scanner_id": self.scanner_id,
            "scanner_ids": list(self.scanner_ids),
        }


def _extract_id(pattern: re.Pattern[str], text: str) -> int | None:
    m = pattern.search(text)
    if not m:
        return None
    val = int(m.group(1))
    return val if val >= 1 else None


def _parse_history_ref(history: list[ChatHistoryTurn], prefix: str) -> int | None:
    for turn in reversed(history):
        for ref in turn.entity_refs:
            if ref.startswith(f"{prefix}:"):
                tail = ref.split(":", 1)[1]
                if tail.isdigit() and int(tail) >= 1:
                    return int(tail)
    return None


def validate_and_resolve_context(
    db: Session,
    *,
    message: str,
    ctx: ChatDashboardContext,
    history: list[ChatHistoryTurn],
) -> ResolvedChatContext:
    """Validate client context against PostgreSQL and resolve entity precedence."""
    expected_route = _ALLOWED_ROUTES.get(ctx.dashboard_id)
    if expected_route is None or ctx.route != expected_route:
        raise EvidenceError(
            "invalid_context",
            422,
            f"Route {ctx.route!r} does not match dashboard {ctx.dashboard_id!r}.",
        )

    tol = ctx.tolerance or "overlap"

    # Precedence: 1. Explicit in message -> 2. Active dashboard context -> 3. History
    exp_msg = _extract_id(_EXPERIMENT_RE, message)
    wf_msg = _extract_id(_WORKFLOW_RE, message)
    case_msg = _extract_id(_CASE_RE, message)
    find_msg = _extract_id(_FINDING_RE, message)

    conflict: str | None = None
    if wf_msg is not None and ctx.workflow_id is not None and wf_msg != ctx.workflow_id:
        conflict = (
            f"Your message references Workflow #{wf_msg}, while Workflow #{ctx.workflow_id} "
            "is currently selected. Please clarify which workflow you want to inspect."
        )
    if case_msg is not None and ctx.case_id is not None and case_msg != ctx.case_id:
        conflict = (
            f"Your message references Case #{case_msg}, while Case #{ctx.case_id} "
            "is currently selected. Please clarify which case you want to inspect."
        )

    experiment_id = exp_msg if exp_msg is not None else ctx.experiment_id
    workflow_id = (
        wf_msg
        if wf_msg is not None
        else (ctx.workflow_id or _parse_history_ref(history, "workflow"))
    )
    case_id = (
        case_msg
        if case_msg is not None
        else (ctx.case_id or _parse_history_ref(history, "case"))
    )
    finding_id = (
        find_msg
        if find_msg is not None
        else (
            (ctx.modal.finding_id if ctx.modal else None)
            or ctx.finding_id
            or _parse_history_ref(history, "finding")
        )
    )
    scanner_id = ctx.scanner_id
    scanner_ids = list(ctx.scanner_ids or [])

    # Resolve scanner names mentioned in natural language (word-boundary safe)
    all_scanners = db.scalars(select(Scanner).order_by(Scanner.id)).all()
    msg_lower = message.lower()
    mentioned_scanners = [
        s.id
        for s in all_scanners
        if re.search(rf"\b{re.escape(s.name.lower())}\b", msg_lower)
    ]
    if len(mentioned_scanners) == 1 and scanner_id is None:
        scanner_id = mentioned_scanners[0]
    if len(mentioned_scanners) >= 2:
        scanner_ids = mentioned_scanners[:8]

    # Validate existence & provenance in PostgreSQL
    if experiment_id is not None:
        exp = db.get(Experiment, experiment_id)
        if exp is None:
            raise EvidenceError("not_found", 404, f"Experiment {experiment_id} was not found.")

    if workflow_id is not None:
        wf = db.get(Workflow, workflow_id)
        if wf is None:
            raise EvidenceError("not_found", 404, f"Workflow {workflow_id} was not found.")
        assert_ai_evidence_allowed(classify_workflow_provenance(wf))

    if case_id is not None:
        case = db.get(Case, case_id)
        if case is None:
            raise EvidenceError("not_found", 404, f"Case {case_id} was not found.")
        case_wf = db.get(Workflow, case.workflow_id)
        if case_wf is not None:
            assert_ai_evidence_allowed(classify_workflow_provenance(case_wf))
        if wf_msg is not None and case.workflow_id != wf_msg:
            raise EvidenceError(
                "context_mismatch",
                422,
                f"Case {case_id} does not belong to Workflow {wf_msg}.",
            )

    if finding_id is not None:
        finding = db.get(Finding, finding_id)
        if finding is None:
            raise EvidenceError("not_found", 404, f"Finding {finding_id} was not found.")
        exe = db.get(Execution, finding.execution_id)
        if exe is not None:
            exp_f = db.get(Experiment, exe.experiment_id)
            if exp_f is not None and exp_f.source == "upload":
                raise EvidenceError(
                    "restricted_provenance",
                    403,
                    "Uploaded workflow findings are blocked from AI analysis.",
                )
            var_f = db.get(Variant, exe.variant_id)
            if var_f is not None:
                wf_f = db.get(Workflow, var_f.workflow_id)
                if wf_f is not None:
                    assert_ai_evidence_allowed(classify_workflow_provenance(wf_f))
                if workflow_id is not None and var_f.workflow_id != workflow_id:
                    raise EvidenceError(
                        "context_mismatch",
                        422,
                        f"Finding {finding_id} does not belong to Workflow {workflow_id}.",
                    )
                if case_id is not None:
                    case_for_check = db.get(Case, case_id)
                    if (
                        case_for_check is not None
                        and var_f.workflow_id != case_for_check.workflow_id
                    ):
                        raise EvidenceError(
                            "context_mismatch",
                            422,
                            f"Finding {finding_id} does not belong to Case {case_id}.",
                        )

    valid_scanner_ids = {s.id for s in all_scanners}
    if scanner_id is not None and scanner_id not in valid_scanner_ids:
        raise EvidenceError("not_found", 404, f"Scanner {scanner_id} was not found.")
    for sid in scanner_ids:
        if sid not in valid_scanner_ids:
            raise EvidenceError("not_found", 404, f"Scanner {sid} was not found.")

    filters_dict = (
        ctx.active_filters.model_dump(exclude_none=True)
        if ctx.active_filters is not None
        else {}
    )

    return ResolvedChatContext(
        dashboard_id=ctx.dashboard_id,
        route=ctx.route,
        tolerance=tol,
        experiment_id=experiment_id,
        workflow_id=workflow_id,
        case_id=case_id,
        finding_id=finding_id,
        scanner_id=scanner_id,
        scanner_ids=scanner_ids,
        active_filters=filters_dict,
        conflict_message=conflict,
    )
