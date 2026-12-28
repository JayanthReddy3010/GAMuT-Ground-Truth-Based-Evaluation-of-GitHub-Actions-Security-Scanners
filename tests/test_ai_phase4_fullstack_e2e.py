"""Phase 4 full-stack Playwright <-> FastAPI <-> gamut_test integration test (AI-P4-R02)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

import pytest
import uvicorn
from sqlalchemy import text
from sqlalchemy.orm import Session

from gamut.ai import engine as engine_mod
from gamut.ai import evidence as ev_mod
from gamut.ai.service import AiConfig, AiGenerationResult, get_rate_limiter
from gamut.api.app import create_app

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ai_evidence import _seed_sample_db  # noqa: E402


class _FullStackFakeProvider:
    def generate(
        self, system_prompt: str, user_prompt: str, *, temperature: float = 0.0
    ) -> AiGenerationResult:
        _ = system_prompt, temperature
        marker = "Authorized evidence bundle (read-only):\n"
        start = user_prompt.index(marker) + len(marker)
        raw_bundle = json.loads(user_prompt[start:].splitlines()[0])
        etype = raw_bundle["explanation_type"]

        if etype == "finding":
            # Intentionally invalid/ungrounded output to exercise real backend 6-category validator.
            payload: dict[str, Any] = {
                "summary": "Ungrounded claim citing workflow:999999 and 98.76%.",
                "claims": [
                    {
                        "claim_id": "c1",
                        "claim_type": "evidence_observation",
                        "statement": "Fabricated reference workflow:999999 with 98.76%.",
                        "cited_refs": ["workflow:999999"],
                        "entity_refs": [],
                        "metric_ref": None,
                    }
                ],
                "limitations_acknowledged": [],
                "uncertainty": None,
            }
        else:
            ref0 = raw_bundle["evidence_refs"][0]
            ent0 = raw_bundle["entities"][0]["ref"]
            claims: list[dict[str, Any]] = [
                {
                    "claim_id": "c1",
                    "claim_type": "evidence_observation",
                    "statement": f"Observed authorized evidence for {ref0}.",
                    "cited_refs": [ref0],
                    "entity_refs": [ent0],
                    "metric_ref": None,
                }
            ]
            metrics = raw_bundle.get("metrics") or []
            if metrics:
                m0 = metrics[0]
                sid: int | None = None
                ent_ref = m0.get("entity_ref")
                if isinstance(ent_ref, str) and ent_ref.startswith("scanner:"):
                    sid = int(ent_ref.split(":", 1)[1])
                claims.append(
                    {
                        "claim_id": "c2",
                        "claim_type": "metric_statement",
                        "statement": f"Metric {m0['name']} is {m0['value']}.",
                        "cited_refs": [m0["metric_id"]],
                        "entity_refs": [ent_ref] if ent_ref else [],
                        "metric_ref": {
                            "metric_id": m0["metric_id"],
                            "metric_name": m0["name"],
                            "scanner_id": sid,
                            "experiment_id": raw_bundle["scope"]["experiment_id"],
                            "tolerance": raw_bundle["scope"]["tolerance"],
                            "weakness_class": m0.get("weakness_class"),
                        },
                    }
                )
            payload = {
                "summary": f"Fullstack grounded {etype} summary citing {ref0}.",
                "claims": claims,
                "limitations_acknowledged": list((raw_bundle.get("limitations") or [])[:1]),
                "uncertainty": "Scoped to provided evidence bundle.",
            }

        return AiGenerationResult(
            text=json.dumps(payload),
            model="llama3.1",
            model_version="fullstack-test-v1",
            provider="ollama",
        )


def _benchmark_counts(db: Session) -> dict[str, int]:
    tables = (
        "workflow",
        "variant",
        "case",
        "experiment",
        "execution",
        "finding",
        "match",
        "audit",
        "finding_label",
    )
    return {
        tbl: int(db.execute(text(f"SELECT COUNT(*) FROM public.{tbl}")).scalar_one() or 0)
        for tbl in tables
    }


class _NoSignalServer(uvicorn.Server):
    def install_signal_handlers(self) -> None:
        return None


def test_fullstack_playwright_to_fastapi_gamut_test(
    clean_tables: None,
    admin_engine,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """AI-P4-R02: Real browser -> vite preview -> FastAPI -> gamut_test -> real validators."""
    _ = clean_tables
    get_rate_limiter().reset()
    monkeypatch.setattr(
        ev_mod,
        "_ALLOWED_STORAGE_ROOTS",
        (*ev_mod._ALLOWED_STORAGE_ROOTS, tmp_path),
    )

    with Session(admin_engine) as db:
        ids = _seed_sample_db(db, tmp_path)
        before_counts = _benchmark_counts(db)

    cfg = AiConfig(
        provider="ollama",
        model="llama3.1",
        model_version="fullstack-test-v1",
        base_url="http://127.0.0.1:11434",
        api_key="",
        temperature=0.0,
        timeout_seconds=10.0,
        rate_limit_per_min=100,
    )
    monkeypatch.setattr(engine_mod, "get_ai_config", lambda: cfg)
    monkeypatch.setattr(engine_mod, "get_ai_provider", lambda cfg=None: _FullStackFakeProvider())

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
        # Wait until FastAPI server responds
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
        env["GAMUT_FULLSTACK_E2E"] = "1"
        env["GAMUT_API_PROXY_TARGET"] = f"http://127.0.0.1:{backend_port}"
        env["GAMUT_PLAYWRIGHT_PORT"] = str(frontend_port)
        env["GAMUT_UPLOAD_WORKFLOW_ID"] = str(ids["wf_up"])
        env["GAMUT_FINDING_ID"] = str(ids["f_a"])

        proc = subprocess.run(
            ["npx", "playwright", "test", "tests/e2e/ai-explain-fullstack.spec.ts"],
            cwd=str(frontend_dir),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert proc.returncode == 0, (
            f"Fullstack Playwright failed (rc={proc.returncode}).\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    finally:
        server.should_exit = True
        server_thread.join(timeout=10.0)

    with Session(admin_engine) as db:
        assert _benchmark_counts(db) == before_counts
