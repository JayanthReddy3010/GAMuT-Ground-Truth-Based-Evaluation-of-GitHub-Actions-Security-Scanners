"""Stage E genuine Chromium -> Vite -> FastAPI -> PostgreSQL upload full-stack test."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

import pytest
import uvicorn
from sqlalchemy import text
from sqlalchemy.orm import Session

from gamut.ai import chat_engine as chat_engine_mod
from gamut.ai.service import AiConfig, AiGenerationResult, ImageInput, get_rate_limiter
from gamut.api.app import create_app


class _StageEFullStackFakeProvider:
    def generate(
        self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0
    ) -> AiGenerationResult:
        _ = system_prompt, temperature
        ref = "upload:missing:0"
        for line in user_prompt.splitlines():
            if "BEGIN UNTRUSTED UPLOAD EVIDENCE [" in line:
                ref = line.split("[", 1)[1].split("]", 1)[0]
                break
        payload = {
            "answer": f"Verified uploaded workflow job build [{ref}].",
            "cited_refs": [ref],
            "limitations": [],
        }
        return AiGenerationResult(
            text=json.dumps(payload),
            model="llama3.1",
            model_version="stage-e-fullstack-v1",
            provider="ollama",
        )

    def generate_with_images(
        self,
        system_prompt: str,
        user_prompt: str,
        images: list[ImageInput],
        *,
        temperature: float = 0.0,
    ) -> AiGenerationResult:
        _ = system_prompt, user_prompt, temperature
        return AiGenerationResult(
            text=json.dumps(
                {
                    "answer": f"Inspected {len(images)} uploaded image(s).",
                    "cited_refs": [],
                    "limitations": [],
                }
            ),
            model="llava",
            model_version="stage-e-fullstack-v1",
            provider="ollama",
        )


class _NoSignalServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        return None


def test_stage_e_fullstack_playwright_to_fastapi_gamut_test(
    clean_tables: None,
    admin_engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Real Chromium -> Vite preview -> FastAPI -> PostgreSQL on gamut_test for Stage E uploads."""
    _ = clean_tables
    get_rate_limiter().reset()
    monkeypatch.setenv("GAMUT_UPLOAD_DIR", str(tmp_path / "stage_e_uploads"))

    with Session(admin_engine) as db:
        before_wf = int(db.execute(text("SELECT COUNT(*) FROM public.workflow")).scalar_one() or 0)

    cfg = AiConfig(
        provider="ollama",
        model="llama3.1",
        model_version="stage-e-fullstack-v1",
        base_url="http://127.0.0.1:11434",
        api_key="",
        temperature=0.0,
        timeout_seconds=10.0,
        rate_limit_per_min=100,
    )
    monkeypatch.setattr(chat_engine_mod, "get_ai_config", lambda: cfg)
    monkeypatch.setattr(
        chat_engine_mod, "get_ai_provider", lambda cfg=None: _StageEFullStackFakeProvider()
    )

    app = create_app()
    app.state.db_engine = admin_engine

    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        backend_port = int(s.getsockname()[1])
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        frontend_port = int(s.getsockname()[1])

    uv_config = uvicorn.Config(app, host="127.0.0.1", port=backend_port, log_level="warning")
    server = _NoSignalServer(uv_config)
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    try:
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{backend_port}/openapi.json", timeout=2.0) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(0.2)
        else:
            raise RuntimeError(f"Isolated FastAPI server failed to become ready on 127.0.0.1:{backend_port}")

        frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
        env = dict(os.environ)
        env["GAMUT_STAGE_E_FULLSTACK_E2E"] = "1"
        env["GAMUT_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"
        env["GAMUT_PLAYWRIGHT_PORT"] = str(frontend_port)

        proc = subprocess.run(
            [
                "npx",
                "playwright",
                "test",
                "tests/e2e/ai-uploads-fullstack.spec.ts",
                "--workers=1",
            ],
            cwd=str(frontend_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert proc.returncode == 0, (
            f"Stage E fullstack Playwright failed (rc={proc.returncode}).\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    finally:
        server.should_exit = True
        server_thread.join(timeout=10.0)

    with Session(admin_engine) as db:
        after_wf = int(db.execute(text("SELECT COUNT(*) FROM public.workflow")).scalar_one() or 0)
        assert after_wf == before_wf
