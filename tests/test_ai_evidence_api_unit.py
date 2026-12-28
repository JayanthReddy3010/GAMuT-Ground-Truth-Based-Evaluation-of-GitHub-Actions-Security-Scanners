"""Stage 1 unit, compaction, contract, security, and seeded DB tests for Evidence API."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from gamut.ai.evidence import MAX_BUNDLE_BYTES, retrieve_evidence
from gamut.ai.evidence_api import (
    get_benchmark_overview,
    get_corpus_overview,
    get_scanner_class_matrix,
    get_scanner_disagreements,
    search_cases_or_findings,
)
from gamut.ai.evidence_compaction import (
    COMPACT_EVIDENCE_ITEM_BUDGET_BYTES,
    compact_comparison_payload,
    compact_part_a_metrics,
    compact_part_b_metrics,
    serialized_utf8_bytes,
)
from gamut.ai.evidence_contracts import (
    BenchmarkOverviewRequest,
    CorpusOverviewRequest,
    ScannerClassMatrixRequest,
    ScannerDisagreementsRequest,
    SearchCasesOrFindingsRequest,
)
from gamut.ai.prompts import MAX_PROMPT_BYTES, build_explain_prompts
from gamut.ai.schemas import EvidenceError
from gamut.db.models.execution import Execution, Finding, Match
from gamut.db.models.ops import Experiment
from gamut.db.models.scanner import Capability, Scanner
from gamut.db.models.workflow import Case, Variant, Workflow
from gamut.metrics.bootstrap import DEFAULT_BOOTSTRAP_REPLICATES
from gamut.metrics.service import compute_benchmark_metrics
from gamut.part_b.metrics import compute_part_b_metrics


def _seed_stage1_db(db: Session, tmp_path: Path) -> dict[str, int]:
    sc1 = Scanner(
        name="zizmor",
        version="1.0.0",
        image_digest="sha256:1",
        config_hash="c1",
        adapter_version="1.0.0",
    )
    sc2 = Scanner(
        name="semgrep",
        version="1.0.0",
        image_digest="sha256:2",
        config_hash="c2",
        adapter_version="1.0.0",
    )
    sc3 = Scanner(
        name="actionlint",
        version="1.0.0",
        image_digest="sha256:3",
        config_hash="c3",
        adapter_version="1.0.0",
    )
    db.add_all([sc1, sc2, sc3])
    db.flush()

    db.add_all(
        [
            Capability(
                scanner_id=sc1.id,
                weakness_class="injection",
                level="yes",
                rule_ids=["r1"],
                evidence_ref="docs/cap1.md",
            ),
            Capability(
                scanner_id=sc2.id,
                weakness_class="injection",
                level="yes",
                rule_ids=["r2"],
                evidence_ref="docs/cap2.md",
            ),
            Capability(
                scanner_id=sc3.id,
                weakness_class="injection",
                level="no",
                rule_ids=[],
                evidence_ref="docs/cap3.md",
            ),
        ]
    )

    wf_a = Workflow(
        part="A",
        dataset_id="v2",
        source_repo="org/repo-a",
        path=".github/workflows/ci.yml",
        commit_sha="a" * 40,
        licence="MIT",
        file_hash="ha1",
        normalised_hash="na1",
        valid=True,
    )
    wf_b = Workflow(
        part="B",
        dataset_id="corpus-v1",
        source_repo="org/repo-b",
        path=".github/workflows/b.yml",
        commit_sha="b" * 40,
        licence="MIT",
        file_hash="hb1",
        normalised_hash="nb1",
        valid=True,
    )
    wf_u = Workflow(
        part="upload",
        dataset_id="upload",
        source_repo=None,
        path="upload.yml",
        commit_sha="u" * 40,
        licence=None,
        file_hash="hu1",
        normalised_hash="nu1",
        valid=True,
    )
    db.add_all([wf_a, wf_b, wf_u])
    db.flush()

    p_h = tmp_path / "h.yml"
    p_m = tmp_path / "m.yml"
    p_t = tmp_path / "t.yml"
    p_b = tmp_path / "b.yml"
    p_u = tmp_path / "u.yml"
    for p in (p_h, p_m, p_t, p_b, p_u):
        p.write_text("on: push\n", encoding="utf-8")

    v_h = Variant(workflow_id=wf_a.id, kind="hardened", storage_path=str(p_h), content_hash="1" * 16)
    v_m = Variant(workflow_id=wf_a.id, kind="mutant", storage_path=str(p_m), content_hash="2" * 16)
    v_t = Variant(workflow_id=wf_a.id, kind="twin", storage_path=str(p_t), content_hash="3" * 16)
    v_b = Variant(workflow_id=wf_b.id, kind="original", storage_path=str(p_b), content_hash="4" * 16)
    v_u = Variant(workflow_id=wf_u.id, kind="original", storage_path=str(p_u), content_hash="5" * 16)
    db.add_all([v_h, v_m, v_t, v_b, v_u])
    db.flush()

    case_a = Case(
        workflow_id=wf_a.id,
        hardened_variant_id=v_h.id,
        mutant_variant_id=v_m.id,
        twin_variant_id=v_t.id,
        weakness_class="injection",
        operator_id="INJ-01",
        target_path="jobs.t.steps[0].run",
        expected_file=".github/workflows/ci.yml",
        line_start=1,
        line_end=1,
        region="jobs.t.steps[0]",
        original_value="echo ok",
        mutated_value="echo ${{ github.event.pull_request.title }}",
        explanation="Seeded injection",
        validation={"valid": True},
        review_status="accepted",
    )
    db.add(case_a)
    db.flush()

    exp_a_id = int(
        db.execute(
            text("SELECT public.gamut_create_benchmark_experiment(CAST(:m AS jsonb), :h)"),
            {
                "m": json.dumps(
                    {"part": "A", "scanner_ids": [sc1.id, sc2.id, sc3.id], "case_ids": [case_a.id]}
                ),
                "h": "m" * 64,
            },
        ).scalar_one()
    )
    exp_b_id = int(
        db.execute(
            text("SELECT public.gamut_create_benchmark_experiment(CAST(:m AS jsonb), :h)"),
            {
                "m": json.dumps({"part": "B", "scanner_ids": [sc1.id, sc2.id]}),
                "h": "n" * 64,
            },
        ).scalar_one()
    )
    exp_u = Experiment(
        source="upload",
        manifest={"upload_id": 99},
        manifest_hash="o" * 64,
    )
    db.add(exp_u)
    db.flush()

    ex_m1 = Execution(
        experiment_id=exp_a_id,
        variant_id=v_m.id,
        scanner_id=sc1.id,
        attempt_number=1,
        input_hash="i1",
        config_hash="c1",
        files_analysed=1,
        status="completed_with_findings",
        raw_output_hash="r1",
        runtime_ms=120,
        is_canonical=True,
    )
    ex_h1 = Execution(
        experiment_id=exp_a_id,
        variant_id=v_h.id,
        scanner_id=sc1.id,
        attempt_number=1,
        input_hash="i2",
        config_hash="c1",
        files_analysed=1,
        status="completed_zero_findings",
        raw_output_hash="r2",
        runtime_ms=90,
        is_canonical=True,
    )
    ex_t1 = Execution(
        experiment_id=exp_a_id,
        variant_id=v_t.id,
        scanner_id=sc1.id,
        attempt_number=1,
        input_hash="i3",
        config_hash="c1",
        files_analysed=1,
        status="completed_zero_findings",
        raw_output_hash="r3",
        runtime_ms=80,
        is_canonical=True,
    )
    ex_m2 = Execution(
        experiment_id=exp_a_id,
        variant_id=v_m.id,
        scanner_id=sc2.id,
        attempt_number=1,
        input_hash="i4",
        config_hash="c2",
        files_analysed=1,
        status="completed_zero_findings",
        raw_output_hash="r4",
        runtime_ms=110,
        is_canonical=True,
    )
    ex_h2 = Execution(
        experiment_id=exp_a_id,
        variant_id=v_h.id,
        scanner_id=sc2.id,
        attempt_number=1,
        input_hash="i2",
        config_hash="c2",
        files_analysed=1,
        status="completed_zero_findings",
        raw_output_hash="r4h",
        runtime_ms=100,
        is_canonical=True,
    )
    ex_t2 = Execution(
        experiment_id=exp_a_id,
        variant_id=v_t.id,
        scanner_id=sc2.id,
        attempt_number=1,
        input_hash="i3",
        config_hash="c2",
        files_analysed=1,
        status="completed_zero_findings",
        raw_output_hash="r4t",
        runtime_ms=95,
        is_canonical=True,
    )
    ex_m3 = Execution(
        experiment_id=exp_a_id,
        variant_id=v_m.id,
        scanner_id=sc3.id,
        attempt_number=1,
        input_hash="i4",
        config_hash="c3",
        files_analysed=0,
        status="unsupported",
        runtime_ms=5,
        is_canonical=True,
    )
    ex_h3 = Execution(
        experiment_id=exp_a_id,
        variant_id=v_h.id,
        scanner_id=sc3.id,
        attempt_number=1,
        input_hash="i2",
        config_hash="c3",
        files_analysed=0,
        status="unsupported",
        runtime_ms=5,
        is_canonical=True,
    )
    ex_t3 = Execution(
        experiment_id=exp_a_id,
        variant_id=v_t.id,
        scanner_id=sc3.id,
        attempt_number=1,
        input_hash="i3",
        config_hash="c3",
        files_analysed=0,
        status="unsupported",
        runtime_ms=5,
        is_canonical=True,
    )
    ex_b1 = Execution(
        experiment_id=exp_b_id,
        variant_id=v_b.id,
        scanner_id=sc1.id,
        attempt_number=1,
        input_hash="i5",
        config_hash="c1",
        files_analysed=1,
        status="completed_with_findings",
        raw_output_hash="r5",
        runtime_ms=100,
        is_canonical=True,
    )
    ex_u = Execution(
        experiment_id=exp_u.id,
        variant_id=v_u.id,
        scanner_id=sc1.id,
        attempt_number=1,
        input_hash="i6",
        config_hash="c1",
        files_analysed=1,
        status="completed_with_findings",
        raw_output_hash="r6",
        runtime_ms=50,
        is_canonical=True,
    )
    db.add_all([ex_m1, ex_h1, ex_t1, ex_m2, ex_h2, ex_t2, ex_m3, ex_h3, ex_t3, ex_b1, ex_u])
    db.flush()

    f_a = Finding(
        execution_id=ex_m1.id,
        scanner_id=sc1.id,
        rule_id="zizmor/template-injection",
        mapped_class="injection",
        severity="high",
        file=".github/workflows/ci.yml",
        line_start=1,
        line_end=1,
        message="Secret ghp_1234567890abcdef123456 leaked in workflow",
        raw={},
    )
    f_b = Finding(
        execution_id=ex_b1.id,
        scanner_id=sc1.id,
        rule_id="zizmor/template-injection",
        mapped_class="injection",
        severity="medium",
        file=".github/workflows/b.yml",
        line_start=1,
        line_end=1,
        message="Corpus finding",
        raw={},
    )
    f_u = Finding(
        execution_id=ex_u.id,
        scanner_id=sc1.id,
        rule_id="zizmor/template-injection",
        mapped_class="injection",
        severity="low",
        file="upload.yml",
        line_start=1,
        line_end=1,
        message="Upload finding",
        raw={},
    )
    db.add_all([f_a, f_b, f_u])
    db.flush()

    db.add_all(
        [
            Match(
                experiment_id=exp_a_id,
                case_id=case_a.id,
                scanner_id=sc1.id,
                tolerance_used="overlap",
                mutant_execution_id=ex_m1.id,
                hardened_execution_id=ex_h1.id,
                twin_execution_id=ex_t1.id,
                matched_finding_id=f_a.id,
                outcome="correct_detection",
            ),
            Match(
                experiment_id=exp_a_id,
                case_id=case_a.id,
                scanner_id=sc2.id,
                tolerance_used="overlap",
                mutant_execution_id=ex_m2.id,
                hardened_execution_id=ex_h2.id,
                twin_execution_id=ex_t2.id,
                outcome="missed",
            ),
            Match(
                experiment_id=exp_a_id,
                case_id=case_a.id,
                scanner_id=sc3.id,
                tolerance_used="overlap",
                mutant_execution_id=ex_m3.id,
                hardened_execution_id=ex_h3.id,
                twin_execution_id=ex_t3.id,
                outcome="unsupported",
            ),
        ]
    )
    db.commit()
    return {
        "sc1": sc1.id,
        "sc2": sc2.id,
        "sc3": sc3.id,
        "wf_a": wf_a.id,
        "wf_b": wf_b.id,
        "wf_u": wf_u.id,
        "case_a": case_a.id,
        "exp_a": exp_a_id,
        "exp_b": exp_b_id,
        "exp_u": exp_u.id,
        "f_a": f_a.id,
        "f_b": f_b.id,
        "f_u": f_u.id,
    }


def test_evidence_contracts_validation() -> None:
    req = BenchmarkOverviewRequest(experiment_id=1, tolerance="overlap")
    assert req.tolerance == "overlap"
    with pytest.raises(ValueError):
        BenchmarkOverviewRequest(tolerance="invalid_tol")
    with pytest.raises(ValueError):
        ScannerClassMatrixRequest(page_size=21)
    with pytest.raises(ValueError):
        ScannerClassMatrixRequest(weakness_classes=["nonexistent_class"])
    with pytest.raises(ValueError):
        SearchCasesOrFindingsRequest(entity_kind="case", page=0)
    with pytest.raises(ValueError):
        CorpusOverviewRequest(extra_field="forbidden")  # type: ignore[call-arg]
    with pytest.raises(ValueError):
        ScannerDisagreementsRequest(scanner_a="zizmor", scanner_b="semgrep", weakness_class="bad")


def test_evidence_compaction_deterministic_and_bounded() -> None:
    oversized_part_a: dict[str, Any] = {
        "part": "A",
        "experiment_id": 1,
        "included_scanner_ids": [1, 2],
        "unexecuted_scanners": [],
        "tolerance": "overlap",
        "bootstrap_config": {"replicates": 200, "seed": 42},
        "recall": [
            {
                "scanner_id": 1,
                "scanner_name": "zizmor",
                "weakness_class": "injection",
                "tp": 10,
                "denominator": 12,
                "recall": 0.8333,
                "wilson_95": {"low": 0.55, "high": 0.95},
                "bootstrap_95": {"low": 0.50, "high": 0.96},
            }
        ],
        "twin_control": [{"scanner_id": 1, "weakness_class": "injection", "passed": 10, "total": 10}],
        "execution": {"total": 100, "completed": 98, "failed": 2, "timed_out": 0, "unsupported": 0},
        "sensitivity": [{"blob": "x" * 150000}],
        "jaccard_overlap": [{"blob": "y" * 30000}],
    }
    compacted, omitted, partial = compact_part_a_metrics(oversized_part_a)
    assert partial is True
    assert omitted == ["sensitivity", "jaccard_overlap"]
    assert serialized_utf8_bytes(compacted) <= COMPACT_EVIDENCE_ITEM_BUDGET_BYTES
    assert compacted["recall"] == oversized_part_a["recall"]
    # Valid JSON roundtrip
    assert json.loads(json.dumps(compacted))["experiment_id"] == 1

    # Synthetic worst-case Part B & comparison compaction
    oversized_b = {
        "part": "B",
        "experiment_id": 2,
        "scanners": {"zizmor": {"scanner_id": 1, "finding_count": 5}},
        "pairwise_workflow_jaccard": [],
        "pairwise_class_jaccard": [{"blob": "z" * 60000}],
    }
    cb, ob, pb = compact_part_b_metrics(oversized_b)
    assert pb is True
    assert "pairwise_class_jaccard" in ob
    assert serialized_utf8_bytes(cb) <= COMPACT_EVIDENCE_ITEM_BUDGET_BYTES

    oversized_cmp = {
        "part": "A",
        "experiment_id": 1,
        "recall": [
            {"scanner_id": i, "bootstrap_95": {"blob": "b" * 10000}}
            for i in range(1, 8)
        ],
        "capabilities": [{"c": i} for i in range(20)],
    }
    cc, oc, pc = compact_comparison_payload(oversized_cmp)
    assert pc is True
    assert "recall_bootstrap_95" in oc
    assert serialized_utf8_bytes(cc) <= COMPACT_EVIDENCE_ITEM_BUDGET_BYTES


def test_five_evidence_api_functions_and_security(
    clean_tables: None, admin_engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = clean_tables
    monkeypatch.setattr(
        "gamut.ai.service.get_ai_provider",
        lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("No AI provider calls allowed")),
    )

    with Session(admin_engine) as db:
        ids = _seed_stage1_db(db, tmp_path)
        before_counts = {
            "wf": db.scalar(select(func.count(Workflow.id))),
            "case": db.scalar(select(func.count(Case.id))),
            "finding": db.scalar(select(func.count(Finding.id))),
        }

        # 1. get_benchmark_overview
        ov = get_benchmark_overview(db, experiment_id=ids["exp_a"], tolerance="overlap")
        direct_a = compute_benchmark_metrics(
            db, experiment_id=ids["exp_a"], tolerance="overlap", replicates=DEFAULT_BOOTSTRAP_REPLICATES
        )
        assert ov.workflow_count == 1
        assert ov.accepted_case_count == 1
        assert ov.scanner_count == 3
        assert ov.execution_reliability.total_executions == direct_a["execution"]["attempted"]
        assert "experiment:" in ov.evidence_refs[0]

        # 2. get_scanner_class_matrix
        mat = get_scanner_class_matrix(
            db,
            experiment_id=ids["exp_a"],
            scanner_ids=[ids["sc1"], ids["sc2"], ids["sc3"]],
            weakness_classes=["injection"],
            page_size=20,
        )
        assert len(mat.cells) == 3
        sc3_cell = next(c for c in mat.cells if c.scanner_id == ids["sc3"])
        assert sc3_cell.evaluable is False
        assert sc3_cell.denominator == 0

        # 3. get_scanner_disagreements (Part A & Part B)
        dis_a = get_scanner_disagreements(
            db, scope="part_a", scanner_a="zizmor", scanner_b="semgrep", experiment_id=ids["exp_a"]
        )
        assert dis_a.pagination.total == 1
        assert dis_a.items[0].scanner_a_outcome == "correct_detection"
        assert dis_a.items[0].scanner_b_outcome == "missed"

        dis_b = get_scanner_disagreements(
            db, scope="part_b", scanner_a=ids["sc1"], scanner_b=ids["sc2"], experiment_id=ids["exp_b"]
        )
        assert dis_b.items == []
        assert dis_b.corpus_jaccard is not None
        assert any("no exhaustive ground truth" in lim.lower() for lim in dis_b.limitations)

        # 4. get_corpus_overview
        corp = get_corpus_overview(db, experiment_id=ids["exp_b"])
        direct_b = compute_part_b_metrics(db, experiment_id=ids["exp_b"])
        assert corp.total_workflows == direct_b["corpus_overview"]["total_workflows"]
        assert corp.total_native_findings == 1
        assert any("no exhaustive ground truth" in lim.lower() for lim in corp.limitations)

        # 5. search_cases_or_findings + secret redaction + SQL-injection safety
        s_case = search_cases_or_findings(db, scope="part_a", entity_kind="case", query="INJ-01")
        assert s_case.pagination.total == 1
        assert s_case.items[0].entity_ref == f"case:{ids['case_a']}"

        s_find = search_cases_or_findings(
            db,
            scope="part_a",
            entity_kind="finding",
            experiment_id=ids["exp_a"],
            case_id=ids["case_a"],
        )
        assert s_find.pagination.total == 1
        assert "ghp_" not in s_find.items[0].metadata["message"]
        assert "[REDACTED]" in s_find.items[0].metadata["message"]

        s_sqli = search_cases_or_findings(db, scope="part_a", entity_kind="workflow", query="' OR 1=1 --")
        assert s_sqli.pagination.total == 0

        # Security negative tests: upload & cross-experiment rejection
        with pytest.raises(EvidenceError) as e_up_wf:
            search_cases_or_findings(db, scope="part_a", entity_kind="workflow", workflow_id=ids["wf_u"])
        assert e_up_wf.value.code == "restricted_provenance"

        with pytest.raises(EvidenceError) as e_up_exp:
            get_benchmark_overview(db, experiment_id=ids["exp_u"])
        assert e_up_exp.value.code == "restricted_provenance"

        with pytest.raises(EvidenceError) as e_cross:
            search_cases_or_findings(
                db, scope="part_a", entity_kind="finding", experiment_id=ids["exp_a"], finding_id=ids["f_b"]
            )
        assert e_cross.value.code == "incompatible_scope"

        # Verify bundle & prompt sizes on seeded DB
        b_a = retrieve_evidence(db, "metrics", {"scope": "part_a", "experiment_id": ids["exp_a"]})
        _, p_a = build_explain_prompts(b_a)
        assert len(b_a.model_dump_json().encode("utf-8")) <= MAX_BUNDLE_BYTES
        assert len(p_a.encode("utf-8")) <= MAX_PROMPT_BYTES

        after_counts = {
            "wf": db.scalar(select(func.count(Workflow.id))),
            "case": db.scalar(select(func.count(Case.id))),
            "finding": db.scalar(select(func.count(Finding.id))),
        }
        assert before_counts == after_counts
