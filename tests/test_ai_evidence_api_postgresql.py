"""Stage 1 live PostgreSQL integration and scientific-parity tests."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import func, select

from gamut.ai.evidence import (
    MAX_BUNDLE_BYTES,
    build_comparison_evidence,
    build_metrics_evidence,
)
from gamut.ai.evidence_api import (
    get_benchmark_overview,
    get_corpus_overview,
    get_scanner_class_matrix,
    get_scanner_disagreements,
    search_cases_or_findings,
)
from gamut.ai.prompts import MAX_PROMPT_BYTES, build_explain_prompts
from gamut.ai.schemas import ComparisonEvidenceContext, MetricsEvidenceContext
from gamut.api.part_a import get_part_a_disagreements, get_part_a_guide_summary
from gamut.db.engine import create_app_engine, make_session_factory
from gamut.db.models.execution import Finding
from gamut.db.models.scanner import Scanner
from gamut.db.models.workflow import Case, Workflow
from gamut.metrics.bootstrap import DEFAULT_BOOTSTRAP_REPLICATES
from gamut.metrics.service import compute_benchmark_metrics
from gamut.part_b.metrics import compute_part_b_metrics


def _open_live_ro_session():
    eng = create_app_engine()
    SessionFactory = make_session_factory(eng)
    db = SessionFactory()
    return eng, db


@pytest.mark.skipif(
    os.environ.get("GAMUT_LIVE_PG_TEST") != "1",
    reason="Live development PostgreSQL test runs only when GAMUT_LIVE_PG_TEST=1 (avoids conftest test-DB env override).",
)
def test_live_postgresql_evidence_compaction_and_parity() -> None:
    eng, db = _open_live_ro_session()
    try:
        wf_count = db.scalar(select(func.count(Workflow.id)))
        if not wf_count:
            pytest.skip("Live PostgreSQL database is empty.")

        before = (
            db.scalar(select(func.count(Workflow.id))),
            db.scalar(select(func.count(Case.id))),
            db.scalar(select(func.count(Finding.id))),
        )
        scanner_ids = [s.id for s in db.scalars(select(Scanner).order_by(Scanner.id.asc())).all()]
        assert len(scanner_ids) == 8

        # 1. All 4 mandatory bundle + prompt scenarios under limits
        for label, bundle in [
            ("metrics_a", build_metrics_evidence(db, MetricsEvidenceContext(scope="part_a", tolerance="overlap"))),
            ("metrics_b", build_metrics_evidence(db, MetricsEvidenceContext(scope="part_b"))),
            ("comp_a", build_comparison_evidence(db, ComparisonEvidenceContext(scope="part_a", scanner_ids=scanner_ids, tolerance="overlap"))),
            ("comp_b", build_comparison_evidence(db, ComparisonEvidenceContext(scope="part_b", scanner_ids=scanner_ids))),
        ]:
            bundle_bytes = len(bundle.model_dump_json().encode("utf-8"))
            _, user_prompt = build_explain_prompts(bundle)
            prompt_bytes = len(user_prompt.encode("utf-8"))
            assert bundle_bytes <= MAX_BUNDLE_BYTES, f"{label} exceeded MAX_BUNDLE_BYTES: {bundle_bytes}"
            assert prompt_bytes <= MAX_PROMPT_BYTES, f"{label} exceeded MAX_PROMPT_BYTES: {prompt_bytes}"

        # 2. Parity: get_benchmark_overview vs get_part_a_guide_summary + compute_benchmark_metrics
        ov = get_benchmark_overview(db, tolerance="overlap")
        guide = get_part_a_guide_summary(db)
        direct_a = compute_benchmark_metrics(
            db,
            experiment_id=ov.experiment.experiment_id,
            tolerance="overlap",
            replicates=DEFAULT_BOOTSTRAP_REPLICATES,
        )
        assert ov.workflow_count == guide["workflow_count"]
        assert ov.accepted_case_count == guide["accepted_case_count"]
        assert ov.scanner_count == len(guide["scanner_versions"])
        assert ov.execution_reliability.total_executions == direct_a["execution"]["attempted"]
        assert ov.execution_reliability.completed == direct_a["execution"]["completed"]

        # 3. Parity: get_scanner_class_matrix
        mat = get_scanner_class_matrix(db, experiment_id=ov.experiment.experiment_id, page=1, page_size=20)
        assert mat.pagination.total == len(direct_a["recall"])
        assert len(mat.cells) == 20
        assert mat.partial is True

        # 4. Parity: get_scanner_disagreements vs get_part_a_disagreements
        dis = get_scanner_disagreements(
            db, scope="part_a", scanner_a="zizmor", scanner_b="semgrep", experiment_id=ov.experiment.experiment_id
        )
        direct_dis = get_part_a_disagreements(
            db,
            scanner_a="zizmor",
            scanner_b="semgrep",
            tolerance="overlap",
            weakness_class=None,
            page=1,
            page_size=20,
        )
        assert dis.pagination.total == direct_dis["total"]

        # 5. Parity: get_corpus_overview vs compute_part_b_metrics
        corp = get_corpus_overview(db)
        direct_b = compute_part_b_metrics(db, experiment_id=corp.experiment.experiment_id)
        assert corp.total_workflows == direct_b["corpus_overview"]["total_workflows"]
        assert corp.eligible_workflows == direct_b["corpus_overview"]["eligible_workflows"]
        assert corp.scanner_count == len(direct_b["scanners"])

        # 6. Bounded search_cases_or_findings
        sr = search_cases_or_findings(db, scope="part_a", entity_kind="case", page=1, page_size=10)
        assert len(sr.items) <= 10
        assert sr.pagination.total == ov.accepted_case_count

        after = (
            db.scalar(select(func.count(Workflow.id))),
            db.scalar(select(func.count(Case.id))),
            db.scalar(select(func.count(Finding.id))),
        )
        assert before == after
    finally:
        db.close()
        eng.dispose()
