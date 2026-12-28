"""Controlled Phase 2 explanation orchestration engine."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from gamut.ai.evidence import retrieve_evidence
from gamut.ai.prompts import build_explain_prompts
from gamut.ai.provenance import assert_ai_evidence_allowed
from gamut.ai.schemas import (
    ExplainResponse,
    ExplanationType,
)
from gamut.ai.service import (
    AiProviderError,
    AiRateLimitError,
    AiUnavailableError,
    get_ai_config,
    get_ai_provider,
    get_rate_limiter,
    record_ai_call,
    redact_secrets,
)
from gamut.ai.validators import validate_explanation


def _safe_record_call(
    db: Session,
    *,
    purpose: str,
    provider_name: str,
    model: str,
    model_version: str,
    prompt: str,
    response: str,
    temperature: float,
    input_evidence_refs: dict[str, Any],
    validation_result: dict[str, Any],
    error: str | None = None,
) -> tuple[int | None, str | None]:
    try:
        row = record_ai_call(
            db,
            purpose=purpose,
            provider_name=provider_name,
            model=model,
            model_version=model_version,
            prompt=prompt,
            response=response,
            temperature=temperature,
            input_evidence_refs=input_evidence_refs,
            validation_result=validation_result,
            error=error,
        )
        return row.id, None
    except Exception:
        db.rollback()
        return None, "Audit logging failed; explanation response preserved."


def explain_with_evidence(
    db: Session,
    *,
    explanation_type: ExplanationType,
    raw_context: dict[str, Any],
) -> ExplainResponse:
    """Retrieve authorized evidence, invoke configured AI, and enforce 6-category validation."""
    bundle = retrieve_evidence(db, explanation_type, raw_context)
    # Recheck provenance at the generation boundary before any provider lookup/call.
    assert_ai_evidence_allowed(bundle.provenance)

    limitations = list(bundle.limitations)
    cfg = get_ai_config()
    try:
        provider = get_ai_provider(cfg)
    except AiUnavailableError as exc:
        return ExplainResponse(
            evidence_status="verified",
            ai_status="unavailable",
            validation_status="skipped",
            explanation_type=explanation_type,
            evidence=bundle,
            limitations=limitations,
            error={"code": "ai_unavailable", "message": redact_secrets(str(exc))},
        )

    try:
        get_rate_limiter().check_and_record(cfg.rate_limit_per_min)
    except AiRateLimitError as exc:
        return ExplainResponse(
            evidence_status="verified",
            ai_status="rate_limited",
            validation_status="skipped",
            explanation_type=explanation_type,
            evidence=bundle,
            limitations=limitations,
            error={"code": "ai_rate_limited", "message": redact_secrets(str(exc))},
        )

    system_prompt, user_prompt = build_explain_prompts(bundle)
    purpose = f"explain_{explanation_type}"
    ref_payload = {
        "scope": bundle.scope.model_dump(),
        "evidence_refs": bundle.evidence_refs,
    }

    try:
        gen_res = provider.generate(
            system_prompt, user_prompt, temperature=cfg.temperature
        )
    except AiProviderError as exc:
        err_msg = redact_secrets(str(exc))
        call_id, audit_warn = _safe_record_call(
            db,
            purpose=purpose,
            provider_name=cfg.provider,
            model=cfg.model,
            model_version=cfg.model_version,
            prompt=user_prompt,
            response="",
            temperature=cfg.temperature,
            input_evidence_refs=ref_payload,
            validation_result={"valid": False, "provider_failed": True},
            error=err_msg,
        )
        if audit_warn:
            limitations.append(audit_warn)
        return ExplainResponse(
            evidence_status="verified",
            ai_status="provider_error",
            validation_status="skipped",
            explanation_type=explanation_type,
            evidence=bundle,
            limitations=limitations,
            call_id=call_id,
            error={"code": "ai_provider_error", "message": err_msg},
        )

    parsed, rendered, report = validate_explanation(gen_res.text, bundle)
    call_id, audit_warn = _safe_record_call(
        db,
        purpose=purpose,
        provider_name=gen_res.provider,
        model=gen_res.model,
        model_version=gen_res.model_version,
        prompt=user_prompt,
        response=gen_res.text,
        temperature=cfg.temperature,
        input_evidence_refs=ref_payload,
        validation_result=report.model_dump(),
        error=None if report.passed else "ai_validation_failed",
    )
    if audit_warn:
        limitations.append(audit_warn)

    if not report.passed or parsed is None:
        return ExplainResponse(
            evidence_status="verified",
            ai_status="validation_failed",
            validation_status="failed",
            explanation_type=explanation_type,
            evidence=bundle,
            explanation=None,
            rendered_metrics=[],
            validation=report,
            limitations=limitations,
            call_id=call_id,
            error={
                "code": "ai_validation_failed",
                "message": "AI explanation failed six-category grounding validation.",
            },
        )

    return ExplainResponse(
        evidence_status="verified",
        ai_status="validated",
        validation_status="passed",
        explanation_type=explanation_type,
        evidence=bundle,
        explanation=parsed,
        rendered_metrics=rendered,
        validation=report,
        limitations=limitations,
        call_id=call_id,
    )
