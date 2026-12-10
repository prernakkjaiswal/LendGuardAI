"""LendGuard AI FastAPI application entrypoint."""

from collections import defaultdict, deque
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.routes.audit import router as audit_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description=(
            "Borrower-protection & loan contract risk auditor under RBI KFS and "
            "Gold/Silver Collateral regulations."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.cors_origin_regex or None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    request_buckets: dict[str, deque[float]] = defaultdict(deque)

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        limit = settings.rate_limit_per_minute
        if limit > 0 and request.url.path != "/health":
            forwarded = request.headers.get("x-forwarded-for", "")
            client_ip = (
                forwarded.split(",")[0].strip()
                if forwarded
                else (request.client.host if request.client else "unknown")
            )
            now = time.monotonic()
            window = request_buckets[client_ip]
            while window and now - window[0] > 60.0:
                window.popleft()
            if len(window) >= limit:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please wait a minute and retry."},
                )
            window.append(now)
        return await call_next(request)

    @app.get("/health", tags=["Health"])
    async def health_check() -> dict[str, str]:
        return {"status": "ok", "service": settings.app_name}

    app.include_router(audit_router, prefix=settings.api_prefix)
    if settings.api_prefix != "/api":
        app.include_router(audit_router, prefix="/api")
    return app


app = create_app()
