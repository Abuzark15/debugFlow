from __future__ import annotations

import time
import uuid
from collections import deque
from typing import Any, Callable, Coroutine

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from dotenv import load_dotenv

from app.api.routes.analyze import router as analyze_router
from app.core.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)


class _InMemoryRateLimiter:
    """
    Minimal in-memory rate limiter for local MVP use.

    Replace with a distributed store (Redis) for multi-worker deployments.
    """

    def __init__(self, *, limit: int, window_seconds: int) -> None:
        self._limit = max(1, int(limit))
        self._window = max(1, int(window_seconds))
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = time.time()
        q = self._hits.setdefault(key, deque())
        cutoff = now - self._window
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= self._limit:
            return False
        q.append(now)
        return True


def create_app() -> FastAPI:
    # Load `.env` early for local development.
    load_dotenv()

    settings = get_settings()
    limiter = _InMemoryRateLimiter(
        limit=settings.rate_limit_requests,
        window_seconds=settings.rate_limit_window_seconds,
    )

    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # ---- Middleware -----
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_origin_regex=settings.cors_allow_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Process-Time-Ms"],
    )

    @app.middleware("http")
    async def request_timing_middleware(
        request: Request, call_next: Callable[[Request], Coroutine[Any, Any, Any]]
    ) -> Any:
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            elapsed_ms = int((time.perf_counter() - start) * 1000)
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        return response

    @app.middleware("http")
    async def request_id_middleware(
        request: Request, call_next: Callable[[Request], Coroutine[Any, Any, Any]]
    ) -> Any:
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.middleware("http")
    async def rate_limit_middleware(
        request: Request, call_next: Callable[[Request], Coroutine[Any, Any, Any]]
    ) -> Any:
        # Allow unlimited health checks.
        if request.url.path == "/health":
            return await call_next(request)

        client_ip = (request.client.host if request.client else "unknown").strip()
        if not limiter.allow(client_ip):
            return JSONResponse(
                status_code=429,
                content={
                    "success": False,
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "Too many requests. Please slow down.",
                        "details": {
                            "limit": settings.rate_limit_requests,
                            "window_seconds": settings.rate_limit_window_seconds,
                        },
                    },
                },
            )
        return await call_next(request)

    # ---- Exception handling (centralized API error format) ----
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
        code = str(detail.get("code") or "HTTP_ERROR")
        message = str(detail.get("message") or "Request failed.")
        return JSONResponse(
            status_code=exc.status_code,
            content={"success": False, "error": {"code": code, "message": message, "details": detail.get("details")}},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed.",
                    "details": exc.errors(),
                },
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "Unexpected server error.",
                },
            },
        )

    # ---- Routes ----
    app.include_router(analyze_router, prefix="/api", tags=["Analyze"])

    @app.get("/health", tags=["Health"])
    async def health_check() -> dict[str, Any]:
        return {
            "success": True,
            "data": {
                "status": "ok",
                "app": settings.app_name,
            },
        }

    @app.on_event("startup")
    async def on_startup() -> None:
        logger.info(
            "Starting %s (debug=%s, env=%s)",
            settings.app_name,
            settings.debug,
            settings.environment,
        )
        if not settings.gemini_api_key:
            logger.warning("GEMINI_API_KEY is not set. /api/analyze will fail until set.")

    return app


app = create_app()
