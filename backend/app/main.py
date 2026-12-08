"""FastAPI application entrypoint with security middleware, telemetry, and error handling."""

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1 import api_v1_router
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.logging import configure_logging, correlation_id_ctx, get_logger
from app.monitoring.telemetry import (
    HTTP_REQUESTS_TOTAL,
    HTTP_REQUEST_LATENCY_SECONDS,
    init_otel_if_enabled,
    record_operational_metric,
)
from app.security.sanitization import SlidingWindowRateLimiter

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)
rate_limiter = SlidingWindowRateLimiter(settings.rate_limit_requests_per_minute)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_otel_if_enabled()
    logger.info("ClientOps AI Backend starting up (env=%s)", settings.app_env)
    yield
    logger.info("ClientOps AI Backend shutting down")


app = FastAPI(
    title="ClientOps AI Enterprise API",
    version="1.0.0",
    description="Multi-tenant Enterprise AI Implementation & Operations Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context_and_telemetry_middleware(request: Request, call_next):
    corr_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    token = correlation_id_ctx.set(corr_id)
    t0 = time.perf_counter()

    try:
        rate_limiter.check(request)
        response = await call_next(request)
        status_code = response.status_code
    except HTTPException as exc:
        status_code = exc.status_code
        response = JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    except Exception as exc:
        status_code = 500
        logger.exception("Unhandled server error: %s", type(exc).__name__)
        response = JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "correlation_id": corr_id},
        )
    finally:
        elapsed_s = time.perf_counter() - t0
        path_template = request.url.path
        HTTP_REQUESTS_TOTAL.labels(
            method=request.method, path=path_template, status_code=str(status_code)
        ).inc()
        HTTP_REQUEST_LATENCY_SECONDS.labels(
            method=request.method, path=path_template
        ).observe(elapsed_s)

        if path_template.startswith("/api/"):
            try:
                SessionLocal = get_session_factory()
                with SessionLocal() as db:
                    record_operational_metric(
                        db,
                        organization_id=None,
                        metric_type="api_request",
                        success=status_code < 500,
                        latency_ms=elapsed_s * 1000.0,
                        error_code=str(status_code) if status_code >= 400 else None,
                    )
            except Exception:
                pass
        correlation_id_ctx.reset(token)

    response.headers["X-Correlation-ID"] = corr_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/health", tags=["Health"])
def root_health():
    return {"status": "healthy", "service": "clientops-ai-backend"}


@app.get("/ready", tags=["Health"])
def root_ready():
    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}


app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
