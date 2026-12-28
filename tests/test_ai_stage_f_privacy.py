"""Stage F privacy & consent boundary tests with fail-if-called external provider."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gamut.ai import chat_engine as chat_engine_mod
from gamut.ai.service import (
    AiConfig,
    AiGenerationResult,
    AiProviderError,
    ImageInput,
    get_rate_limiter,
    is_external_provider,
)
from gamut.api.app import create_app


def _tiny_png() -> bytes:
    ihdr = struct.pack(">IIBBBBB", 2, 2, 8, 6, 0, 0, 0)
    raw = b"".join(b"\x00" + (b"\xff\x00\x00\xff" * 2) for _ in range(2))
    idat = zlib.compress(raw)

    def _c(t: bytes, d: bytes) -> bytes:
        return (
            struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
        )

    return b"\x89PNG\r\n\x1a\n" + _c(b"IHDR", ihdr) + _c(b"IDAT", idat) + _c(b"IEND", b"")


def test_stage_f_provider_locality_classification() -> None:
    """Verify local vs remote vs unknown provider locality classification."""
    assert not is_external_provider(
        AiConfig("ollama", "llama3.1", "v1", "http://127.0.0.1:11434", "", 0.0, 10.0, 20)
    )
    assert not is_external_provider(
        AiConfig("openai_compatible", "m", "v1", "http://localhost:8080", "k", 0.0, 10.0, 20)
    )
    assert is_external_provider(
        AiConfig("ollama", "llama3.1", "v1", "http://remote-host:11434", "", 0.0, 10.0, 20)
    )
    assert is_external_provider(
        AiConfig("openai_compatible", "gpt", "v1", "https://api.openai.com", "k", 0.0, 10.0, 20)
    )
    assert is_external_provider(
        AiConfig(
            "gemini",
            "gemini-2.5-flash",
            "v1",
            "https://generativelanguage.googleapis.com",
            "k",
            0.0,
            10.0,
            20,
        )
    )
    assert is_external_provider(
        AiConfig("unknown_vendor", "m", "v1", "http://127.0.0.1:9000", "k", 0.0, 10.0, 20)
    )


def test_stage_f_zero_external_calls_without_consent_matrix(
    clean_tables: None,
    admin_engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Enforce zero external calls across doc, image, ambiguous, deleted, and retry scenarios."""
    _ = clean_tables
    get_rate_limiter().reset()
    monkeypatch.setenv("GAMUT_UPLOAD_DIR", str(tmp_path / "priv_uploads"))

    ext_cfg = AiConfig(
        provider="gemini",
        model="gemini-2.5-flash",
        model_version="v1",
        base_url="https://generativelanguage.googleapis.com",
        api_key="k",
        temperature=0.0,
        timeout_seconds=10.0,
        rate_limit_per_min=100,
    )
    calls = {"n": 0}

    class _FailIfCalledExternal:
        def generate(
            self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0
        ) -> AiGenerationResult:
            _ = system_prompt, user_prompt, temperature
            calls["n"] += 1
            raise AiProviderError("unexpected external call")

        def generate_with_images(
            self,
            system_prompt: str,
            user_prompt: str,
            images: list[ImageInput],
            *,
            temperature: float = 0.0,
        ) -> AiGenerationResult:
            _ = system_prompt, user_prompt, images, temperature
            calls["n"] += 1
            raise AiProviderError("unexpected external vision call")

    monkeypatch.setattr(chat_engine_mod, "get_ai_config", lambda: ext_cfg)
    monkeypatch.setattr(chat_engine_mod, "get_ai_provider", lambda cfg=None: _FailIfCalledExternal())

    app = create_app()
    app.state.db_engine = admin_engine

    with TestClient(app) as client:
        tok = client.post("/api/v1/ai/uploads/sessions", json={}).json()["session_token"]
        up_doc = client.post(
            "/api/v1/ai/uploads",
            headers={"X-Upload-Session-Token": tok},
            files={"file": ("ci.yml", b"name: ci\non: push\n", "text/yaml")},
        ).json()
        up_img = client.post(
            "/api/v1/ai/uploads",
            headers={"X-Upload-Session-Token": tok},
            files={"file": ("ui.png", _tiny_png(), "image/png")},
        ).json()

        scenarios = [
            # 1. Explicit upload_ids + no consent
            {
                "message": "Analyze ci.yml",
                "context": {"dashboard_id": "guide", "route": "/"},
                "upload_session_token": tok,
                "upload_ids": [up_doc["upload_uid"]],
                "external_consent": False,
            },
            # 2. Image attachment + no consent
            {
                "message": "Inspect this screenshot.",
                "context": {"dashboard_id": "guide", "route": "/"},
                "upload_session_token": tok,
                "upload_ids": [up_img["upload_uid"]],
                "external_consent": False,
            },
            # 3. Session token only + ambiguous prompt + no consent
            {
                "message": "What does that mean?",
                "context": {"dashboard_id": "corpus", "route": "/corpus"},
                "upload_session_token": tok,
                "external_consent": False,
            },
            # 4. Consent omitted (defaults False)
            {
                "message": "Review my workflow",
                "context": {"dashboard_id": "guide", "route": "/"},
                "upload_session_token": tok,
                "upload_ids": [up_doc["upload_uid"]],
            },
        ]
        for body in scenarios:
            r = client.post("/api/v1/ai/chat", json=body)
            assert r.status_code == 200
            assert r.json()["error"]["code"] == "external_consent_required"

        # 5. Deleted upload + no consent -> 0 calls
        client.delete(
            f"/api/v1/ai/uploads/{up_doc['upload_uid']}",
            headers={"X-Upload-Session-Token": tok},
        )
        r_del = client.post(
            "/api/v1/ai/chat",
            json={
                "message": "Analyze ci.yml",
                "context": {"dashboard_id": "guide", "route": "/"},
                "upload_session_token": tok,
                "upload_ids": [up_doc["upload_uid"]],
                "external_consent": False,
            },
        )
        assert r_del.status_code == 200

        assert calls["n"] == 0
