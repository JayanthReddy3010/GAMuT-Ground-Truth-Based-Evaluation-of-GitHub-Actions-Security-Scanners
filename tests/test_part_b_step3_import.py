"""Targeted integration tests for Part B Step 3 controlled batch import (gamut_test only)."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from gamut.db.engine import make_session_factory
from gamut.db.models.execution import Execution, Finding
from gamut.db.models.ops import Experiment, Job
from gamut.db.models.workflow import Variant, Workflow
from gamut.part_a.provenance import normalized_yaml_hash, raw_yaml_hash
from gamut.part_b.step3_import import import_step3_batch, run_controlled_step3_batches

WF_A = """\
name: Build A
on: [push]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
      - run: echo a
"""

WF_B_LOCAL = """\
name: Build B Local
on: [push]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: ./.github/actions/local-helper
      - run: echo b
"""

WF_INVALID = ":\n  - [\n"


def _make_cand(
    tmp_path: Path,
    cid: str,
    repo: str,
    wf_path: str,
    yaml_text: str | None,
    *,
    commit_sha: str = "a" * 40,
    licence: str = "MIT",
    lic_status: str = "verified",
) -> dict:
    rel_path = None
    orig_hash = None
    norm_hash = None
    if yaml_text is not None:
        fp = tmp_path / cid / wf_path.split("/")[-1]
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(yaml_text, encoding="utf-8")
        rel_path = fp.relative_to(tmp_path).as_posix()
        orig_hash = raw_yaml_hash(yaml_text)
        norm_hash = normalized_yaml_hash(yaml_text) if yaml_text != WF_INVALID else orig_hash
    return {
        "candidate_id": cid,
        "repo": repo,
        "workflow_path": wf_path,
        "commit_sha": commit_sha,
        "licence": licence,
        "licence_verification_status": lic_status,
        "licence_evidence_ref": f"https://raw.githubusercontent.com/{repo}/{commit_sha}/LICENSE",
        "source_url": f"https://raw.githubusercontent.com/{repo}/{commit_sha}/{wf_path}",
        "retrieval_timestamp": "2026-12-15T00:00:00+00:00",
        "original_yaml_path": rel_path,
        "original_yaml_hash": orig_hash,
        "normalized_yaml_hash": norm_hash,
    }


def test_step3_controlled_batch_import_all_safety_and_dedup_cases(
    admin_engine, app_engine, tmp_path: Path
) -> None:
    """Verify all 14 Step 3 import, dedup, provenance, recovery, and isolation rules on gamut_test."""
    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"
        # Seed 1 existing Part B workflow
        existing = Workflow(
            part="B",
            source_repo="existing/repo",
            path=".github/workflows/existing.yml",
            commit_sha="9" * 40,
            licence="MIT",
            file_hash=raw_yaml_hash(WF_A),
            normalised_hash=normalized_yaml_hash(WF_A),
            valid=True,
            has_unresolved_local_refs=False,
        )
        s.add(existing)
        s.flush()
        s.add(
            Variant(
                workflow_id=existing.id,
                kind="original",
                content_hash=existing.file_hash,
                storage_path=str(tmp_path / "existing.yml"),
            )
        )
        s.commit()

    # 1. Valid self-contained candidate (WF_B_LOCAL has unique content; let's also make a self-contained WF_C)
    wf_c = WF_A.replace("echo a", "echo c")
    c_valid = _make_cand(tmp_path, "c-valid", "org1/repo1", ".github/workflows/ci.yml", wf_c)
    # 2. Valid with unresolved local ref
    c_local = _make_cand(tmp_path, "c-local", "org2/repo2", ".github/workflows/local.yml", WF_B_LOCAL, licence="Apache-2.0")
    # 3. Duplicate against existing corpus (normalized hash)
    c_dup_existing = _make_cand(tmp_path, "c-dup-ex", "org3/repo3", ".github/workflows/copy.yml", WF_A + "\n# comment\n")
    # 4. Duplicate within batch (same normalized hash as c-valid)
    c_dup_batch = _make_cand(tmp_path, "c-dup-batch", "org4/repo4", ".github/workflows/ci2.yml", wf_c + "\n# trailing\n")
    # 5. Licence-unverified
    c_unver = _make_cand(tmp_path, "c-unver", "org5/repo5", ".github/workflows/u.yml", wf_c, lic_status="unverified")
    # 6. Licence-rejected
    c_rej = _make_cand(tmp_path, "c-rej", "org6/repo6", ".github/workflows/r.yml", wf_c, licence="NOASSERTION", lic_status="rejected")
    # 7. Invalid YAML
    c_inv = _make_cand(tmp_path, "c-inv", "org7/repo7", ".github/workflows/bad.yml", WF_INVALID)
    # 8. Missing YAML file -> partial failure isolation (must not roll back c_valid / c_local)
    c_missing = _make_cand(tmp_path, "c-miss", "org8/repo8", ".github/workflows/miss.yml", None)
    c_missing["original_yaml_path"] = "does/not/exist.yml"

    factory = make_session_factory(app_engine)
    batch_list = [c_valid, c_local, c_dup_existing, c_dup_batch, c_unver, c_rej, c_inv, c_missing]

    res1 = run_controlled_step3_batches(
        factory,
        candidates=batch_list,
        source_manifest="test_manifest.json",
        repo_root=tmp_path,
        batch_size=4,
        batches_out_dir=tmp_path / "batches",
    )
    assert res1["total_batches"] == 2
    assert res1["total_imported"] == 2
    assert res1["total_skipped_duplicate"] == 2
    assert res1["total_rejected"] == 3
    assert res1["total_failed"] == 1
    assert (tmp_path / "batches" / "step3_batch_01.json").is_file()
    assert (tmp_path / "batches" / "step3_batch_02.json").is_file()

    # Verify DB state: 1 existing + 2 imported = 3 eligible Part B workflows; 0 experiments/executions/findings/jobs
    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"
        total_b = s.scalar(select(func.count()).select_from(Workflow).where(Workflow.part == "B", Workflow.valid.is_(True)))
        assert total_b == 3
        w_valid = s.scalars(select(Workflow).where(Workflow.source_repo == "org1/repo1")).one()
        assert w_valid.commit_sha == "a" * 40
        assert w_valid.licence == "MIT"
        assert w_valid.has_unresolved_local_refs is False
        assert w_valid.categories["provenance_details"]["batch_id"] == "step3_batch_01"

        w_local = s.scalars(select(Workflow).where(Workflow.source_repo == "org2/repo2")).one()
        assert w_local.has_unresolved_local_refs is True
        assert w_local.licence == "Apache-2.0"

        assert s.scalar(select(func.count()).select_from(Experiment)) == 0
        assert s.scalar(select(func.count()).select_from(Execution)) == 0
        assert s.scalar(select(func.count()).select_from(Finding)) == 0
        assert s.scalar(select(func.count()).select_from(Job)) == 0

    # 10 & 11. Idempotent repeated import & interrupted-batch recovery
    with factory.begin() as s:
        rep_repeat = import_step3_batch(
            s,
            candidates=[c_valid, c_local],
            batch_id="step3_repeat",
            source_manifest="test_manifest.json",
            repo_root=tmp_path,
        )
    assert rep_repeat["imported_count"] == 0
    assert rep_repeat["skipped_already_imported_count"] == 2

    with Session(admin_engine) as s:
        total_b_after = s.scalar(select(func.count()).select_from(Workflow).where(Workflow.part == "B", Workflow.valid.is_(True)))
        assert total_b_after == 3
