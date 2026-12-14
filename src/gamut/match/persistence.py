"""Idempotent PostgreSQL persistence for Phase 4 matching outcomes (§6.8)."""

from __future__ import annotations

import difflib
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError
from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.db.models.execution import Execution, Finding, Match
from gamut.db.models.ops import Experiment
from gamut.db.models.scanner import Capability
from gamut.db.models.workflow import Case, Variant
from gamut.match.matcher import evaluate_match
from gamut.match.models import (
    ALLOWED_TOLERANCES,
    CaseGroundTruth,
    FindingRecord,
    MatchDecision,
    StepBoundaryUnavailableError,
)

_STEP_TARGET_RE = re.compile(r"^jobs\.([^.\[]+)\.steps\[(\d+)\]$")


def extract_step_range_from_yaml(
    yaml_path: str | Path, target_path: str
) -> tuple[int | None, int | None]:
    """Compute exact 1-based [start, end] line range of a YAML step node."""
    m = _STEP_TARGET_RE.match(target_path)
    if not m:
        return None, None
    path = Path(yaml_path)
    if not path.is_file():
        return None, None
    text = path.read_text(encoding="utf-8")
    total_lines = len(text.splitlines()) or 1
    try:
        doc = YAML(typ="rt").load(text)
    except YAMLError:
        return None, None
    if not isinstance(doc, dict):
        return None, None
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict):
        return None, None
    job_id = m.group(1)
    job = jobs.get(job_id)
    if not isinstance(job, dict):
        return None, None
    steps = job.get("steps")
    idx = int(m.group(2))
    if not isinstance(steps, list) or idx < 0 or idx >= len(steps):
        return None, None

    step_node = steps[idx]
    lc = getattr(step_node, "lc", None)
    if lc is None:
        return None, None
    start_line = int(lc.line) + 1
    if idx + 1 < len(steps):
        next_lc = getattr(steps[idx + 1], "lc", None)
        if next_lc is not None:
            return start_line, max(start_line, int(next_lc.line))
    # Last step in job: bound by next job if one follows
    job_keys = list(jobs.keys())
    j_idx = job_keys.index(job_id)
    if j_idx + 1 < len(job_keys):
        next_job_lc = getattr(jobs[job_keys[j_idx + 1]], "lc", None)
        if next_job_lc is not None:
            return start_line, max(start_line, int(next_job_lc.line))
    return start_line, max(start_line, total_lines)


def _load_findings(session: Session, execution_id: int | None) -> list[FindingRecord]:
    if execution_id is None:
        return []
    rows = session.scalars(
        select(Finding).where(Finding.execution_id == execution_id).order_by(Finding.id.asc())
    ).all()
    return [
        FindingRecord(
            id=f.id,
            rule_id=f.rule_id,
            mapped_class=f.mapped_class,
            file=f.file,
            line_start=f.line_start,
            line_end=f.line_end,
            message=f.message,
        )
        for f in rows
    ]


def _load_canonical_exec(
    session: Session, experiment_id: int, scanner_id: int, variant_id: int
) -> Execution | None:
    return session.scalars(
        select(Execution).where(
            Execution.experiment_id == experiment_id,
            Execution.scanner_id == scanner_id,
            Execution.variant_id == variant_id,
            Execution.is_canonical.is_(True),
        )
    ).first()


def _read_yaml_text(variant: Variant | None) -> str | None:
    if variant is None:
        return None
    if variant.storage_path:
        p = Path(variant.storage_path)
        if not p.is_absolute():
            p = Path(__file__).resolve().parents[3] / p
        if p.is_file():
            return p.read_bytes().decode("utf-8")
    return getattr(variant, "content", None)


def _changed_opcodes_enclosed_by_step(
    hardened_text: str,
    mutant_text: str,
    step_start: int,
    step_end: int,
) -> bool:
    """Return True iff hardened->mutant has >=1 change and every changed opcode lies in step."""
    h_lines = hardened_text.splitlines()
    m_lines = mutant_text.splitlines()
    sm = difflib.SequenceMatcher(None, h_lines, m_lines)
    saw_change = False
    n_mut = len(m_lines)
    for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        saw_change = True
        if j2 > j1:
            # 1-based inclusive line span in mutant for replace/insert
            r_start = j1 + 1
            r_end = j2
            if not (step_start <= r_start and r_end <= step_end):
                return False
        else:
            # Pure deletion at mutant boundary between j1 and j1+1
            if n_mut == 0:
                return False
            left_line = max(1, j1)
            right_line = min(n_mut, j1 + 1)
            in_left = step_start <= left_line <= step_end
            in_right = step_start <= right_line <= step_end
            if not (in_left or in_right):
                return False
    return saw_change


def resolve_whole_step_range(
    *,
    weakness_class: str,
    region: str,
    target_path: str,
    hardened_yaml_path: str | Path | None = None,
    mutant_yaml_path: str | Path | None = None,
    hardened_text: str | None = None,
    mutant_text: str | None = None,
) -> tuple[int | None, int | None]:
    """Resolve a unique enclosing YAML step range for whole_step matching (Approach D)."""
    if weakness_class == "privileged_triggers" or str(region).startswith("on / "):
        return None, None
    if not _STEP_TARGET_RE.match(target_path):
        return None, None

    if mutant_text is None and mutant_yaml_path is not None:
        mp = Path(mutant_yaml_path)
        if mp.is_file():
            mutant_text = mp.read_bytes().decode("utf-8")
    if hardened_text is None and hardened_yaml_path is not None:
        hp = Path(hardened_yaml_path)
        if hp.is_file():
            hardened_text = hp.read_bytes().decode("utf-8")
    if not mutant_text or hardened_text is None:
        return None, None

    if mutant_yaml_path is not None and Path(mutant_yaml_path).is_file():
        s_start, s_end = extract_step_range_from_yaml(mutant_yaml_path, target_path)
    else:
        # Fallback: extract step range from in-memory mutant_text via temp-free YAML parse
        import tempfile

        with tempfile.NamedTemporaryFile("w", suffix=".yml", encoding="utf-8") as tmp:
            tmp.write(mutant_text)
            tmp.flush()
            s_start, s_end = extract_step_range_from_yaml(tmp.name, target_path)

    if s_start is None or s_end is None:
        return None, None
    if not _changed_opcodes_enclosed_by_step(hardened_text, mutant_text, s_start, s_end):
        return None, None
    return s_start, s_end


def _case_ground_truth(session: Session, case: Case) -> CaseGroundTruth:
    step_range = (case.validation or {}).get("step_range")
    s_start: int | None = None
    s_end: int | None = None
    # Cross-region operators (e.g. T1/T2 spanning 'on' and a step) have no single-step boundary.
    if not str(case.region).startswith("on / ") and case.weakness_class != "privileged_triggers":
        if isinstance(step_range, dict) and "start" in step_range and "end" in step_range:
            s_start = int(step_range["start"])
            s_end = int(step_range["end"])
        else:
            hard_var = session.get(Variant, case.hardened_variant_id)
            mut_var = session.get(Variant, case.mutant_variant_id)
            s_start, s_end = resolve_whole_step_range(
                weakness_class=case.weakness_class,
                region=str(case.region),
                target_path=case.target_path,
                hardened_yaml_path=hard_var.storage_path if hard_var else None,
                mutant_yaml_path=mut_var.storage_path if mut_var else None,
                hardened_text=_read_yaml_text(hard_var),
                mutant_text=_read_yaml_text(mut_var),
            )

    return CaseGroundTruth(
        case_id=case.id,
        workflow_id=case.workflow_id,
        weakness_class=case.weakness_class,
        expected_file=case.expected_file,
        line_start=case.line_start,
        line_end=case.line_end,
        step_line_start=s_start,
        step_line_end=s_end,
    )


def run_matching_for_experiment(
    session: Session,
    *,
    experiment_id: int,
    tolerances: tuple[str, ...] = ALLOWED_TOLERANCES,
    scanner_id_filter: int | None = None,
    case_id_filter: int | None = None,
    weakness_class_filter: str | None = None,
    allowed_case_ids: Sequence[int] | None = None,
) -> list[MatchDecision]:
    """Deterministically match stored executions/findings and persist Match rows idempotently."""
    for tol in tolerances:
        if tol not in ALLOWED_TOLERANCES:
            raise ValueError(f"Unsupported tolerance: {tol}")

    exp = session.get(Experiment, experiment_id)
    if exp is None:
        raise KeyError(f"Unknown experiment_id: {experiment_id}")

    manifest: dict[str, Any] = exp.manifest or {}
    case_ids = [int(c) for c in (manifest.get("case_ids") or [])]
    scanner_ids = [int(s) for s in (manifest.get("scanner_ids") or [])]

    if allowed_case_ids is not None:
        allowed_set = {int(c) for c in allowed_case_ids}
        case_ids = [c for c in case_ids if c in allowed_set]
    if case_id_filter is not None:
        case_ids = [c for c in case_ids if c == case_id_filter]
    if scanner_id_filter is not None:
        scanner_ids = [s for s in scanner_ids if s == scanner_id_filter]

    decisions: list[MatchDecision] = []
    for cid in case_ids:
        case = session.get(Case, cid)
        if case is None or case.review_status != "accepted":
            continue
        if weakness_class_filter is not None and case.weakness_class != weakness_class_filter:
            continue
        gt = _case_ground_truth(session, case)

        for sid in scanner_ids:
            cap = session.get(Capability, (sid, case.weakness_class))
            cap_level = cap.level if cap is not None else None

            ex_m = _load_canonical_exec(session, experiment_id, sid, case.mutant_variant_id)
            ex_h = _load_canonical_exec(session, experiment_id, sid, case.hardened_variant_id)
            ex_t = _load_canonical_exec(session, experiment_id, sid, case.twin_variant_id)

            f_m = _load_findings(session, ex_m.id if ex_m else None)
            f_h = _load_findings(session, ex_h.id if ex_h else None)
            f_t = _load_findings(session, ex_t.id if ex_t else None)

            for tol in tolerances:
                try:
                    decision = evaluate_match(
                        case=gt,
                        scanner_id=sid,
                        capability_level=cap_level,
                        tolerance=tol,
                        mutant_exec_id=ex_m.id if ex_m else None,
                        mutant_status=ex_m.status if ex_m else None,
                        mutant_findings=f_m,
                        hardened_exec_id=ex_h.id if ex_h else None,
                        hardened_status=ex_h.status if ex_h else None,
                        hardened_findings=f_h,
                        twin_exec_id=ex_t.id if ex_t else None,
                        twin_status=ex_t.status if ex_t else None,
                        twin_findings=f_t,
                    )
                except StepBoundaryUnavailableError:
                    if len(tolerances) == 1:
                        raise
                    continue
                decisions.append(decision)

                existing = session.scalars(
                    select(Match).where(
                        Match.experiment_id == experiment_id,
                        Match.case_id == cid,
                        Match.scanner_id == sid,
                        Match.tolerance_used == tol,
                    )
                ).first()
                if existing is None:
                    session.add(
                        Match(
                            experiment_id=experiment_id,
                            case_id=cid,
                            scanner_id=sid,
                            outcome=decision.outcome,
                            tolerance_used=tol,
                            mutant_execution_id=decision.mutant_execution_id,
                            hardened_execution_id=decision.hardened_execution_id,
                            twin_execution_id=decision.twin_execution_id,
                            matched_finding_id=decision.matched_finding_id,
                            hardened_matching_finding_id=decision.hardened_matching_finding_id,
                            twin_matching_finding_id=decision.twin_matching_finding_id,
                        )
                    )
    session.flush()
    return decisions
