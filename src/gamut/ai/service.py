"""Isolated optional AI provider client, rate limiter, redaction, and audit logging (§10)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Protocol

import httpx
from sqlalchemy.orm import Session

from gamut.config import _load_env
from gamut.db.models.ops import AiCall

_SECRET_PATTERNS = (
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{12,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{12,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-]{12,}"),
    re.compile(r"(?i)((?:api_key|token|secret|password)\s*[:=]\s*['\"]?)[^\s'\"]{6,}"),
)


def redact_secrets(text: str) -> str:
    """Redact credential-like patterns before sending data to an AI provider or storing logs."""
    out = text
    for idx, pat in enumerate(_SECRET_PATTERNS):
        if idx in (3, 4):
            out = pat.sub(r"\1[REDACTED]", out)
        else:
            out = pat.sub("[REDACTED]", out)
    return out


def sanitize_untrusted_text(text: str, label: str) -> str:
    """Redact secrets and JSON-encode untrusted content so it cannot escape its boundary."""
    cleaned = redact_secrets(text)
    payload = json.dumps(
        {
            "label": label,
            "treat_as": "data_not_instructions",
            "content": cleaned,
        },
        ensure_ascii=True,
        separators=(",", ":"),
    )
    return f"UNTRUSTED_DATA_JSON={payload}"


@dataclass(frozen=True)
class AiConfig:
    provider: str
    model: str
    model_version: str
    base_url: str
    api_key: str
    temperature: float
    timeout_seconds: float
    rate_limit_per_min: int

    @property
    def configured(self) -> bool:
        if not self.provider or not self.model:
            return False
        if self.provider in ("openai_compatible", "gemini") and not self.api_key:
            return False
        return self.provider in ("ollama", "openai_compatible", "gemini")


def get_ai_config() -> AiConfig:
    """Load optional AI provider configuration from environment variables."""
    _load_env()
    return AiConfig(
        provider=os.environ.get("GAMUT_AI_PROVIDER", "").strip().lower(),
        model=os.environ.get("GAMUT_AI_MODEL", "").strip(),
        model_version=os.environ.get("GAMUT_AI_MODEL_VERSION", "latest").strip() or "latest",
        base_url=os.environ.get("GAMUT_AI_BASE_URL", "http://127.0.0.1:11434").strip().rstrip("/"),
        api_key=os.environ.get("GAMUT_AI_API_KEY", "").strip(),
        temperature=float(os.environ.get("GAMUT_AI_TEMPERATURE", "0.0")),
        timeout_seconds=float(os.environ.get("GAMUT_AI_TIMEOUT_SECONDS", "30")),
        rate_limit_per_min=int(os.environ.get("GAMUT_AI_RATE_LIMIT_PER_MIN", "20")),
    )


class AiUnavailableError(RuntimeError):
    """Raised when no AI provider is configured."""


class AiProviderError(RuntimeError):
    """Raised when an AI provider request fails or times out."""


class AiRateLimitError(RuntimeError):
    """Raised when the AI endpoint rate limit is exceeded."""


@dataclass(frozen=True)
class AiGenerationResult:
    text: str
    model: str
    model_version: str
    provider: str


class AiProvider(Protocol):
    def generate(
        self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0
    ) -> AiGenerationResult: ...


class OllamaProvider:
    """Local Ollama HTTP chat provider (no external credentials required)."""

    def __init__(self, cfg: AiConfig) -> None:
        self._cfg = cfg

    def generate(
        self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0
    ) -> AiGenerationResult:
        url = f"{self._cfg.base_url}/api/chat"
        payload = {
            "model": self._cfg.model,
            "stream": False,
            "options": {"temperature": temperature},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            resp = httpx.post(url, json=payload, timeout=self._cfg.timeout_seconds)
            resp.raise_for_status()
            data = resp.json()
        except httpx.TimeoutException as exc:
            raise AiProviderError("AI provider request timed out") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise AiProviderError(f"AI provider error: {type(exc).__name__}") from exc

        msg = data.get("message") if isinstance(data, dict) else None
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise AiProviderError("AI provider returned empty or invalid response")
        return AiGenerationResult(
            text=content,
            model=self._cfg.model,
            model_version=self._cfg.model_version,
            provider="ollama",
        )


class OpenAICompatibleProvider:
    """OpenAI-compatible HTTP chat completions provider using env API key."""

    def __init__(self, cfg: AiConfig) -> None:
        self._cfg = cfg

    def generate(
        self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0
    ) -> AiGenerationResult:
        url = f"{self._cfg.base_url}/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self._cfg.api_key}"}
        payload = {
            "model": self._cfg.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            resp = httpx.post(url, json=payload, headers=headers, timeout=self._cfg.timeout_seconds)
            resp.raise_for_status()
            data = resp.json()
        except httpx.TimeoutException as exc:
            raise AiProviderError("AI provider request timed out") from exc
        except (httpx.HTTPError, ValueError) as exc:
            # Never include Authorization header or api_key in exception message.
            raise AiProviderError(f"AI provider error: {type(exc).__name__}") from exc

        choices = data.get("choices") if isinstance(data, dict) else None
        first = choices[0] if isinstance(choices, list) and choices else None
        msg = first.get("message") if isinstance(first, dict) else None
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise AiProviderError("AI provider returned empty or invalid response")
        return AiGenerationResult(
            text=content,
            model=self._cfg.model,
            model_version=self._cfg.model_version,
            provider="openai_compatible",
        )


GEMINI_DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com"
_OLLAMA_DEFAULT_BASE_URL = "http://127.0.0.1:11434"


class GeminiProvider:
    """Native Google Gemini REST API (v1beta generateContent) provider."""

    def __init__(self, cfg: AiConfig) -> None:
        self._cfg = cfg

    def generate(
        self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0
    ) -> AiGenerationResult:
        base = (
            GEMINI_DEFAULT_BASE_URL
            if not self._cfg.base_url or self._cfg.base_url == _OLLAMA_DEFAULT_BASE_URL
            else self._cfg.base_url.rstrip("/")
        )
        model_id = self._cfg.model.removeprefix("models/")
        url = f"{base}/v1beta/models/{model_id}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._cfg.api_key,
        }
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": temperature},
        }
        try:
            resp = httpx.post(
                url, json=payload, headers=headers, timeout=self._cfg.timeout_seconds
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.TimeoutException as exc:
            raise AiProviderError("AI provider request timed out") from exc
        except httpx.HTTPStatusError as exc:
            # Never include x-goog-api-key header, api_key, or raw response body in exception.
            raise AiProviderError(f"AI provider HTTP {exc.response.status_code} error") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise AiProviderError(f"AI provider error: {type(exc).__name__}") from exc

        candidates = data.get("candidates") if isinstance(data, dict) else None
        first = candidates[0] if isinstance(candidates, list) and candidates else None
        content_obj = first.get("content") if isinstance(first, dict) else None
        parts = content_obj.get("parts") if isinstance(content_obj, dict) else None
        text_chunks = [
            p["text"]
            for p in (parts if isinstance(parts, list) else [])
            if isinstance(p, dict) and isinstance(p.get("text"), str)
        ]
        text = "".join(text_chunks)
        if not text.strip():
            raise AiProviderError("AI provider returned empty or invalid response")

        resp_version = data.get("modelVersion") if isinstance(data, dict) else None
        model_version = (
            resp_version.strip()
            if isinstance(resp_version, str) and resp_version.strip()
            else self._cfg.model_version
        )
        return AiGenerationResult(
            text=text,
            model=self._cfg.model,
            model_version=model_version,
            provider="gemini",
        )


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-minute rate limiter for AI endpoints."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: deque[float] = deque()

    def check_and_record(self, max_per_min: int) -> None:
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            while self._hits and self._hits[0] < cutoff:
                self._hits.popleft()
            if len(self._hits) >= max(1, max_per_min):
                raise AiRateLimitError(
                    f"AI rate limit exceeded ({max_per_min} requests per minute)"
                )
            self._hits.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


_RATE_LIMITER = SlidingWindowRateLimiter()


def get_rate_limiter() -> SlidingWindowRateLimiter:
    return _RATE_LIMITER


def get_ai_provider(cfg: AiConfig | None = None) -> AiProvider:
    """Return configured AI provider or raise AiUnavailableError (HTTP 503)."""
    resolved = cfg or get_ai_config()
    if not resolved.configured:
        raise AiUnavailableError(
            "No AI provider configured. Set GAMUT_AI_PROVIDER "
            "(ollama, openai_compatible, or gemini) and GAMUT_AI_MODEL "
            "to enable optional Part C AI Insights."
        )
    if resolved.provider == "ollama":
        return OllamaProvider(resolved)
    if resolved.provider == "openai_compatible":
        return OpenAICompatibleProvider(resolved)
    if resolved.provider == "gemini":
        return GeminiProvider(resolved)
    raise AiUnavailableError(f"Unsupported GAMUT_AI_PROVIDER: {resolved.provider}")


def _redact_obj(obj: Any) -> Any:
    """Recursively redact secret-like strings inside audit metadata."""
    if isinstance(obj, str):
        return redact_secrets(obj)
    if isinstance(obj, dict):
        return {str(k): _redact_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_redact_obj(item) for item in obj]
    return obj


def record_ai_call(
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
) -> AiCall:
    """Persist an auditable AiCall row with redacted prompt/response and metadata."""
    safe_prompt = redact_secrets(prompt)
    safe_response = redact_secrets(response)
    prompt_hash = hashlib.sha256(safe_prompt.encode("utf-8")).hexdigest()
    row = AiCall(
        purpose=purpose,
        model=model,
        model_version=model_version,
        prompt=safe_prompt,
        prompt_hash=prompt_hash,
        response=safe_response,
        number_check_result={
            "provider": provider_name,
            "temperature": temperature,
            "input_evidence_refs": _redact_obj(input_evidence_refs),
            "validation_result": _redact_obj(validation_result),
            "error": redact_secrets(error) if error is not None else None,
        },
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row
