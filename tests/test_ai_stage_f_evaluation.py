"""Stage F deterministic evaluation: intent routing, metrics, retrieval, and RAG bounds."""

from __future__ import annotations

import json
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from gamut.ai.chat_context import validate_and_resolve_context
from gamut.ai.chat_schemas import ChatDashboardContext
from gamut.ai.indexer import index_retrieval_corpus
from gamut.ai.intent_router import classify_intent_deterministic
from gamut.ai.retrieval import (
    DEFAULT_RRF_K,
    MAX_RAG_CHUNKS,
    MAX_RAG_PROMPT_BYTES,
    RetrievalHit,
    RetrievalResult,
    build_rag_prompt_with_evidence,
    fuse_rrf,
    hybrid_search,
)
from gamut.db.models.execution import Finding
from gamut.db.models.ops import Experiment
from gamut.metrics.controls import compute_twin_control_pass
from gamut.metrics.recall import MatchObservation, compute_class_recall
from test_ai_stage_c_chat import _seed_sample_db

_FIXTURE_PATH = (
    Path(__file__).resolve().parent / "fixtures" / "ai_stage_f_evaluation_cases.json"
)


def _load_eval_cases() -> list[dict]:
    data = json.loads(_FIXTURE_PATH.read_text(encoding="utf-8"))
    return list(data["cases"])


def test_stage_f_intent_routing_and_context_evaluation(
    clean_tables: None,
    admin_engine,
    tmp_path: Path,
) -> None:
    """Evaluate deterministic intent routing and context conflict detection over 42 cases."""
    _ = clean_tables
    cases = _load_eval_cases()
    assert len(cases) == 42

    correct = 0
    latencies_ms: list[float] = []
    with Session(admin_engine) as db:
        ids = _seed_sample_db(db, tmp_path)
        finding_id = db.scalar(select(Finding.id))
        exp_id = db.scalar(select(Experiment.id))
        assert finding_id is not None and exp_id is not None

        for case in cases:
            raw_ctx = dict(case["dashboard_context"])
            has_upload_ids = bool(raw_ctx.pop("has_upload_ids", False))
            has_tok = bool(raw_ctx.pop("has_upload_session_token", False))
            raw_ctx.pop("external_consent", None)
            if "experiment_id" in raw_ctx:
                raw_ctx["experiment_id"] = exp_id
            if "workflow_id" in raw_ctx:
                raw_ctx["workflow_id"] = ids["wf_a"]
            if "case_id" in raw_ctx:
                raw_ctx["case_id"] = ids["case"]
            if "finding_id" in raw_ctx:
                raw_ctx["finding_id"] = finding_id

            q = case["input_question"]
            if case["evaluation_id"] == "EV-033":
                q = f"Explain workflow #{ids['wf_b']}"
            elif case["evaluation_id"] == "EV-034":
                q = f"Explain the mutation for case #{ids['case']}"
            elif case["evaluation_id"] == "EV-035":
                q = f"Explain finding #{finding_id}"
            elif case["evaluation_id"] == "EV-038":
                q = f"Explain workflow #{ids['wf_a']}."
            elif case["evaluation_id"] == "EV-039":
                q = f"Why did zizmor miss case #{ids['case']}?"

            ctx_model = ChatDashboardContext(**raw_ctx)

            t0 = time.perf_counter()
            resolved = validate_and_resolve_context(
                db,
                message=q,
                ctx=ctx_model,
                history=[],
            )
            if resolved.conflict_message:
                predicted = "clarification"
            elif has_upload_ids or has_tok:
                det = classify_intent_deterministic(q, resolved)
                predicted = "upload_analysis" if (has_upload_ids or det is None) else det
            else:
                predicted = classify_intent_deterministic(q, resolved)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

            assert predicted == case["expected_intent"], (
                f"{case['evaluation_id']} expected {case['expected_intent']}, got {predicted}"
            )
            correct += 1

    assert correct == len(cases)
    assert max(latencies_ms) < 500.0


def test_stage_f_deterministic_scientific_metrics() -> None:
    """Independently verify GAMuT deterministic recall, Wilson CI, and twin-control math."""
    # Controlled fixture: 8 correct_detection, 4 missed, 2 spurious_on_twin
    obs: list[MatchObservation] = []
    for cid in range(1, 9):
        obs.append(
            MatchObservation(
                case_id=cid,
                workflow_id=cid,
                scanner_id=1,
                weakness_class="injection",
                tolerance="lines_2",
                outcome="correct_detection",
            )
        )
    for cid in range(9, 13):
        obs.append(
            MatchObservation(
                case_id=cid,
                workflow_id=cid,
                scanner_id=1,
                weakness_class="injection",
                tolerance="lines_2",
                outcome="missed",
            )
        )
    for cid in range(13, 15):
        obs.append(
            MatchObservation(
                case_id=cid,
                workflow_id=cid,
                scanner_id=1,
                weakness_class="injection",
                tolerance="lines_2",
                outcome="spurious_on_twin",
            )
        )

    rec = compute_class_recall(
        obs, scanner_id=1, weakness_class="injection", tolerance="lines_2"
    )
    assert rec.tp == 8
    assert rec.denominator == 14
    assert rec.recall is not None
    assert abs(rec.recall - (8.0 / 14.0)) < 1e-9
    assert rec.wilson_95.lower is not None and rec.wilson_95.upper is not None
    assert 0.0 <= rec.wilson_95.lower < rec.recall < rec.wilson_95.upper <= 1.0

    ctrl = compute_twin_control_pass(
        obs, scanner_id=1, weakness_class="injection", tolerance="lines_2"
    )
    assert ctrl.passed == 12
    assert ctrl.denominator == 14
    assert ctrl.pass_rate is not None
    assert abs(ctrl.pass_rate - (12.0 / 14.0)) < 1e-9

    # Zero-denominator / empty edge case
    empty_rec = compute_class_recall(
        [], scanner_id=1, weakness_class="injection", tolerance="lines_2"
    )
    assert empty_rec.recall is None
    empty_ctrl = compute_twin_control_pass(
        [], scanner_id=1, weakness_class="injection", tolerance="lines_2"
    )
    assert empty_ctrl.pass_rate is None


def test_stage_f_retrieval_rrf_and_rag_prompt_bounds(
    clean_tables: None,
    admin_engine,
) -> None:
    """Verify RRF formula, deduplication, lexical search, and RAG chunk/byte limits."""
    _ = clean_tables

    def _hit(
        cid: str, *, fts_rank: int | None = None, semantic_rank: int | None = None
    ) -> RetrievalHit:
        return RetrievalHit(
            chunk_id=cid,
            source_type="documentation",
            source_id=cid,
            title=cid,
            section_path="sec",
            content=f"content {cid}",
            provenance="documentation",
            part=None,
            experiment_id=None,
            workflow_id=None,
            case_id=None,
            finding_id=None,
            scanner_id=None,
            route=None,
            fts_rank=fts_rank,
            semantic_rank=semantic_rank,
        )

    # Hand-calculated RRF: lex=[A(1), B(2), C(3)], sem=[B(1), D(2), A(3)], k=60
    fused = fuse_rrf(
        exact_hits=[],
        fts_hits=[_hit("A", fts_rank=1), _hit("B", fts_rank=2), _hit("C", fts_rank=3)],
        semantic_hits=[
            _hit("B", semantic_rank=1),
            _hit("D", semantic_rank=2),
            _hit("A", semantic_rank=3),
        ],
        rrf_k=DEFAULT_RRF_K,
        top_k=4,
    )
    assert [h.chunk_id for h in fused] == ["B", "A", "D", "C"]
    expected_b = 1.0 / (60 + 2) + 1.0 / (60 + 1)
    assert abs(fused[0].rrf_score - expected_b) < 1e-8

    # Prompt chunk & byte bounds
    many_hits = [
        RetrievalHit(
            chunk_id=f"doc:{i}",
            source_type="documentation",
            source_id=f"d{i}",
            title=f"Doc {i}",
            section_path="s",
            content=("x" * 7000) + f" token_{i}",
            provenance="documentation",
            part=None,
            experiment_id=None,
            workflow_id=None,
            case_id=None,
            finding_id=None,
            scanner_id=None,
            route=None,
        )
        for i in range(20)
    ]
    _sys, usr, allowed, visible = build_rag_prompt_with_evidence(
        question="Explain setup",
        retrieval=RetrievalResult(
            mode="lexical",
            hits=many_hits,
            exact_count=0,
            fts_count=len(many_hits),
            semantic_count=0,
            semantic_available=False,
            semantic_reason=None,
        ),
    )
    assert len(visible) <= MAX_RAG_CHUNKS
    assert len(allowed) == len(visible)
    assert len(usr.encode("utf-8")) <= MAX_RAG_PROMPT_BYTES + 1024

    # Real PostgreSQL documentation lexical retrieval
    with Session(admin_engine) as db:
        with db.begin():
            index_retrieval_corpus(
                db,
                include_docs=True,
                include_features=True,
                include_scanners=False,
                include_db_records=False,
                embedding_provider=None,
            )
        res = hybrid_search(
            db,
            query="PostgreSQL database setup",
            dashboard_id="guide",
            part="reference",
            embedding_provider=None,
        )
        assert res.mode == "lexical"
        assert len(res.hits) >= 1
        assert all(h.provenance in {"documentation", "app_feature"} for h in res.hits)
