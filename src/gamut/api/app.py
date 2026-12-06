"""FastAPI application factory with structured §23.1 error handling."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from gamut.api.experiments import router as experiments_router
from gamut.api.mutations import router as mutations_router


def _error_payload(
    code: str, message: str, details: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def create_app() -> FastAPI:
    """Create and configure the GAMuT FastAPI application."""
    application = FastAPI(title="GAMuT API", version="0.3.0")
    application.include_router(mutations_router)
    application.include_router(experiments_router)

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

    return application


app = create_app()
