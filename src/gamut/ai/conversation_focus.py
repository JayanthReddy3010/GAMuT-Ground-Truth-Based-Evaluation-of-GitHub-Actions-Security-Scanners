"""Deterministic Stage 3 conversation-focus store, resolver, and updater."""

from __future__ import annotations

import re
import threading
import time
from collections import OrderedDict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.ai.chat_context import ResolvedChatContext
from gamut.ai.chat_schemas import ChatRequest
from gamut.ai.evidence_compaction import serialized_utf8_bytes
from gamut.ai.focus_contracts import (
    MAX_FOCUS_ENTITIES,
    MAX_FOCUS_EVIDENCE_REFS,
    MAX_SERIALIZED_FOCUS_BYTES,
    ConversationFocus,
    FocusComparison,
    FocusEntityReference,
    FocusEvidenceReference,
    FocusResolutionResult,
    FocusScope,
    ScientificScopeLiteral,
)
from gamut.ai.schemas import EvidenceError
from gamut.db.models.scanner import Scanner
from gamut.mutate.registry import WEAKNESS_CLASSES

MAX_FOCUS_SESSIONS = 256
FOCUS_SESSION_TTL_SECONDS = 3600.0

_TOPIC_RESET_RE = re.compile(
    r"\b(?:forget\s+(?:the\s+|that\s+)?(?:scanner\s+)?(?:comparison|previous|earlier|everything)|"
    r"start\s+over|new\s+topic|reset\s+(?:the\s+)?focus|change\s+topic|"
    r"ignore\s+previous\s+topic)\b",
    re.IGNORECASE,
)
_SINGULAR_PRONOUN_RE = re.compile(
    r"\b(?:it|its|that\s+scanner|the\s+previous\s+scanner|the\s+other\s+(?:one|scanner)|which\s+one)\b",
    re.IGNORECASE,
)
_PLURAL_PRONOUN_RE = re.compile(
    r"\b(?:they|them|both|both\s+scanners|the\s+previous\s+two|those\s+scanners|compare\s+them)\b",
    re.IGNORECASE,
)
_CASES_FOLLOWUP_RE = re.compile(
    r"\b(?:those\s+cases|other\s+cases|those\s+workflows|that\s+case|show\s+(?:me\s+)?more|"
    r"next\s+results?|next\s+page)\b",
    re.IGNORECASE,
)
_PAGINATION_NEXT_RE = re.compile(
    r"\b(?:show\s+(?:me\s+)?more|next\s+results?|next\s+page|more\s+cases)\b",
    re.IGNORECASE,
)
_CONCEPT_FOLLOWUP_RE = re.compile(
    r"\b(?:explain\s+that|more\s+simply|give\s+(?:me\s+)?an\s+example|how\s+does\s+gamut|"
    r"what\s+about\s+that|those\s+numbers|these\s+results|why\s+is\s+that)\b",
    re.IGNORECASE,
)


def _scientific_scope_for_dashboard(dashboard_id: str) -> ScientificScopeLiteral:
    if dashboard_id == "benchmark":
        return "controlled_benchmark"
    if dashboard_id == "scanners":
        return "scanner_comparison"
    if dashboard_id == "corpus":
        return "real_world_corpus"
    return "reference"


class ConversationFocusStore:
    """Thread-safe, process-local bounded LRU+TTL store for owner-isolated focus state."""

    def __init__(
        self,
        *,
        max_sessions: int = MAX_FOCUS_SESSIONS,
        ttl_seconds: float = FOCUS_SESSION_TTL_SECONDS,
    ) -> None:
        self._lock = threading.Lock()
        self._max_sessions = max_sessions
        self._ttl = ttl_seconds
        self._sessions: OrderedDict[tuple[str, str], ConversationFocus] = OrderedDict()
        self._conv_owners: OrderedDict[str, tuple[str, float]] = OrderedDict()
        self._cleared_revisions: OrderedDict[tuple[str, str], int] = OrderedDict()

    def _evict_expired_locked(self, now: float) -> None:
        expired_keys = [
            k for k, v in self._sessions.items() if (now - v.updated_at) > self._ttl
        ]
        for k in expired_keys:
            self._sessions.pop(k, None)
            owner_rec = self._conv_owners.get(k[1])
            if owner_rec and owner_rec[0] == k[0]:
                self._conv_owners.pop(k[1], None)
        expired_owners = [
            cid for cid, (_ok, ts) in self._conv_owners.items() if (now - ts) > self._ttl
        ]
        for cid in expired_owners:
            self._conv_owners.pop(cid, None)

    def check_ownership(self, conversation_id: str | None, *, owner_key: str) -> None:
        """Fail closed if an active conversation_id belongs to a different session owner."""
        if not conversation_id or conversation_id == "ephemeral":
            return
        now = time.monotonic()
        with self._lock:
            self._evict_expired_locked(now)
            rec = self._conv_owners.get(conversation_id)
            if rec is not None and rec[0] != owner_key:
                raise EvidenceError(
                    "conversation_ownership_mismatch",
                    403,
                    "Conversation ID belongs to a different session.",
                )

    def current_revision(self, conversation_id: str | None, *, owner_key: str = "direct") -> int:
        if not conversation_id or conversation_id == "ephemeral":
            return 0
        now = time.monotonic()
        with self._lock:
            self._evict_expired_locked(now)
            item = self._sessions.get((owner_key, conversation_id))
            cleared = self._cleared_revisions.get((owner_key, conversation_id), 0)
            return max(item.revision if item else 0, cleared)

    def get(
        self, conversation_id: str | None, *, owner_key: str = "direct"
    ) -> ConversationFocus | None:
        if not conversation_id:
            return None
        now = time.monotonic()
        with self._lock:
            self._evict_expired_locked(now)
            rec = self._conv_owners.get(conversation_id)
            if rec is not None and rec[0] != owner_key:
                return None
            key = (owner_key, conversation_id)
            item = self._sessions.get(key)
            if item is None:
                return None
            self._sessions.move_to_end(key)
            return item.model_copy(deep=True)

    def _prepare_bounded(self, focus: ConversationFocus) -> ConversationFocus:
        bounded = focus.model_copy(deep=True)
        bounded.scanners = bounded.scanners[:MAX_FOCUS_ENTITIES]
        bounded.previous_scanners = bounded.previous_scanners[:MAX_FOCUS_ENTITIES]
        bounded.workflows = bounded.workflows[:MAX_FOCUS_ENTITIES]
        bounded.cases = bounded.cases[:MAX_FOCUS_ENTITIES]
        bounded.findings = bounded.findings[:MAX_FOCUS_ENTITIES]
        bounded.evidence_refs = bounded.evidence_refs[-MAX_FOCUS_EVIDENCE_REFS:]
        bounded.updated_at = time.monotonic()

        if serialized_utf8_bytes(bounded.model_dump(mode="json")) > MAX_SERIALIZED_FOCUS_BYTES:
            bounded.evidence_refs = bounded.evidence_refs[-2:]
            bounded.previous_scanners = []
            bounded.cases = bounded.cases[:4]
            bounded.findings = bounded.findings[:4]
        return bounded

    def put(self, focus: ConversationFocus) -> None:
        if not focus.conversation_id:
            return
        bounded = self._prepare_bounded(focus)
        key = (bounded.owner_key, bounded.conversation_id)
        with self._lock:
            self._evict_expired_locked(bounded.updated_at)
            rec = self._conv_owners.get(bounded.conversation_id)
            if rec is not None and rec[0] != bounded.owner_key:
                raise EvidenceError(
                    "conversation_ownership_mismatch",
                    403,
                    "Conversation ID belongs to a different session.",
                )
            existing = self._sessions.get(key)
            cleared = self._cleared_revisions.get(key, 0)
            bounded.revision = max(
                bounded.revision, (existing.revision if existing else 0) + 1, cleared + 1
            )
            self._sessions[key] = bounded
            self._sessions.move_to_end(key)
            self._conv_owners[bounded.conversation_id] = (bounded.owner_key, bounded.updated_at)
            self._conv_owners.move_to_end(bounded.conversation_id)
            while len(self._sessions) > self._max_sessions:
                evicted_key, _ = self._sessions.popitem(last=False)
                ev_owner = self._conv_owners.get(evicted_key[1])
                if ev_owner and ev_owner[0] == evicted_key[0]:
                    self._conv_owners.pop(evicted_key[1], None)
            while len(self._conv_owners) > self._max_sessions * 2:
                self._conv_owners.popitem(last=False)

    def compare_and_put(
        self, focus: ConversationFocus, *, expected_base_revision: int
    ) -> bool:
        """Atomically store focus only if no newer revision or reset occurred."""
        if not focus.conversation_id or focus.conversation_id == "ephemeral":
            return False
        bounded = self._prepare_bounded(focus)
        key = (bounded.owner_key, bounded.conversation_id)
        with self._lock:
            self._evict_expired_locked(bounded.updated_at)
            rec = self._conv_owners.get(bounded.conversation_id)
            if rec is not None and rec[0] != bounded.owner_key:
                return False
            existing = self._sessions.get(key)
            current_rev = existing.revision if existing else 0
            cleared_rev = self._cleared_revisions.get(key, 0)
            if max(current_rev, cleared_rev) > expected_base_revision:
                return False
            bounded.revision = expected_base_revision + 1
            self._sessions[key] = bounded
            self._sessions.move_to_end(key)
            self._conv_owners[bounded.conversation_id] = (bounded.owner_key, bounded.updated_at)
            self._conv_owners.move_to_end(bounded.conversation_id)
            while len(self._sessions) > self._max_sessions:
                evicted_key, _ = self._sessions.popitem(last=False)
                ev_owner = self._conv_owners.get(evicted_key[1])
                if ev_owner and ev_owner[0] == evicted_key[0]:
                    self._conv_owners.pop(evicted_key[1], None)
            return True

    def delete(self, conversation_id: str | None, *, owner_key: str = "direct") -> None:
        if not conversation_id:
            return
        with self._lock:
            key = (owner_key, conversation_id)
            existing = self._sessions.pop(key, None)
            prev_cleared = self._cleared_revisions.get(key, 0)
            self._cleared_revisions[key] = max(
                prev_cleared, existing.revision if existing else 0
            ) + 1
            self._cleared_revisions.move_to_end(key)
            while len(self._cleared_revisions) > self._max_sessions * 2:
                self._cleared_revisions.popitem(last=False)
            rec = self._conv_owners.get(conversation_id)
            if rec is not None and rec[0] == owner_key:
                self._conv_owners.pop(conversation_id, None)

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()
            self._conv_owners.clear()
            self._cleared_revisions.clear()


_FOCUS_STORE = ConversationFocusStore()


def get_focus_store() -> ConversationFocusStore:
    return _FOCUS_STORE


def _extract_weakness_classes(message: str) -> list[str]:
    q = message.lower()
    found: list[str] = []
    for wc in sorted(WEAKNESS_CLASSES):
        if wc in q or wc.replace("_", " ") in q:
            found.append(wc)
    return found


def resolve_conversation_focus(
    db: Session,
    *,
    req: ChatRequest,
    resolved: ResolvedChatContext,
    store: ConversationFocusStore | None = None,
    session_owner_key: str = "direct",
) -> FocusResolutionResult:
    """Resolve structured conversation focus using strict deterministic precedence."""
    active_store = store or get_focus_store()
    conv_id = req.conversation_id or ""
    active_store.check_ownership(conv_id, owner_key=session_owner_key)
    prior = active_store.get(conv_id, owner_key=session_owner_key) if conv_id else None
    base_revision = active_store.current_revision(conv_id, owner_key=session_owner_key)

    sc_scope = _scientific_scope_for_dashboard(resolved.dashboard_id)
    new_scope = FocusScope(
        dashboard_id=resolved.dashboard_id,
        route=resolved.route,
        scientific_scope=sc_scope,
        experiment_id=resolved.experiment_id,
        tolerance=resolved.tolerance,
    )

    msg = req.message.strip()
    is_reset = bool(_TOPIC_RESET_RE.search(msg))

    stale_reasons: list[str] = []
    dashboard_switched = False
    evidence_refetch_required = False
    if prior is not None and not is_reset:
        if prior.scope.dashboard_id != resolved.dashboard_id:
            dashboard_switched = True
            evidence_refetch_required = True
            stale_reasons.append("dashboard_switched")
        if (
            resolved.experiment_id is not None
            and prior.scope.experiment_id is not None
            and resolved.experiment_id != prior.scope.experiment_id
        ):
            evidence_refetch_required = True
            stale_reasons.append("experiment_switched")
        if prior.scope.tolerance != resolved.tolerance:
            evidence_refetch_required = True
            stale_reasons.append("tolerance_switched")

    # Lookup scanner table for canonical names
    all_scanners = db.scalars(select(Scanner).order_by(Scanner.id.asc())).all()
    scanner_by_id = {s.id: s for s in all_scanners}

    explicit_scanner_ids: list[int] = []
    if resolved.scanner_ids:
        explicit_scanner_ids.extend(resolved.scanner_ids)
    elif resolved.scanner_id is not None:
        explicit_scanner_ids.append(resolved.scanner_id)

    explicit_wcs = _extract_weakness_classes(msg)

    # Start from reset or inherited focus
    if prior is None or is_reset:
        scanners: list[FocusEntityReference] = []
        previous_scanners: list[FocusEntityReference] = []
        workflows: list[FocusEntityReference] = []
        cases: list[FocusEntityReference] = []
        findings: list[FocusEntityReference] = []
        weakness_classes: list[str] = []
        comparison: FocusComparison | None = None
        evidence_refs: list[FocusEvidenceReference] = []
        last_topic: str | None = None
        turn_count = (prior.turn_count + 1) if prior else 1
        resolution_source: Any = "topic_reset" if is_reset else "new_session"
    else:
        scanners = list(prior.scanners)
        previous_scanners = list(prior.previous_scanners)
        # Drop experiment-scoped entities if experiment or dashboard scope changed incompatibly
        if "experiment_switched" in stale_reasons or dashboard_switched:
            workflows = []
            cases = []
            findings = []
            evidence_refs = []
        else:
            workflows = list(prior.workflows)
            cases = list(prior.cases)
            findings = list(prior.findings)
            evidence_refs = list(prior.evidence_refs)
        weakness_classes = list(prior.weakness_classes)
        comparison = prior.comparison.model_copy(deep=True) if prior.comparison else None
        if dashboard_switched and resolved.dashboard_id == "guide":
            comparison = None
        elif comparison and (
            dashboard_switched
            or "experiment_switched" in stale_reasons
            or "tolerance_switched" in stale_reasons
        ):
            comparison.experiment_id = resolved.experiment_id
            comparison.tolerance = resolved.tolerance
            evidence_refetch_required = True
        if "experiment_switched" in stale_reasons or "tolerance_switched" in stale_reasons:
            evidence_refs = []
        last_topic = prior.last_topic
        turn_count = prior.turn_count + 1
        resolution_source = "dashboard_context" if dashboard_switched else "inherited_focus"

    # Precedence 1: Explicit current user/context references override inherited entities
    resolved_pronouns: dict[str, str] = {}
    msg_resolved_unambiguously = False
    msg_lower = msg.lower()
    if explicit_scanner_ids:
        resolution_source = "explicit_user"
        new_scanners = [
            FocusEntityReference(
                entity_type="scanner",
                entity_id=sid,
                canonical_ref=f"scanner:{sid}",
                label=scanner_by_id[sid].name if sid in scanner_by_id else f"scanner:{sid}",
                source="explicit_user",
            )
            for sid in explicit_scanner_ids
            if sid in scanner_by_id
        ]
        # Handle "compare it/both/them with X" when adding 1 scanner to prior focused scanner(s)
        is_additive_compare = (
            len(explicit_scanner_ids) == 1
            and prior is not None
            and not is_reset
            and len(prior.scanners) >= 1
            and bool(
                _SINGULAR_PRONOUN_RE.search(msg)
                or _PLURAL_PRONOUN_RE.search(msg)
                or "previous" in msg_lower
            )
            and any(k in msg_lower for k in ("compare", "with", "vs", "versus"))
        )
        if is_additive_compare and new_scanners:
            combined: list[FocusEntityReference] = list(prior.scanners)
            seen_sids = {s.entity_id for s in combined}
            for ns in new_scanners:
                if ns.entity_id not in seen_sids:
                    combined.append(ns)
                    seen_sids.add(ns.entity_id)
            scanners = combined[:MAX_FOCUS_ENTITIES]
            fallback_wc = weakness_classes[0] if weakness_classes else None
            comparison = FocusComparison(
                scanner_ids=[int(s.entity_id) for s in scanners],
                scanner_names=[s.label for s in scanners],
                weakness_class=explicit_wcs[0] if explicit_wcs else fallback_wc,
                experiment_id=resolved.experiment_id,
                tolerance=resolved.tolerance,
            )
            if len(prior.scanners) == 1:
                resolved_pronouns["it"] = prior.scanners[0].label
            else:
                resolved_pronouns["both_or_them"] = ", ".join(s.label for s in prior.scanners)
        else:
            if prior is not None and not is_reset and prior.scanners:
                previous_scanners = list(prior.scanners)
            scanners = new_scanners
            if len(scanners) >= 2:
                comparison = FocusComparison(
                    scanner_ids=[int(s.entity_id) for s in scanners],
                    scanner_names=[s.label for s in scanners],
                    weakness_class=explicit_wcs[0] if explicit_wcs else None,
                    experiment_id=resolved.experiment_id,
                    tolerance=resolved.tolerance,
                )
            else:
                comparison = None
        evidence_refetch_required = True
    elif (
        prior is not None
        and not is_reset
        and previous_scanners
        and ("previous" in msg_lower or "earlier" in msg_lower)
        and any(k in msg_lower for k in ("compare", "with", "vs", "versus"))
    ):
        combined_prev: list[FocusEntityReference] = list(previous_scanners)
        seen_prev = {s.entity_id for s in combined_prev}
        for cs in scanners:
            if cs.entity_id not in seen_prev:
                combined_prev.append(cs)
                seen_prev.add(cs.entity_id)
        scanners = combined_prev[:MAX_FOCUS_ENTITIES]
        comparison = FocusComparison(
            scanner_ids=[int(s.entity_id) for s in scanners],
            scanner_names=[s.label for s in scanners],
            weakness_class=explicit_wcs[0]
            if explicit_wcs
            else (weakness_classes[0] if weakness_classes else None),
            experiment_id=resolved.experiment_id,
            tolerance=resolved.tolerance,
        )
        resolved_pronouns["previous_scanners"] = ", ".join(s.label for s in previous_scanners)
        if prior.scanners and len(prior.scanners) == 1:
            resolved_pronouns["it"] = prior.scanners[0].label
        msg_resolved_unambiguously = True
        evidence_refetch_required = True

    if explicit_wcs:
        weakness_classes = explicit_wcs
        resolution_source = "explicit_user"
        evidence_refetch_required = True

    if resolved.workflow_id is not None:
        workflows = [
            FocusEntityReference(
                entity_type="workflow",
                entity_id=resolved.workflow_id,
                canonical_ref=f"workflow:{resolved.workflow_id}",
                label=f"Workflow #{resolved.workflow_id}",
                source="explicit_user",
            )
        ]
        resolution_source = "explicit_user"
    if resolved.case_id is not None:
        cases = [
            FocusEntityReference(
                entity_type="case",
                entity_id=resolved.case_id,
                canonical_ref=f"case:{resolved.case_id}",
                label=f"Case #{resolved.case_id}",
                source="explicit_user",
            )
        ]
        resolution_source = "explicit_user"
    if resolved.finding_id is not None:
        findings = [
            FocusEntityReference(
                entity_type="finding",
                entity_id=resolved.finding_id,
                canonical_ref=f"finding:{resolved.finding_id}",
                label=f"Finding #{resolved.finding_id}",
                source="explicit_user",
            )
        ]
        resolution_source = "explicit_user"

    # Ambiguity check: >= 3 scanners in focus + singular pronoun with no scanner named in msg
    clarification_needed = False
    clarification_message: str | None = None
    msg_lower = msg.lower()
    msg_named_scanner = any(s.label.lower() in msg_lower for s in scanners)
    if (
        not msg_named_scanner
        and not msg_resolved_unambiguously
        and not is_reset
        and _SINGULAR_PRONOUN_RE.search(msg)
        and len(scanners) >= 3
    ):
        names = ", ".join(s.label for s in scanners[:4])
        clarification_needed = True
        clarification_message = (
            f"Multiple scanners are currently in focus ({names}). "
            "Which scanner do you mean?"
        )
        resolution_source = "clarification_required"

    # Pronoun & pagination follow-up resolution when unambiguous
    pagination_next_page: int | None = None
    if not clarification_needed and not is_reset:
        if not explicit_scanner_ids:
            if _PLURAL_PRONOUN_RE.search(msg) and len(scanners) >= 2:
                resolved_pronouns["they"] = ", ".join(s.label for s in scanners)
            elif _SINGULAR_PRONOUN_RE.search(msg) and len(scanners) == 1:
                resolved_pronouns["it"] = scanners[0].label
            elif _SINGULAR_PRONOUN_RE.search(msg) and len(scanners) == 2 and "other" in msg.lower():
                resolved_pronouns["the_other_scanner"] = scanners[1].label
        if _CASES_FOLLOWUP_RE.search(msg) and cases:
            resolved_pronouns["those_cases"] = ", ".join(c.canonical_ref for c in cases[:5])
        if _PAGINATION_NEXT_RE.search(msg) and evidence_refs:
            last_ev = evidence_refs[-1]
            if last_ev.partial:
                pagination_next_page = last_ev.page + 1
                evidence_refetch_required = True
        if _CONCEPT_FOLLOWUP_RE.search(msg) and last_topic:
            resolved_pronouns["previous_topic"] = last_topic

    if "recall" in msg.lower():
        last_topic = "recall"
    elif "false positive" in msg.lower() or "false-positive" in msg.lower():
        last_topic = "false_positives"
    elif "jaccard" in msg.lower() or "agreement" in msg.lower():
        last_topic = "jaccard_agreement"
    elif "disagree" in msg.lower():
        last_topic = "scanner_disagreements"

    focus = ConversationFocus(
        conversation_id=conv_id or "ephemeral",
        owner_key=session_owner_key,
        revision=base_revision,
        turn_count=turn_count,
        scope=new_scope,
        scanners=scanners[:MAX_FOCUS_ENTITIES],
        previous_scanners=previous_scanners[:MAX_FOCUS_ENTITIES],
        workflows=workflows[:MAX_FOCUS_ENTITIES],
        cases=cases[:MAX_FOCUS_ENTITIES],
        findings=findings[:MAX_FOCUS_ENTITIES],
        weakness_classes=weakness_classes[:8],
        comparison=comparison,
        evidence_refs=evidence_refs[-MAX_FOCUS_EVIDENCE_REFS:],
        last_topic=last_topic,
        updated_at=time.monotonic(),
    )

    return FocusResolutionResult(
        focus=focus,
        base_revision=base_revision,
        resolution_source=resolution_source,
        clarification_needed=clarification_needed,
        clarification_message=clarification_message,
        evidence_refetch_required=evidence_refetch_required,
        stale_reasons=stale_reasons,
        focus_reset=is_reset,
        dashboard_switched=dashboard_switched,
        resolved_pronouns=resolved_pronouns,
        pagination_next_page=pagination_next_page,
    )


def update_conversation_focus_from_turn(
    *,
    focus_res: FocusResolutionResult,
    tool_outputs: list[dict[str, Any]],
    validation_passed: bool,
    store: ConversationFocusStore | None = None,
) -> ConversationFocus:
    """Update and persist validated focus ONLY from verified tool outputs."""
    active_store = store or get_focus_store()
    focus = focus_res.focus.model_copy(deep=True)
    if not validation_passed:
        # Do not promote unverified claims; still persist valid user/scope focus if sessioned
        if focus_res.focus.conversation_id != "ephemeral":
            if active_store.compare_and_put(
                focus, expected_base_revision=focus_res.base_revision
            ):
                focus.revision = focus_res.base_revision + 1
        return focus

    new_ev_refs: list[FocusEvidenceReference] = list(focus.evidence_refs)
    new_cases: list[FocusEntityReference] = list(focus.cases)
    new_scanners: list[FocusEntityReference] = list(focus.scanners)

    for p in tool_outputs:
        if not isinstance(p, dict):
            continue
        exp = p.get("experiment")
        if isinstance(exp, dict) and isinstance(exp.get("experiment_id"), int):
            focus.scope.experiment_id = exp["experiment_id"]
        if isinstance(p.get("tolerance"), str):
            focus.scope.tolerance = p["tolerance"]

        case_ids: list[int] = []
        for it in p.get("items") or []:
            if isinstance(it, dict) and isinstance(it.get("case_id"), int):
                cid = int(it["case_id"])
                case_ids.append(cid)
                if len(new_cases) < MAX_FOCUS_ENTITIES and not any(
                    c.entity_id == cid for c in new_cases
                ):
                    new_cases.append(
                        FocusEntityReference(
                            entity_type="case",
                            entity_id=cid,
                            canonical_ref=f"case:{cid}",
                            label=f"Case #{cid}",
                            source="evidence_api",
                        )
                    )

        # Track comparison pair from disagreement tool
        if isinstance(p.get("scanner_a"), str) and isinstance(p.get("scanner_b"), str):
            focus.comparison = FocusComparison(
                scanner_ids=[
                    int(s.entity_id)
                    for s in new_scanners
                    if isinstance(s.entity_id, int)
                ][:8],
                scanner_names=[p["scanner_a"], p["scanner_b"]],
                weakness_class=focus.weakness_classes[0] if focus.weakness_classes else None,
                experiment_id=focus.scope.experiment_id,
                tolerance=focus.scope.tolerance,
            )

        pag = p.get("pagination") if isinstance(p.get("pagination"), dict) else {}
        tool_name = (
            "get_scanner_disagreements"
            if ("scanner_a" in p and "scanner_b" in p)
            else (
                "get_scanner_class_matrix"
                if "cells" in p
                else (
                    "get_benchmark_overview"
                    if "accepted_case_count" in p
                    else (
                        "get_corpus_overview"
                        if "total_native_findings" in p
                        else "search_cases_or_findings"
                    )
                )
            )
        )
        new_ev_refs.append(
            FocusEvidenceReference(
                tool_name=tool_name,
                experiment_id=focus.scope.experiment_id,
                tolerance=focus.scope.tolerance,
                scope=p.get("scope"),
                entity_refs=list(p.get("evidence_refs") or [])[:25],
                case_ids=case_ids[:20],
                page=int(pag.get("page") or 1),
                page_size=int(pag.get("page_size") or 20),
                total=pag.get("total"),
                partial=bool(p.get("partial", False)),
            )
        )

    focus.cases = new_cases[:MAX_FOCUS_ENTITIES]
    focus.scanners = new_scanners[:MAX_FOCUS_ENTITIES]
    focus.evidence_refs = new_ev_refs[-MAX_FOCUS_EVIDENCE_REFS:]

    if focus.conversation_id != "ephemeral":
        if active_store.compare_and_put(
            focus, expected_base_revision=focus_res.base_revision
        ):
            focus.revision = focus_res.base_revision + 1
    return focus


def build_compact_focus_summary(focus_res: FocusResolutionResult) -> dict[str, Any]:
    """Build a compact, untrusted-prose-free focus summary for the orchestrator prompt."""
    f = focus_res.focus
    return {
        "dashboard_id": f.scope.dashboard_id,
        "scientific_scope": f.scope.scientific_scope,
        "experiment_id": f.scope.experiment_id,
        "tolerance": f.scope.tolerance,
        "resolution_source": focus_res.resolution_source,
        "dashboard_switched": focus_res.dashboard_switched,
        "evidence_refetch_required": focus_res.evidence_refetch_required,
        "stale_reasons": focus_res.stale_reasons,
        "focused_scanners": [s.label for s in f.scanners],
        "focused_cases": [c.canonical_ref for c in f.cases[:5]],
        "focused_workflows": [w.canonical_ref for w in f.workflows[:5]],
        "focused_findings": [fn.canonical_ref for fn in f.findings[:5]],
        "focused_weakness_classes": f.weakness_classes,
        "active_comparison": (
            f.comparison.model_dump(exclude_none=True) if f.comparison else None
        ),
        "resolved_pronouns": focus_res.resolved_pronouns,
        "pagination_next_page": focus_res.pagination_next_page,
        "last_topic": f.last_topic,
    }
