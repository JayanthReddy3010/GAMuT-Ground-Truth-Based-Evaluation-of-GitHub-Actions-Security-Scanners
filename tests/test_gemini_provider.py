"""Focused unit tests for native Google Gemini API provider (mocked HTTP only, no live API or DB writes)."""

from __future__ import annotations

import logging

import httpx
import pytest

from gamut.ai import service as ai_svc
from gamut.ai.service import (
    AiConfig,
    AiProviderError,
    AiUnavailableError,
    GeminiProvider,
    OllamaProvider,
    OpenAICompatibleProvider,
    get_ai_config,
    get_ai_provider,
)


def _gemini_cfg(**overrides) -> AiConfig:
    base = dict(
        provider="gemini",
        model="gemini-2.5-flash",
        model_version="latest",
        base_url="http://127.0.0.1:11434",
        api_key="AIzaSyFakeTestSecretKey1234567890",
        temperature=0.0,
        timeout_seconds=15.0,
        rate_limit_per_min=20,
    )
    base.update(overrides)
    return AiConfig(**base)


def test_gemini_config_validation_and_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    # 1. Valid Gemini settings
    monkeypatch.setenv("GAMUT_AI_PROVIDER", "gemini")
    monkeypatch.setenv("GAMUT_AI_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("GAMUT_AI_API_KEY", "AIzaSyFakeTestSecretKey1234567890")
    cfg = get_ai_config()
    assert cfg.configured is True
    assert isinstance(get_ai_provider(cfg), GeminiProvider)

    # 2. Missing API key
    cfg_nokey = _gemini_cfg(api_key="")
    assert cfg_nokey.configured is False
    with pytest.raises(AiUnavailableError):
        get_ai_provider(cfg_nokey)

    # 3. Missing model
    cfg_nomodel = _gemini_cfg(model="")
    assert cfg_nomodel.configured is False
    with pytest.raises(AiUnavailableError):
        get_ai_provider(cfg_nomodel)


def test_gemini_request_mapping_and_response_extraction(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    def fake_post(url: str, *, json: dict, headers: dict, timeout: float) -> httpx.Response:
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        captured["timeout"] = timeout
        req = httpx.Request("POST", url)
        return httpx.Response(
            200,
            request=req,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "Hello "}, {"text": "world"}],
                            "role": "model",
                        }
                    }
                ],
                "modelVersion": "gemini-2.5-flash-001",
            },
        )

    monkeypatch.setattr(ai_svc.httpx, "post", fake_post)
    prov = GeminiProvider(_gemini_cfg())
    res = prov.generate("You are a reviewer.", "Inspect workflow.", temperature=0.25)

    assert captured["url"] == "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    assert "AIza" not in captured["url"]
    assert captured["headers"]["x-goog-api-key"] == "AIzaSyFakeTestSecretKey1234567890"
    assert captured["json"]["systemInstruction"] == {"parts": [{"text": "You are a reviewer."}]}
    assert captured["json"]["contents"] == [{"role": "user", "parts": [{"text": "Inspect workflow."}]}]
    assert captured["json"]["generationConfig"] == {"temperature": 0.25}
    assert res.text == "Hello world"
    assert res.model == "gemini-2.5-flash"
    assert res.model_version == "gemini-2.5-flash-001"
    assert res.provider == "gemini"


@pytest.mark.parametrize("status_code", [400, 401, 403, 429, 500, 503])
def test_gemini_http_errors_do_not_leak_api_key(
    status_code: int, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    secret = "AIzaSySuperSecretKeyDoNotLeak999"

    def fake_post(url: str, *, json: dict, headers: dict, timeout: float) -> httpx.Response:
        req = httpx.Request("POST", url, headers=headers)
        return httpx.Response(
            status_code,
            request=req,
            json={"error": {"message": f"failed with key {secret}"}},
        )

    monkeypatch.setattr(ai_svc.httpx, "post", fake_post)
    prov = GeminiProvider(_gemini_cfg(api_key=secret))
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(AiProviderError) as exc_info:
            prov.generate("sys", "usr")
    assert str(status_code) in str(exc_info.value)
    assert secret not in str(exc_info.value)
    assert secret not in caplog.text


def test_gemini_empty_malformed_timeout_and_connect_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "AIzaSySecretTimeoutKey777"
    prov = GeminiProvider(_gemini_cfg(api_key=secret))

    # Empty candidates
    monkeypatch.setattr(
        ai_svc.httpx,
        "post",
        lambda url, **kw: httpx.Response(200, request=httpx.Request("POST", url), json={"candidates": []}),
    )
    with pytest.raises(AiProviderError):
        prov.generate("s", "u")

    # Malformed JSON
    monkeypatch.setattr(
        ai_svc.httpx,
        "post",
        lambda url, **kw: httpx.Response(200, request=httpx.Request("POST", url), text="not-json"),
    )
    with pytest.raises(AiProviderError):
        prov.generate("s", "u")

    # Timeout
    def raise_timeout(url: str, **kw):
        raise httpx.ReadTimeout(f"timed out {secret}")

    monkeypatch.setattr(ai_svc.httpx, "post", raise_timeout)
    with pytest.raises(AiProviderError) as exc_t:
        prov.generate("s", "u")
    assert "timed out" in str(exc_t.value).lower()
    assert secret not in str(exc_t.value)

    # Connection error
    def raise_conn(url: str, **kw):
        raise httpx.ConnectError(f"connect failed {secret}")

    monkeypatch.setattr(ai_svc.httpx, "post", raise_conn)
    with pytest.raises(AiProviderError) as exc_c:
        prov.generate("s", "u")
    assert secret not in str(exc_c.value)


def test_existing_ollama_and_openai_compatible_remain_compatible(monkeypatch: pytest.MonkeyPatch) -> None:
    # Ollama
    monkeypatch.setattr(
        ai_svc.httpx,
        "post",
        lambda url, **kw: httpx.Response(
            200, request=httpx.Request("POST", url), json={"message": {"content": "ollama-ok"}}
        ),
    )
    o_cfg = _gemini_cfg(provider="ollama", model="qwen2.5:7b-instruct", api_key="")
    assert o_cfg.configured is True
    assert isinstance(get_ai_provider(o_cfg), OllamaProvider)
    assert get_ai_provider(o_cfg).generate("s", "u").text == "ollama-ok"

    # OpenAI-compatible
    monkeypatch.setattr(
        ai_svc.httpx,
        "post",
        lambda url, **kw: httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": "openai-ok"}}]},
        ),
    )
    oa_cfg = _gemini_cfg(provider="openai_compatible", model="gpt-4o-mini", base_url="https://api.example.com")
    assert oa_cfg.configured is True
    assert isinstance(get_ai_provider(oa_cfg), OpenAICompatibleProvider)
    assert get_ai_provider(oa_cfg).generate("s", "u").text == "openai-ok"
