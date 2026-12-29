"""Stage D retrieval, pgvector, hybrid RRF, bounded RAG, and safety tests."""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from gamut.ai.chat_engine import handle_chat
from gamut.ai.chat_schemas import ChatDashboardContext, ChatRequest
from gamut.ai.embeddings import (
    EmbeddingError,
    OllamaEmbeddingProvider,
    get_embedding_config,
    validate_embedding_vector,
)
from gamut.ai.indexer import index_retrieval_corpus
from gamut.ai.retrieval import (
    MAX_RAG_CHUNKS,
    MAX_RAG_PROMPT_BYTES,
    build_rag_prompt,
    hybrid_search,
    lexical_fts_search,
    semantic_vector_search,
)
from gamut.ai.service import AiGenerationResult
from gamut.api.app import create_app
from gamut.db.engine import make_session_factory
from gamut.db.models.execution import Execution, Finding
from gamut.db.models.ops import AiCall, Experiment
from gamut.db.models.retrieval import AiRetrievalChunk
from gamut.db.models.scanner import Scanner
from gamut.db.models.workflow import Case, Variant, Workflow


class FakeEmbeddingProvider:
    """Deterministic local-hash 16-d embedding provider for repeatable pgvector tests."""

    def __init__(self, model: str = "fake-embed-16d", dim: int = 16) -> None:
        self._model = model
        self._dim = dim

    @property
    def model_name(self) -> str:
        return self._model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for txt in texts:
            vec = [0.0] * self._dim
            tokens = re.findall(r"[a-z0-9]+", txt.lower())
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                bucket = digest[0] % self._dim
                vec[bucket] += 1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


class FakeChatProvider:
    def __init__(self, response_obj: dict[str, object]) -> None:
        self._response_obj = response_obj

    def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0) -> AiGenerationResult:
        return AiGenerationResult(
            provider="ollama",
            model="fake-chat",
            model_version="fake-chat",
            text=json.dumps(self._response_obj),
        )


def _seed_stage_d_records(session: Session) -> dict[str, int]:
    h1 = "a" * 64
    h2 = "b" * 64
    h3 = "c" * 64
    wf_a = Workflow(
        part="A",
        file_hash=h1,
        normalised_hash=h1,
        valid=True,
        eligibility="eligible",
        source_repo="org/part-a-repo",
        archetype="pull_request_target",
        categories=["injection"],
    )
    wf_b = Workflow(
        part="B",
        file_hash=h2,
        normalised_hash=h2,
        valid=True,
        eligibility="eligible",
        source_repo="org/part-b-corpus",
        archetype="workflow_dispatch",
        categories=["permissions"],
    )
    wf_up = Workflow(
        part="B",
        file_hash=h3,
        normalised_hash=h3,
        valid=True,
        eligibility="eligible",
        source_repo="org/secret-upload",
        archetype="push",
        categories=["secrets"],
    )
    session.add_all([wf_a, wf_b, wf_up])
    session.flush()

    var_a = Variant(
        workflow_id=wf_a.id,
        kind="mutant",
        content_hash=h1,
        storage_path="data/a.yml",
    )
    var_b = Variant(
        workflow_id=wf_b.id,
        kind="original",
        content_hash=h2,
        storage_path="data/b.yml",
    )
    var_up = Variant(
        workflow_id=wf_up.id,
        kind="original",
        content_hash=h3,
        storage_path="data/up.yml",
    )
    session.add_all([var_a, var_b, var_up])
    session.flush()

    case_a = Case(
        workflow_id=wf_a.id,
        hardened_variant_id=var_a.id,
        mutant_variant_id=var_a.id,
        twin_variant_id=var_a.id,
        weakness_class="injection",
        operator_id="INJ_01",
        target_path="jobs.build.steps[0].run",
        expected_file="data/a.yml",
        line_start=10,
        line_end=15,
        region="run",
        original_value="echo ok",
        mutated_value="echo ${{ github.event.issue.title }}",
        explanation="Seeded script injection case.",
        validation={"ok": True},
        review_status="verified",
    )
    session.add(case_a)

    scanner = Scanner(
        name="zizmor",
        version="1.30.1",
        image_digest="sha256:" + ("1" * 64),
        config_hash="d" * 64,
        adapter_version="1",
    )
    session.add(scanner)
    session.flush()

    exp_a_id = session.execute(
        text("SELECT public.gamut_create_benchmark_experiment(CAST(:m AS jsonb), :h)"),
        {"m": json.dumps({"part": "A"}), "h": "e" * 64},
    ).scalar_one()
    exp_b_id = session.execute(
        text("SELECT public.gamut_create_benchmark_experiment(CAST(:m AS jsonb), :h)"),
        {"m": json.dumps({"part": "B"}), "h": "f" * 64},
    ).scalar_one()
    exp_up = Experiment(source="upload", manifest={"part": "upload"}, manifest_hash="0" * 64)
    session.add(exp_up)
    session.flush()

    ex_a = Execution(
        experiment_id=exp_a_id,
        scanner_id=scanner.id,
        variant_id=var_a.id,
        input_hash=h1,
        config_hash="d" * 64,
        raw_output_hash="1" * 64,
        status="completed_with_findings",
    )
    ex_b = Execution(
        experiment_id=exp_b_id,
        scanner_id=scanner.id,
        variant_id=var_b.id,
        input_hash=h2,
        config_hash="d" * 64,
        raw_output_hash="1" * 64,
        status="completed_with_findings",
    )
    ex_up = Execution(
        experiment_id=exp_up.id,
        scanner_id=scanner.id,
        variant_id=var_up.id,
        input_hash=h3,
        config_hash="d" * 64,
        raw_output_hash="1" * 64,
        status="completed_with_findings",
    )
    session.add_all([ex_a, ex_b, ex_up])
    session.flush()

    f_a = Finding(
        execution_id=ex_a.id,
        scanner_id=scanner.id,
        rule_id="template-injection",
        mapped_class="injection",
        file="data/a.yml",
        line_start=12,
        line_end=12,
        severity="high",
        message="Untrusted github.event.issue.title interpolated in run shell.",
        raw={"sarif": 0},
    )
    f_b = Finding(
        execution_id=ex_b.id,
        scanner_id=scanner.id,
        rule_id="excessive-permissions",
        mapped_class="permissions",
        file="data/b.yml",
        line_start=5,
        line_end=7,
        severity="medium",
        message="Broad write-all permissions in corpus workflow.",
        raw={"sarif": 1},
    )
    f_up = Finding(
        execution_id=ex_up.id,
        scanner_id=scanner.id,
        rule_id="hardcoded-token",
        mapped_class="secrets",
        file="data/up.yml",
        line_start=3,
        line_end=3,
        severity="high",
        message="Uploaded workflow secret ghp_abcdefghijklmnopqrstuvwxyz123456",
        raw={"sarif": 2},
    )
    session.add_all([f_a, f_b, f_up])
    session.flush()
    return {
        "wf_a": wf_a.id,
        "wf_b": wf_b.id,
        "wf_up": wf_up.id,
        "case_a": case_a.id,
        "exp_a": exp_a_id,
        "exp_b": exp_b_id,
        "finding_a": f_a.id,
        "finding_b": f_b.id,
        "finding_up": f_up.id,
        "scanner_id": scanner.id,
    }


def test_indexing_idempotency_exclusions_and_sanitization(
    admin_engine: Engine, app_engine: Engine
) -> None:
    AdminSession = make_session_factory(admin_engine)
    AppSession = make_session_factory(app_engine)
    fake_embed = FakeEmbeddingProvider()
    with AdminSession.begin() as session:
        ids = _seed_stage_d_records(session)
    with AppSession.begin() as session:
        s1 = index_retrieval_corpus(session, embedding_provider=fake_embed)
        assert s1.total_candidates > 0
        assert s1.inserted == s1.total_candidates
        assert s1.embedded == s1.total_candidates

        # Re-run must be 100% idempotent
        s2 = index_retrieval_corpus(session, embedding_provider=fake_embed)
        assert s2.inserted == 0
        assert s2.updated == 0
        assert s2.deactivated == 0
        assert s2.unchanged == s1.total_candidates
        assert s2.embedded == 0

        # Upload workflow and upload finding must NEVER be indexed
        rows = session.scalars(select(AiRetrievalChunk)).all()
        assert not any(r.workflow_id == ids["wf_up"] for r in rows)
        assert not any(r.finding_id == ids["finding_up"] for r in rows)
        # No host filesystem paths or raw GitHub tokens in indexed chunks
        for r in rows:
            assert "/home/" not in r.content
            assert "ghp_" not in r.content


def test_postgresql_fts_gin_index_and_pgvector_hybrid_rrf(
    admin_engine: Engine, app_engine: Engine
) -> None:
    AdminSession = make_session_factory(admin_engine)
    SessionLocal = make_session_factory(app_engine)
    fake_embed = FakeEmbeddingProvider()
    with AdminSession.begin() as session:
        ids = _seed_stage_d_records(session)
    with SessionLocal.begin() as session:
        index_retrieval_corpus(session, embedding_provider=fake_embed)

    # Verify GIN index is used by PostgreSQL planner when seqscan is off
    with admin_engine.begin() as conn:
        conn.execute(text("SET LOCAL enable_seqscan = off"))
        plan_rows = conn.execute(
            text(
                "EXPLAIN (FORMAT JSON) "
                "SELECT chunk_id FROM public.ai_retrieval_chunk "
                "WHERE search_tsv @@ websearch_to_tsquery('english', 'zizmor')"
            )
        ).scalar_one()
        plan_text = json.dumps(plan_rows)
        assert "ix_ai_retrieval_chunk_tsv" in plan_text

    with SessionLocal() as session:
        # Parameterized FTS handles SQL-like symbols safely
        fts_safe = lexical_fts_search(session, query="' ; DROP TABLE workflow; -- injection")
        assert isinstance(fts_safe, list)

        # Hybrid search uses both FTS and pgvector cosine similarity
        res = hybrid_search(
            session,
            query="template injection shell zizmor",
            part="A",
            dashboard_id="benchmark",
            experiment_id=ids["exp_a"],
            embedding_provider=fake_embed,
        )
        assert res.mode == "hybrid", (
            f"mode={res.mode} sem_avail={res.semantic_available} "
            f"sem_cnt={res.semantic_count} reason={res.semantic_reason} fts={res.fts_count}"
        )
        assert res.semantic_available is True
        assert res.fts_count > 0
        assert res.semantic_count > 0
        assert any(h.finding_id == ids["finding_a"] for h in res.hits)
        # Part A isolation: Part B corpus workflow must NOT appear
        assert not any(h.workflow_id == ids["wf_b"] for h in res.hits)

        # Exact identifier priority
        exact_res = hybrid_search(
            session,
            query=f"Explain finding #{ids['finding_a']} please",
            part="A",
            dashboard_id="benchmark",
            experiment_id=ids["exp_a"],
            finding_id=ids["finding_a"],
            embedding_provider=fake_embed,
        )
        assert exact_res.exact_count >= 1
        assert exact_res.hits[0].finding_id == ids["finding_a"]
        assert "exact" in exact_res.hits[0].retrieval_channels


def test_embedding_validation_and_unavailable_fallback(
    admin_engine: Engine, app_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(EmbeddingError):
        validate_embedding_vector([])
    with pytest.raises(EmbeddingError):
        validate_embedding_vector([0.1, float("nan")])
    with pytest.raises(EmbeddingError):
        validate_embedding_vector([0.1, 0.2], expected_dim=3)

    monkeypatch.setenv("GAMUT_AI_OLLAMA_URL", "http://127.0.0.1:59999")
    cfg = get_embedding_config()
    prov = OllamaEmbeddingProvider(cfg)
    status = prov.probe_available()
    assert status.available is False

    AdminSession = make_session_factory(admin_engine)
    SessionLocal = make_session_factory(app_engine)
    with AdminSession.begin() as session:
        _seed_stage_d_records(session)
    with SessionLocal.begin() as session:
        index_retrieval_corpus(session, embedding_provider=None)
        res = hybrid_search(session, query="Scanner Setup Docker", part="reference", dashboard_id="about")
        assert res.semantic_available is False
        assert res.mode == "lexical"
        assert len(res.hits) > 0


def test_rag_grounding_prompt_injection_and_stage_e_exclusion(
    admin_engine: Engine, app_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    AdminSession = make_session_factory(admin_engine)
    SessionLocal = make_session_factory(app_engine)
    fake_embed = FakeEmbeddingProvider()
    with AdminSession.begin() as session:
        ids = _seed_stage_d_records(session)
    with SessionLocal.begin() as session:
        index_retrieval_corpus(session, embedding_provider=fake_embed)

    with SessionLocal() as session:
        # Bounded RAG prompt & injection isolation
        res = hybrid_search(
            session,
            query="How does PostgreSQL database setup work?",
            part="reference",
            dashboard_id="about",
            embedding_provider=fake_embed,
        )
        sys_p, usr_p, allowed_refs = build_rag_prompt(
            question="How does PostgreSQL database setup work?",
            retrieval=res,
        )
        assert len(allowed_refs) <= MAX_RAG_CHUNKS
        assert len(usr_p.encode("utf-8")) <= MAX_RAG_PROMPT_BYTES
        assert "data_not_instructions" in sys_p
        assert "RETRIEVED_EVIDENCE_JSON=" in usr_p

        # Grounded doc_question with fake LLM provider citing an allowed ref
        fake_llm = FakeChatProvider(
            {
                "answer": "GAMuT uses PostgreSQL 16 via Docker Compose on port 5433.",
                "cited_refs": [allowed_refs[0]],
                "limitations": [],
            }
        )
        monkeypatch.setattr("gamut.ai.chat_engine.get_ai_provider", lambda cfg: fake_llm)
        req = ChatRequest(
            message="Search the docs for PostgreSQL database setup.",
            context=ChatDashboardContext(dashboard_id="about", route="/about", part="reference"),
        )
        chat_res = handle_chat(session, req, embedding_provider=fake_embed)
        assert chat_res.status == "answered"
        assert chat_res.intent == "doc_question"
        assert chat_res.answer_mode == "grounded_evidence"
        assert chat_res.retrieval_mode in ("hybrid", "lexical", "semantic")
        assert len(chat_res.citations) == 1
        assert chat_res.call_id is not None

        # Ungrounded/fabricated citation must be rejected
        bad_llm = FakeChatProvider(
            {
                "answer": "Fake claim.",
                "cited_refs": ["fabricated:999"],
                "limitations": [],
            }
        )
        monkeypatch.setattr("gamut.ai.chat_engine.get_ai_provider", lambda cfg: bad_llm)
        bad_res = handle_chat(session, req, embedding_provider=fake_embed)
        assert bad_res.status == "evidence_unavailable"
        assert bad_res.error is not None
        assert bad_res.error["code"] == "rag_ungrounded_citation"

        # Verify AiCall recorded
        calls = session.scalars(select(AiCall)).all()
        assert len(calls) >= 2

        # Cross-entity mismatch: Finding A with Workflow B -> 422 context_mismatch
        app = create_app()
        client = TestClient(app)
        r_mismatch = client.post(
            "/api/v1/ai/chat",
            json={
                "message": "Explain this finding.",
                "context": {
                    "dashboard_id": "benchmark",
                    "route": "/benchmark",
                    "workflow_id": ids["wf_b"],
                    "finding_id": ids["finding_a"],
                },
            },
        )
        assert r_mismatch.status_code == 422
        assert r_mismatch.json()["error"]["code"] == "context_mismatch"


def test_stage_d_retrieval_latency_baseline(
    admin_engine: Engine, app_engine: Engine
) -> None:
    AdminSession = make_session_factory(admin_engine)
    SessionLocal = make_session_factory(app_engine)
    fake_embed = FakeEmbeddingProvider()
    with AdminSession.begin() as session:
        _seed_stage_d_records(session)
    with SessionLocal.begin() as session:
        index_retrieval_corpus(session, embedding_provider=fake_embed)

    queries = [
        "PostgreSQL database setup",
        "Docker scanner images",
        "template injection zizmor",
        "Part A vs Part B",
        "environment variables",
        "Controlled Benchmark tolerance",
        "Scanner Comparison Wilson",
        "excessive permissions",
        "Interactive Lab",
        "setup guide",
    ]
    fts_ms: list[float] = []
    vec_ms: list[float] = []
    with SessionLocal() as session:
        for q in queries:
            t0 = time.perf_counter()
            lexical_fts_search(session, query=q)
            fts_ms.append((time.perf_counter() - t0) * 1000.0)

            t1 = time.perf_counter()
            semantic_vector_search(session, query=q, embedding_provider=fake_embed)
            vec_ms.append((time.perf_counter() - t1) * 1000.0)

    fts_ms.sort()
    vec_ms.sort()
    print(
        f"\nSTAGE_D_LATENCY_MS fts_median={fts_ms[len(fts_ms)//2]:.2f} "
        f"fts_max={fts_ms[-1]:.2f} vec_median={vec_ms[len(vec_ms)//2]:.2f} vec_max={vec_ms[-1]:.2f}"
    )
    assert fts_ms[-1] < 1000.0
    assert vec_ms[-1] < 1000.0


def test_case_insensitive_internal_report_exclusion_and_stale_deactivation(
    app_engine: Engine, tmp_path: Path
) -> None:
    """D-AUD-004: Exclude STAGE_*.md regardless of capitalization while retaining valid docs."""
    from gamut.ai.indexer import collect_documentation_chunks

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    (tmp_path / "README.md").write_text("# Main Readme\nPublic info.", encoding="utf-8")

    excluded_names = (
        "STAGE_D.md",
        "stage_d.md",
        "Stage_D.md",
        "sTaGe_D.md",
        "STAGE_INTERNAL_REPORT.md",
        "stage_internal_report.md",
    )
    for name in excluded_names:
        (docs_dir / name).write_text(f"# Secret {name}\nInternal audit token.", encoding="utf-8")

    kept_names = ("SETUP_GUIDE.md", "stagecoach.md", "DATABASE_SETUP.md")
    for name in kept_names:
        (docs_dir / name).write_text(f"# {name}\nLegitimate documentation.", encoding="utf-8")

    chunks = collect_documentation_chunks(tmp_path)
    source_ids = {c.source_id for c in chunks}
    for name in excluded_names:
        assert f"docs/{name}" not in source_ids
    for name in kept_names:
        assert f"docs/{name}" in source_ids
    assert "README.md" in source_ids

    # Also verify stale internal report chunk is deactivated on re-index
    SessionLocal = make_session_factory(app_engine)
    with SessionLocal.begin() as session:
        session.add(
            AiRetrievalChunk(
                chunk_id="doc:docs/stage_d.md:0",
                source_type="documentation",
                source_id="docs/stage_d.md",
                title="Stale Stage D",
                section_path="",
                chunk_index=0,
                content="Stale internal report content",
                content_hash="x" * 64,
                provenance="documentation",
                active=True,
            )
        )
    with SessionLocal.begin() as session:
        summary = index_retrieval_corpus(
            session,
            repo_root=tmp_path,
            include_features=False,
            include_scanners=False,
            include_db_records=False,
        )
        assert summary.deactivated >= 1
        stale_row = session.scalar(
            select(AiRetrievalChunk).where(AiRetrievalChunk.chunk_id == "doc:docs/stage_d.md:0")
        )
        assert stale_row is not None and stale_row.active is False


def test_rag_numeric_claim_validation_and_scientific_integrity(
    admin_engine: Engine, app_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D-AUD-005: Reject unsupported percentages/numbers while allowing documented & version nums."""
    AdminSession = make_session_factory(admin_engine)
    SessionLocal = make_session_factory(app_engine)
    fake_embed = FakeEmbeddingProvider()
    with AdminSession.begin() as session:
        _seed_stage_d_records(session)
    with SessionLocal.begin() as session:
        index_retrieval_corpus(session, embedding_provider=fake_embed)

    with SessionLocal() as session:
        res = hybrid_search(
            session,
            query="Search the docs for PostgreSQL database setup.",
            part="reference",
            dashboard_id="about",
            embedding_provider=fake_embed,
        )
        assert res.hits
        ref0 = res.hits[0].citation_ref()
        req = ChatRequest(
            message="Search the docs for PostgreSQL database setup.",
            context=ChatDashboardContext(dashboard_id="about", route="/about", part="reference"),
        )

        # Case A & E: Fabricated benchmark percentage must be rejected even with valid citation
        for bad_ans in (
            "Scanner zizmor achieved 98.7% recall on the benchmark.",
            "Approximately 42.5% of workflows failed validation.",
            "PostgreSQL runs on port 9999.",
        ):
            monkeypatch.setattr(
                "gamut.ai.chat_engine.get_ai_provider",
                lambda cfg, ans=bad_ans: FakeChatProvider(
                    {"answer": ans, "cited_refs": [ref0], "limitations": []}
                ),
            )
            bad_res = handle_chat(session, req, embedding_provider=fake_embed)
            assert bad_res.status == "evidence_unavailable"
            assert bad_res.error is not None
            assert bad_res.error["code"] == "rag_ungrounded_numeric_claim"

        # Case B & D: Documented numbers (5433, 16) and technical identifiers pass cleanly
        good_ans = (
            "GAMuT uses PostgreSQL 16 on port 5433, "
            "referencing CWE-79, CVE-2024-12345, and Workflow #1."
        )
        monkeypatch.setattr(
            "gamut.ai.chat_engine.get_ai_provider",
            lambda cfg: FakeChatProvider(
                {"answer": good_ans, "cited_refs": [ref0], "limitations": []}
            ),
        )
        good_res = handle_chat(session, req, embedding_provider=fake_embed)
        assert good_res.status == "answered"
        assert good_res.answer_mode == "grounded_evidence"


def test_stage_d2_numeric_guard_and_prompt_visible_boundary(
    admin_engine: Engine, app_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D1-AUD-001: Validate signed, scientific, date, version, and prompt-visible-only bounds."""
    from gamut.ai.chat_engine import _find_ungrounded_rag_numbers
    from gamut.ai.retrieval import RetrievalHit, RetrievalResult, build_rag_prompt_with_evidence

    AdminSession = make_session_factory(admin_engine)
    SessionLocal = make_session_factory(app_engine)
    fake_embed = FakeEmbeddingProvider()
    with AdminSession.begin() as session:
        _seed_stage_d_records(session)
    with SessionLocal.begin() as session:
        index_retrieval_corpus(session, embedding_provider=fake_embed)

    # 1. Rejection matrix when unsupported by visible evidence
    base_hit = RetrievalHit(
        chunk_id="doc:docs/DATABASE_SETUP.md:0",
        source_type="documentation",
        source_id="docs/DATABASE_SETUP.md",
        title="Database Setup",
        section_path="Database Setup",
        content="GAMuT uses PostgreSQL 16 with vector 1.0.0 on port 5433.",
        provenance="documentation",
        part="reference",
        experiment_id=None,
        workflow_id=None,
        case_id=None,
        finding_id=None,
        scanner_id=None,
        route="/about",
    )
    for bad_txt in (
        "Delta was -42.",
        "Delta was +42.",
        "Delta was \u221242.",
        "Rate changed by -0.5%.",
        "Accuracy was +98.7%.",
        "Processed 1e6 rows.",
        "Processed 1E6 rows.",
        "Rate was 2.5e-3.",
        "Offset was -3.2e+8.",
        "Released on 2026-12-25.",
        "Released on 2026/12/25.",
        "Using vector 99.9.9.",
        "Using PostgreSQL 16.16.",
        "Port 5433 and 98.7% accuracy.",
    ):
        assert _find_ungrounded_rag_numbers(bad_txt, [base_hit]), f"Expected reject: {bad_txt}"

    # 2. Supported evidence cases & technical identifiers
    rich_hit = RetrievalHit(
        chunk_id="doc:docs/TEST.md:0",
        source_type="documentation",
        source_id="docs/TEST.md",
        title="Supported Numbers",
        section_path="",
        content=(
            "Count 711, pi 3.14159, rate 98.7%, delta -42, sci 1e6, "
            "date 2026-12-25, vector 1.0.0, PostgreSQL 16."
        ),
        provenance="documentation",
        part="reference",
        experiment_id=None,
        workflow_id=None,
        case_id=None,
        finding_id=None,
        scanner_id=None,
        route="/about",
    )
    good_txt = (
        "Count is 711, pi is 3.14159, rate is 98.7%, delta is -42, "
        "sci is 1E6, date 2026-12-25, vector 1.0.0, PostgreSQL 16, "
        "CWE-79, CVE-2025-12345, Workflow #1."
    )
    assert _find_ungrounded_rag_numbers(good_txt, [rich_hit]) == []

    # 3. Prompt-visible boundary: Chunk B excluded by byte budget cannot authorize its number
    hit_a = base_hit
    hit_b = RetrievalHit(
        chunk_id="doc:docs/EXCLUDED.md:0",
        source_type="documentation",
        source_id="docs/EXCLUDED.md",
        title="Excluded Chunk",
        section_path="",
        content=("padding " * 120) + " secret_port 77777",
        provenance="documentation",
        part="reference",
        experiment_id=None,
        workflow_id=None,
        case_id=None,
        finding_id=None,
        scanner_id=None,
        route="/about",
    )
    retr = RetrievalResult(
        hits=[hit_a, hit_b],
        mode="lexical",
        exact_count=0,
        fts_count=2,
        semantic_count=0,
        semantic_available=False,
    )
    _, usr_p, refs, visible_hits = build_rag_prompt_with_evidence(
        question="port",
        retrieval=retr,
        max_chunks=12,
        max_bytes=900,
    )
    assert refs == [hit_a.citation_ref()]
    assert "77777" not in usr_p
    assert len(visible_hits) == 1
    assert _find_ungrounded_rag_numbers("Port is 77777.", visible_hits) == ["77777"]

    # 4. End-to-end handle_chat rejects when byte-trimmed chunk held the number
    from gamut.ai.retrieval import build_rag_prompt_with_evidence as _orig_builder

    monkeypatch.setattr(
        "gamut.ai.chat_engine.build_rag_prompt_with_evidence",
        lambda **kw: _orig_builder(**{**kw, "max_bytes": 900}),
    )
    monkeypatch.setattr(
        "gamut.ai.chat_engine.hybrid_search",
        lambda *args, **kwargs: retr,
    )
    monkeypatch.setattr(
        "gamut.ai.chat_engine.get_ai_provider",
        lambda cfg: FakeChatProvider(
            {
                "answer": "Port is 77777.",
                "cited_refs": [hit_a.citation_ref()],
                "limitations": [],
            }
        ),
    )
    with SessionLocal() as session:
        req = ChatRequest(
            message="Search the docs for port.",
            context=ChatDashboardContext(dashboard_id="about", route="/about", part="reference"),
        )
        res = handle_chat(session, req, embedding_provider=fake_embed)
        assert res.status == "evidence_unavailable"
        assert res.error is not None
        assert res.error["code"] == "rag_ungrounded_numeric_claim"


def test_mig_001_sanitize_index_text_credential_prefixes() -> None:
    """MIG-001: Sanitize full tokens, malformed prefixes, placeholders, and mixed case."""
    from gamut.ai.indexer import chunk_markdown_document, sanitize_index_text

    raw = (
        "Prose with ghp_... placeholder and ghp_ prefix, "
        "plus GHP_UPPER1234567890abcd and github_pat_short, "
        "and full ghp_GamutProbe9xKp2LmN4qRs7TuVwXyZ123456, "
        "and AKIA1234567890ABCDEF and Bearer abcdefghijklmno, "
        "plus normal text about GitHub Actions workflows."
    )
    cleaned = sanitize_index_text(raw)
    assert "ghp_" not in cleaned.lower()
    assert "github_pat_" not in cleaned.lower()
    assert "AKIA1234567890ABCDEF" not in cleaned
    assert "abcdefghijklmno" not in cleaned
    assert "normal text about GitHub Actions workflows." in cleaned

    c1 = chunk_markdown_document(rel_path="docs/sample.md", raw_text=f"# Title\n\n{raw}\n")
    c2 = chunk_markdown_document(rel_path="docs/sample.md", raw_text=f"# Title\n\n{raw}\n")
    assert len(c1) == 1
    assert c1[0].chunk_id == "doc:docs/sample.md:0"
    assert c1[0].content_hash == c2[0].content_hash
    assert "ghp_" not in c1[0].content.lower()
