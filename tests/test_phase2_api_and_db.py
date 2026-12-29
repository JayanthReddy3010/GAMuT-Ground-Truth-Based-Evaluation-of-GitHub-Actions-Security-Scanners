"""PostgreSQL 16 persistence and FastAPI §23.2 endpoint tests for Phase 2."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gamut.api.app import app
from gamut.db.models.workflow import Case, Variant, Workflow
from gamut.mutate.engine import generate_mutation
from gamut.mutate.ground_truth import persist_ground_truth_case
from gamut.mutate.registry import discover_targets
from gamut.validate.validators import ValidationReport, validate_mutation_artifact

SAMPLE_WORKFLOW = """\
name: CI
on:
  pull_request:
    branches: [main]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@b4ffde65f46336ab88eb53be808477a3936bae11 # v4.1.1
      - name: Run tests
        run: echo "running tests"
"""


def _seed_workflow(app_engine, tmp_path: Path) -> int:
    wf_file = tmp_path / "ci.yml"
    wf_file.write_text(SAMPLE_WORKFLOW, encoding="utf-8")
    digest = hashlib.sha256(SAMPLE_WORKFLOW.encode("utf-8")).hexdigest()
    with Session(app_engine) as session:
        wf = Workflow(
            part="A",
            source_repo="example/repo",
            path=".github/workflows/ci.yml",
            file_hash=digest,
            normalised_hash=digest,
            valid=True,
        )
        session.add(wf)
        session.flush()
        variant = Variant(
            workflow_id=wf.id,
            kind="original",
            parent_id=None,
            content_hash=digest,
            storage_path=str(wf_file),
        )
        session.add(variant)
        session.commit()
        return wf.id


def test_persist_ground_truth_case_to_postgres(app_engine, tmp_path: Path) -> None:
    targets = discover_targets(SAMPLE_WORKFLOW, "I1")
    artifact = generate_mutation(SAMPLE_WORKFLOW, "I1", targets[0].target_path)
    report = validate_mutation_artifact(artifact)
    assert report.valid is True

    with Session(app_engine) as session:
        persisted = persist_ground_truth_case(
            session,
            artifact=artifact,
            report=report,
            part="A",
            source_repo="example/repo",
            cases_root=tmp_path,
        )
        session.commit()

        wf = session.get(Workflow, persisted.workflow_id)
        case = session.get(Case, persisted.case_id)
        variants = session.scalars(
            select(Variant).where(Variant.workflow_id == persisted.workflow_id)
        ).all()

        assert wf is not None and wf.part == "A"
        assert case is not None
        assert case.weakness_class == "injection"
        assert case.operator_id == "I1"
        assert case.review_status == "pending"
        assert case.validation["valid"] is True
        assert len(variants) == 4
        assert {v.kind for v in variants} == {"original", "hardened", "mutant", "twin"}

        for fname in ("original.yml", "hardened.yml", "mutant.yml", "twin.yml"):
            assert (persisted.case_dir / fname).is_file()


def test_persist_rollback_cleans_up_inert_files(app_engine, tmp_path: Path) -> None:
    targets = discover_targets(SAMPLE_WORKFLOW, "I1")
    artifact = generate_mutation(SAMPLE_WORKFLOW, "I1", targets[0].target_path)
    report = validate_mutation_artifact(artifact)

    with Session(app_engine) as session:
        persisted = persist_ground_truth_case(
            session,
            artifact=artifact,
            report=report,
            cases_root=tmp_path,
        )
        assert persisted.case_dir.exists()
        session.rollback()
        assert not persisted.case_dir.exists()


def test_persist_rejects_invalid_report(app_engine, tmp_path: Path) -> None:
    targets = discover_targets(SAMPLE_WORKFLOW, "P1")
    artifact = generate_mutation(SAMPLE_WORKFLOW, "P1", targets[0].target_path)
    rejected_report = ValidationReport(
        valid=False,
        review_status="rejected",
        checks=(),
        reasons=("synthetic_rejection",),
    )
    with Session(app_engine) as session:
        with pytest.raises(ValueError, match="rejected"):
            persist_ground_truth_case(
                session,
                artifact=artifact,
                report=rejected_report,
                cases_root=tmp_path,
            )


def test_api_health_targets_preview_is_pure_and_validate_flags_custom(
    app_engine, tmp_path: Path
) -> None:
    wf_id = _seed_workflow(app_engine, tmp_path)
    app.state.db_engine = app_engine
    client = TestClient(app)

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    health_data = health.json()
    assert health_data["status"] == "ok"
    assert health_data["database"] == "ok"

    # Valid workflow_id target discovery
    targets_resp = client.post(
        "/api/v1/mutations/targets",
        json={"workflow_id": wf_id, "operator_id": "I1"},
    )
    assert targets_resp.status_code == 200
    targets = targets_resp.json()["targets"]
    assert len(targets) == 1
    target_path = targets[0]["target_path"]

    # Pure preview by workflow_id + operator_id + target
    preview_resp = client.post(
        "/api/v1/mutations/preview",
        json={
            "workflow_id": wf_id,
            "operator_id": "I1",
            "target": target_path,
        },
    )
    assert preview_resp.status_code == 200
    preview = preview_resp.json()
    assert preview["workflow_id"] == wf_id
    assert preview["operator_id"] == "I1"
    assert preview["validation"]["valid"] is True
    assert preview["mutant_hash"] != preview["twin_hash"]
    assert "pull_request.title" in preview["mutant_yaml"]

    # Preview MUST be pure: no new workflows, variants, or cases written
    with Session(app_engine) as session:
        assert session.scalar(select(func.count()).select_from(Workflow)) == 1
        assert session.scalar(select(func.count()).select_from(Variant)) == 1
        assert session.scalar(select(func.count()).select_from(Case)) == 0

    # Validate custom edit per §23.2 contract
    validate_resp = client.post(
        "/api/v1/mutations/validate",
        json={
            "content": preview["mutant_yaml"],
            "expected_class": "injection",
            "expected_region": target_path,
        },
    )
    assert validate_resp.status_code == 200
    vbody = validate_resp.json()
    assert vbody["valid"] is True
    assert vbody["custom_unvalidated_ground_truth"] is True
    assert vbody["ground_truth_status"] == "custom_unvalidated_ground_truth"
    assert vbody["predicate_matched"] is True

    # Unknown workflow_id -> 404
    missing_wf = client.post(
        "/api/v1/mutations/targets",
        json={"workflow_id": 999999, "operator_id": "I1"},
    )
    assert missing_wf.status_code == 404
    assert missing_wf.json()["error"]["code"] == "workflow_not_found"

    missing_preview = client.post(
        "/api/v1/mutations/preview",
        json={"workflow_id": 999999, "operator_id": "I1", "target": target_path},
    )
    assert missing_preview.status_code == 404
    assert missing_preview.json()["error"]["code"] == "workflow_not_found"

    # Invalid operator_id -> 404
    bad_op = client.post(
        "/api/v1/mutations/preview",
        json={"workflow_id": wf_id, "operator_id": "Z9", "target": target_path},
    )
    assert bad_op.status_code == 404
    assert bad_op.json()["error"]["code"] == "unknown_operator"
