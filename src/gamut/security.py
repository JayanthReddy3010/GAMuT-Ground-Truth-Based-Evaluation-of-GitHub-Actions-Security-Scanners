"""Production security helpers: API token authentication and sliding-window rate limiting."""

from __future__ import annotations

import hmac
import os
import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse

_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_PLACEHOLDER_PREFIXES = ("CHANGE_ME", "REPLACE_ME", "YOUR_")


def is_production_env() -> bool:
    """Return True when GAMUT_ENV is explicitly set to production."""
    return os.environ.get("GAMUT_ENV", "development").strip().lower() == "production"


def get_configured_api_tokens() -> tuple[str, ...]:
    """Load configured API bearer/key tokens from GAMUT_API_TOKENS or GAMUT_API_TOKEN."""
    raw_multi = os.environ.get("GAMUT_API_TOKENS", "").strip()
    raw_single = os.environ.get("GAMUT_API_TOKEN", "").strip()
    tokens: list[str] = []
    if raw_multi:
        tokens.extend(t.strip() for t in raw_multi.split(",") if t.strip())
    if raw_single and raw_single not in tokens:
        tokens.append(raw_single)
    return tuple(tokens)


def validate_production_security_config() -> None:
    """Fail fast in production if required API token or CORS origins are missing/unsafe."""
    if not is_production_env():
        return
    tokens = get_configured_api_tokens()
    if not tokens:
        raise RuntimeError(
            "GAMUT_API_TOKEN (or GAMUT_API_TOKENS) must be set when GAMUT_ENV=production"
        )
    for tok in tokens:
        if len(tok) < 24 or tok.upper().startswith(_PLACEHOLDER_PREFIXES):
            raise RuntimeError(
                "Configured GAMUT_API_TOKEN is too short (<24 chars) or uses a placeholder value"
            )
    cors_raw = os.environ.get("GAMUT_CORS_ORIGINS", "").strip()
    if not cors_raw or "*" in cors_raw:
        raise RuntimeError(
            "GAMUT_CORS_ORIGINS must list explicit origin(s) without '*' when GAMUT_ENV=production"
        )


def extract_request_token(request: Request) -> str | None:
    """Extract Bearer token or X-API-Key header from an incoming HTTP request."""
    auth = request.headers.get("authorization", "").strip()
    if auth.lower().startswith("bearer "):
        tok = auth[7:].strip()
        if tok:
            return tok
    api_key = request.headers.get("x-api-key", "").strip()
    return api_key or None


def is_authorized_token(candidate: str | None, valid_tokens: tuple[str, ...]) -> bool:
    """Constant-time token verification against configured API tokens."""
    if not candidate:
        return False
    return any(hmac.compare_digest(candidate, expected) for expected in valid_tokens)


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-IP sliding-window rate limiter for mutating requests."""

    def __init__(self, max_requests_per_min: int = 60) -> None:
        self._limit = max_requests_per_min
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, client_ip: str) -> bool:
        if self._limit <= 0:
            return True
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            q = self._buckets[client_ip]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self._limit:
                return False
            q.append(now)
            return True


def unauthorized_response() -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content={
            "error": {
                "code": "unauthorized",
                "message": "Authentication required for mutating API operations.",
                "details": {},
            }
        },
        headers={"WWW-Authenticate": "Bearer"},
    )


def rate_limited_response() -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "rate_limited",
                "message": "Too many requests; retry shortly.",
                "details": {},
            }
        },
    )


def requires_write_auth(request: Request) -> bool:
    """Return True for mutating API endpoints under /api/."""
    return request.method.upper() in _MUTATING_METHODS and request.url.path.startswith("/api/")


def resolve_client_ip(request: Request) -> str:
    """Resolve client IP, honoring proxy headers only when GAMUT_TRUST_PROXY_HEADERS=1."""
    if os.environ.get("GAMUT_TRUST_PROXY_HEADERS", "0").strip() in {"1", "true", "yes"}:
        x_real_ip = request.headers.get("x-real-ip", "").strip()
        if x_real_ip:
            return x_real_ip
        xff = request.headers.get("x-forwarded-for", "").strip()
        if xff:
            return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
