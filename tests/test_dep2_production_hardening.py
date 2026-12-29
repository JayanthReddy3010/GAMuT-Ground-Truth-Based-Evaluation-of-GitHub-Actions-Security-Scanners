"""Regression tests for DEP-2 production hardening (auth, rate-limit, readiness, scanner guards)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from gamut.api.app import create_app
from gamut.scanners.docker_runner import build_docker_argv
from gamut.scanners.models import ExecutionConfig, ScannerSpec


def _dummy_spec() -> ScannerSpec:
    return ScannerSpec(
        name="zizmor",
        version="1.33.1",
        tier="1",
        image="gamut-zizmor:phase1",
        image_digest="sha256:0000000000000000000000000000000000000000000000000000000000000000",
        input_shape="file",
        default_invocation="zizmor",
        config_hash="cfg",
    )


def test_production_config_requires_strong_token_and_explicit_cors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GAMUT_ENV", "production")
    monkeypatch.delenv("GAMUT_API_TOKEN", raising=False)
    monkeypatch.delenv("GAMUT_API_TOKENS", raising=False)
    monkeypatch.setenv("GAMUT_CORS_ORIGINS", "https://gamut.example")
    with pytest.raises(RuntimeError, match="GAMUT_API_TOKEN"):
        create_app()

    monkeypatch.setenv("GAMUT_API_TOKEN", "CHANGE_ME_STRONG_PRODUCTION_API_TOKEN_32_CHARS")
    with pytest.raises(RuntimeError, match="placeholder"):
        create_app()

    monkeypatch.setenv("GAMUT_API_TOKEN", "a" * 32)
    monkeypatch.setenv("GAMUT_CORS_ORIGINS", "*")
    with pytest.raises(RuntimeError, match="GAMUT_CORS_ORIGINS"):
        create_app()


def test_production_auth_middleware_and_rate_limiter(
    app_engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GAMUT_ENV", "production")
    monkeypatch.setenv("GAMUT_API_TOKEN", "prod-secret-token-value-1234567890")
    monkeypatch.setenv("GAMUT_CORS_ORIGINS", "https://gamut.example")
    monkeypatch.setenv("GAMUT_AUTO_WORKER", "0")
    monkeypatch.setenv("GAMUT_WRITE_RATE_LIMIT_PER_MIN", "3")

    prod_app = create_app()
    prod_app.state.db_engine = app_engine
    client = TestClient(prod_app)

    # Public read-only endpoints remain accessible without token
    assert client.get("/api/v1/health").status_code == 200
    ready = client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"
    assert ready.json()["auth_enforced"] is True

    # Mutating endpoints reject missing or wrong token
    r_no_auth = client.post("/api/v1/mutations/preview", json={})
    assert r_no_auth.status_code == 401
    assert r_no_auth.json()["error"]["code"] == "unauthorized"

    r_bad_auth = client.post(
        "/api/v1/mutations/preview",
        json={},
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert r_bad_auth.status_code == 401

    # Valid Bearer token passes auth (422 from schema validation on empty body, not 401)
    r_ok = client.post(
        "/api/v1/mutations/preview",
        json={},
        headers={"Authorization": "Bearer prod-secret-token-value-1234567890"},
    )
    assert r_ok.status_code == 422

    # Third mutating request within 1 minute hits rate limiter (limit=2)
    r_rate = client.post(
        "/api/v1/mutations/preview",
        json={},
        headers={"X-API-Key": "prod-secret-token-value-1234567890"},
    )
    assert r_rate.status_code == 429
    assert r_rate.json()["error"]["code"] == "rate_limited"


def test_scanner_build_docker_argv_rejects_unsafe_config() -> None:
    spec = _dummy_spec()
    with pytest.raises(ValueError, match="network"):
        build_docker_argv(
            spec=spec,
            cfg=ExecutionConfig(network="host"),
            mounts=(),
            scanner_args=(),
        )
    with pytest.raises(ValueError, match="timeout_seconds"):
        build_docker_argv(
            spec=spec,
            cfg=ExecutionConfig(timeout_seconds=0),
            mounts=(),
            scanner_args=(),
        )
    with pytest.raises(ValueError, match="pids_limit"):
        build_docker_argv(
            spec=spec,
            cfg=ExecutionConfig(pids_limit=2048),
            mounts=(),
            scanner_args=(),
        )

    argv = build_docker_argv(
        spec=spec,
        cfg=ExecutionConfig(),
        mounts=("/tmp/work:/work:ro",),
        scanner_args=("/work/wf.yml",),
    )
    assert "--network=none" in argv
    assert "--cap-drop=ALL" in argv
    assert "--security-opt=no-new-privileges" in argv
    assert "--pids-limit=128" in argv


def test_proxy_forwarded_ip_isolates_visitor_rate_limits(
    app_engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GAMUT_ENV", "production")
    monkeypatch.setenv("GAMUT_API_TOKEN", "prod-secret-token-value-1234567890")
    monkeypatch.setenv("GAMUT_CORS_ORIGINS", "https://gamut.example")
    monkeypatch.setenv("GAMUT_AUTO_WORKER", "0")
    monkeypatch.setenv("GAMUT_TRUST_PROXY_HEADERS", "1")
    monkeypatch.setenv("GAMUT_WRITE_RATE_LIMIT_PER_MIN", "1")

    prod_app = create_app()
    prod_app.state.db_engine = app_engine
    client = TestClient(prod_app)

    r1 = client.post(
        "/api/v1/mutations/preview",
        json={},
        headers={
            "Authorization": "Bearer prod-secret-token-value-1234567890",
            "X-Real-IP": "203.0.113.10",
        },
    )
    assert r1.status_code == 422

    # Same visitor hits rate limit
    r1_dup = client.post(
        "/api/v1/mutations/preview",
        json={},
        headers={
            "Authorization": "Bearer prod-secret-token-value-1234567890",
            "X-Real-IP": "203.0.113.10",
        },
    )
    assert r1_dup.status_code == 429

    # Different visitor IP has its own bucket
    r2 = client.post(
        "/api/v1/mutations/preview",
        json={},
        headers={
            "Authorization": "Bearer prod-secret-token-value-1234567890",
            "X-Real-IP": "203.0.113.20",
        },
    )
    assert r2.status_code == 422
