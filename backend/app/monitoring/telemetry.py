"""Prometheus metrics, OpenTelemetry setup, audit logging, and operational metric recording."""

import json
from typing import Any

from prometheus_client import Counter, Histogram
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import correlation_id_ctx, get_logger
from app.models.operations import AuditLog, OperationalMetricEvent

logger = get_logger(__name__)

# Prometheus metrics
HTTP_REQUESTS_TOTAL = Counter(
    "clientops_http_requests_total",
    "Total HTTP API requests",
    ["method", "path", "status_code"],
)
HTTP_REQUEST_LATENCY_SECONDS = Histogram(
    "clientops_http_request_latency_seconds",
    "HTTP API request latency in seconds",
    ["method", "path"],
)
AI_REQUESTS_TOTAL = Counter(
    "clientops_ai_requests_total",
    "Total AI generation / RAG / agent requests",
    ["operation", "provider_mode", "status"],
)
AI_LATENCY_SECONDS = Histogram(
    "clientops_ai_latency_seconds",
    "AI operation latency in seconds",
    ["operation"],
)
INGESTION_EVENTS_TOTAL = Counter(
    "clientops_ingestion_events_total",
    "Document ingestion job outcomes",
    ["status"],
)
INTEGRATION_CALLS_TOTAL = Counter(
    "clientops_integration_calls_total",
    "External integration and webhook processing counts",
    ["adapter", "status"],
)


def init_otel_if_enabled() -> None:
    """Initialize OpenTelemetry TracerProvider when ENABLE_OTEL=true."""
    settings = get_settings()
    if not settings.enable_otel:
        return
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider

        resource = Resource.create({"service.name": settings.otel_service_name})
        provider = TracerProvider(resource=resource)
        trace.set_tracer_provider(provider)
        logger.info("OpenTelemetry TracerProvider initialized")
    except Exception as exc:
        logger.warning("OpenTelemetry initialization skipped: %s", exc)


def record_audit_log(
    db: Session,
    *,
    organization_id: str,
    user_id: str | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
    commit: bool = True,
) -> AuditLog:
    """Write an immutable audit log record scoped to the organization."""
    entry = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details_json=json.dumps(details or {}, default=str),
        ip_address=ip_address,
        correlation_id=correlation_id_ctx.get(),
    )
    db.add(entry)
    if commit:
        db.commit()
        db.refresh(entry)
    return entry


def record_operational_metric(
    db: Session,
    *,
    organization_id: str | None,
    metric_type: str,
    success: bool,
    latency_ms: float,
    tokens_prompt: int | None = None,
    tokens_completion: int | None = None,
    provider_mode: str | None = None,
    error_code: str | None = None,
    commit: bool = True,
) -> OperationalMetricEvent:
    """Persist operational telemetry event for the Monitoring dashboard."""
    event = OperationalMetricEvent(
        organization_id=organization_id,
        metric_type=metric_type,
        success=success,
        latency_ms=round(latency_ms, 2),
        tokens_prompt=tokens_prompt,
        tokens_completion=tokens_completion,
        provider_mode=provider_mode,
        error_code=error_code,
    )
    db.add(event)
    if commit:
        db.commit()
    return event
