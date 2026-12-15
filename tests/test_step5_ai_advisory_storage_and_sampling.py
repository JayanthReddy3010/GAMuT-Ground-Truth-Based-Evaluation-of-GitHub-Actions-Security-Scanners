"""Targeted integration tests for Step 5 AI advisory storage, migration, sampling, and review (gamut_test only)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gamut.ai.service import AiGenerationResult, AiProviderError
from gamut.db.models import (
    AiAdvisoryAssessment,
    Execution,
    Finding,
    FindingLabel,
    Variant,
    Workflow,
)
from gamut.part_a.provenance import normalized_yaml_hash, raw_yaml_hash
from gamut.part_b.ai_review import (
    PROMPT_VERSION,
    PROTOCOL_VERSION,
    generate_multi_experiment_ai_sample,
    review_finding_item,
)
from gamut.scanners.registry import sync_scanners_to_db

WF_YAML = """\
name: Step5 Test
on: [pull_request_target]
jobs:
  run:
    runs-on: ubuntu-latest
    steps:
      - run: echo ok
"""


class _MockGemini:
    def __init__(self, fail: bool = False) -> None:
        self._fail = fail

    def generate(self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0) -> AiGenerationResult:
        if self._fail:
            raise AiProviderError("AI provider HTTP 429 error")
        return AiGenerationResult(
            text=json.dumps(
                {
                    "advisory_label": "true_positive",
                    "explanation": "pull_request_target trigger with code checkout/run.",
                    "cited_lines": [2, 7],
                    "missing_evidence": None,
                }
            ),
            model="gemini-3.5-flash-lite",
            model_version="gemini-3.5-flash-lite-001",
            provider="gemini",
        )


def test_step5_ai_advisory_table_sampling_and_review_on_gamut_test(
    admin_engine, tmp_path: Path
) -> None:
    """Verify ai_advisory_assessment schema, multi-exp sampling, review, failure handling, and separation."""
    wf_p = tmp_path / "wf.yml"
    wf_p.write_text(WF_YAML, encoding="utf-8")

    with Session(admin_engine) as s:
        assert s.execute(text("SELECT current_database()")).scalar_one() == "gamut_test"
        insp = inspect(admin_engine)
        assert "ai_advisory_assessment" in insp.get_table_names()

        scanners = sync_scanners_to_db(s)
        sc_zizmor = scanners["zizmor"]
        sc_semgrep = scanners["semgrep"]

        wf = Workflow(
            part="B",
            source_repo="org/step5-test",
            path=".github/workflows/ci.yml",
            commit_sha="a" * 40,
            licence="MIT",
            file_hash=raw_yaml_hash(WF_YAML),
            normalised_hash=normalized_yaml_hash(WF_YAML),
            valid=True,
        )
        s.add(wf)
        s.flush()
        var = Variant(
            workflow_id=wf.id,
            kind="original",
            content_hash=wf.file_hash,
            storage_path=str(wf_p),
        )
        s.add(var)
        s.flush()

        exp_ids: list[int] = []
        for idx, (sc, r_id, m_cls) in enumerate(
            [
                (sc_zizmor, "unpinned-uses", "unpinned_dependencies"),
                (sc_semgrep, "pr-target-exec", "privileged_triggers"),
            ],
            start=1,
        ):
            exp_id = int(
                s.execute(
                    text(
                        "SELECT public.gamut_create_benchmark_experiment("
                        "CAST(:manifest AS jsonb), :mhash)"
                    ),
                    {"manifest": json.dumps({"name": f"step5_test_{idx}"}), "mhash": f"{idx}" * 64},
                ).scalar_one()
            )
            exp_ids.append(exp_id)
            ex = Execution(
                experiment_id=exp_id,
                scanner_id=sc.id,
                variant_id=var.id,
                input_hash=wf.file_hash,
                config_hash=sc.config_hash,
                status="completed_with_findings",
                raw_output_hash=f"{idx}" * 64,
                is_canonical=True,
                attempt_number=1,
            )
            s.add(ex)
            s.flush()
            s.add(
                Finding(
                    execution_id=ex.id,
                    scanner_id=sc.id,
                    rule_id=r_id,
                    mapped_class=m_cls,
                    file=".github/workflows/ci.yml",
                    line_start=2,
                    line_end=2,
                    severity="high",
                    message="test finding",
                    raw={"rule": r_id},
                )
            )
        s.commit()

    with Session(admin_engine) as s:
        sample = generate_multi_experiment_ai_sample(
            s, experiment_ids=tuple(exp_ids), seed=42, target_per_scanner=30
        )
        assert sample["total_selected"] == 2
        assert sample["per_scanner_counts"]["zizmor"] == 1
        assert sample["per_scanner_counts"]["semgrep"] == 1
        assert sample["per_scanner_counts"]["gitleaks"] == 0
        assert "gitleaks" in sample["shortages"]

        # 1. Successful review persistence + idempotent replay
        r1 = review_finding_item(
            s,
            item=sample["items"][0],
            provider=_MockGemini(fail=False),
            provider_name="gemini",
            model_name="gemini-3.5-flash-lite",
            sample_id=sample["sample_id"],
            sampling_seed=42,
        )
        assert r1.advisory_label == "true_positive"
        assert r1.review_status == "completed"
        assert r1.model_version == "gemini-3.5-flash-lite-001"
        assert r1.prompt_version == PROMPT_VERSION
        assert r1.protocol_version == PROTOCOL_VERSION

        # Idempotent replay returns existing row
        r1_dup = review_finding_item(
            s,
            item=sample["items"][0],
            provider=_MockGemini(fail=False),
            provider_name="gemini",
            model_name="gemini-3.5-flash-lite",
            sample_id=sample["sample_id"],
            sampling_seed=42,
        )
        assert r1_dup.id == r1.id

        # 2. Failed provider review recorded transparently as unclear + failed
        r2 = review_finding_item(
            s,
            item=sample["items"][1],
            provider=_MockGemini(fail=True),
            provider_name="gemini",
            model_name="gemini-3.5-flash-lite",
            sample_id=sample["sample_id"],
            sampling_seed=42,
        )
        assert r2.advisory_label == "unclear"
        assert r2.review_status == "failed"
        assert "429" in (r2.error or "")

        # 3. Check constraint blocks invalid advisory_label
        bad = AiAdvisoryAssessment(
            sample_id="s",
            sampling_seed=42,
            experiment_id=exp_ids[0],
            finding_id=sample["items"][0]["finding_id"],
            workflow_id=sample["items"][0]["workflow_id"],
            scanner_id=sample["items"][0]["scanner_id"],
            provider="gemini",
            model="gemini-3.5-flash-lite",
            model_version="v1",
            prompt_version="other_prompt",
            protocol_version=PROTOCOL_VERSION,
            advisory_label="invalid_label",
            explanation="bad",
            evidence_refs={},
        )
        s.add(bad)
        with pytest.raises(IntegrityError):
            s.flush()
        s.rollback()

        # 4. Human finding_label remains untouched (0 rows)
        assert s.scalar(select(func.count()).select_from(FindingLabel)) == 0
