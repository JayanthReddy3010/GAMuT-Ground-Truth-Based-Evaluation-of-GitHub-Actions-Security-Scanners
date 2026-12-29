"""FastAPI application factory with structured §23.1 error handling."""

from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from gamut.api.ai import router as ai_router
from gamut.api.ai_uploads import router as ai_uploads_router
from gamut.api.audit import router as audit_router
from gamut.api.corpus import router as corpus_router
from gamut.api.evaluation import router as evaluation_router
from gamut.api.experiments import router as experiments_router
from gamut.api.lab import router as lab_router
from gamut.api.mutations import router as mutations_router
from gamut.api.part_a import router as part_a_router
from gamut.api.uploads import router as uploads_router
from gamut.config import compute_runtime_fingerprint, get_cors_origins
from gamut.db.engine import create_app_engine
from gamut.security import (
    SlidingWindowRateLimiter,
    extract_request_token,
    get_configured_api_tokens,
    is_authorized_token,
    is_production_env,
    rate_limited_response,
    requires_write_auth,
    unauthorized_response,
    validate_production_security_config,
)
from gamut.worker.manager import WorkerManager

logger = logging.getLogger(__name__)


def _error_payload(
    code: str, message: str, details: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}


@asynccontextmanager
async def _lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Start and gracefully stop the supervised background scanner worker."""
    existing_engine = getattr(application.state, "db_engine", None)
    owns_engine = existing_engine is None
    engine = existing_engine or create_app_engine()
    if owns_engine:
        application.state.db_engine = engine
    manager = getattr(application.state, "worker_manager", None)
    if manager is None:
        manager = WorkerManager(engine=engine)
        application.state.worker_manager = manager
    manager.start()
    try:
        yield
    finally:
        manager.stop(timeout=5.0)
        if owns_engine:
            engine.dispose()


def create_app() -> FastAPI:
    """Create and configure the GAMuT FastAPI application."""
    validate_production_security_config()
    application = FastAPI(title="GAMuT API", version="0.4.0", lifespan=_lifespan)
    application.state.source_fingerprint = compute_runtime_fingerprint()
    default_rate = 60 if is_production_env() else 0
    rate_limit_rpm = int(os.environ.get("GAMUT_WRITE_RATE_LIMIT_PER_MIN", str(default_rate)))
    write_limiter = SlidingWindowRateLimiter(max_requests_per_min=rate_limit_rpm)

    @application.middleware("http")
    async def security_and_rate_limit_middleware(request: Request, call_next: Any) -> Any:
        if requires_write_auth(request):
            client_ip = request.client.host if request.client else "unknown"
            if not write_limiter.allow(client_ip):
                return rate_limited_response()
            tokens = get_configured_api_tokens()
            if tokens or is_production_env():
                if not is_authorized_token(extract_request_token(request), tokens):
                    return unauthorized_response()
        return await call_next(request)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=get_cors_origins(),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(mutations_router)
    application.include_router(lab_router)
    application.include_router(uploads_router)
    application.include_router(experiments_router)
    application.include_router(evaluation_router)
    application.include_router(audit_router)
    application.include_router(corpus_router)
    application.include_router(part_a_router)
    application.include_router(ai_uploads_router)
    application.include_router(ai_router)

    @application.exception_handler(HTTPException)
    async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict) and "code" in exc.detail and "message" in exc.detail:
            body = {
                "error": {
                    "code": str(exc.detail["code"]),
                    "message": str(exc.detail["message"]),
                    "details": exc.detail.get("details") or {},
                }
            }
        else:
            body = _error_payload(f"http_{exc.status_code}", str(exc.detail))
        return JSONResponse(status_code=exc.status_code, content=body)

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_payload(
                "request_validation_error",
                "Invalid request payload",
                {"errors": exc.errors()},
            ),
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled API exception: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content=_error_payload(
                "internal_server_error",
                "Internal server error",
            ),
        )

    @application.get("/api/v1/ready")
    def readiness_check() -> JSONResponse:
        """Readiness probe verifying PostgreSQL connectivity for load balancers/orchestrators."""
        from sqlalchemy import text

        engine = getattr(application.state, "db_engine", None)
        if engine is None:
            return JSONResponse(status_code=503, content={"status": "unavailable", "database": "uninitialized"})
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1")).scalar_one()
        except Exception as exc:
            return JSONResponse(
                status_code=503,
                content={"status": "unavailable", "database": type(exc).__name__},
            )
        return JSONResponse(
            status_code=200,
            content={
                "status": "ready",
                "database": "ok",
                "environment": "production" if is_production_env() else "development",
                "auth_enforced": bool(get_configured_api_tokens()) or is_production_env(),
            },
        )

    return application


app = create_app()
