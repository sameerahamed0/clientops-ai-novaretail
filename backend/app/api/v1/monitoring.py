"""Monitoring, Health/Readiness, Prometheus Metrics, Audit Logs, and AI Evaluation routes."""

import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ai.evaluation.evaluator import run_evaluation_suite
from app.core.config import get_settings
from app.core.database import get_db
from app.models.auth import User
from app.models.knowledge import Document, DocumentStatus
from app.models.operations import AuditLog, OperationalMetricEvent
from app.security.rbac import require_permission, resolve_organization_id

router = APIRouter(prefix="/monitoring", tags=["Monitoring & Audit"])


@router.get("/health")
def health_check() -> dict:
    """Liveness probe."""
    return {
        "status": "healthy",
        "service": "clientops-ai-backend",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/ready")
def readiness_check(db: Session = Depends(get_db)) -> dict:
    """Readiness probe verifying database connectivity."""
    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}


@router.get("/metrics")
def prometheus_metrics() -> Response:
    """Prometheus-compatible metrics scrape endpoint."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@router.get("/operations")
def operational_monitoring_dashboard(
    hours: int = Query(default=24, ge=1, le=720),
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("monitoring:read")),
    db: Session = Depends(get_db),
) -> dict:
    """Return aggregated operational telemetry, AI latency, token usage, and failure counts."""
    settings = get_settings()
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    events = (
        db.query(OperationalMetricEvent)
        .filter(
            (OperationalMetricEvent.organization_id == org_id)
            | (OperationalMetricEvent.organization_id.is_(None)),
            OperationalMetricEvent.created_at >= since,
        )
        .order_by(OperationalMetricEvent.created_at.desc())
        .all()
    )

    def _summarize(mtype: str) -> dict:
        subset = [e for e in events if e.metric_type == mtype]
        if not subset:
            return {"count": 0, "failures": 0, "avg_latency_ms": 0.0}
        return {
            "count": len(subset),
            "failures": sum(1 for e in subset if not e.success),
            "avg_latency_ms": round(sum(e.latency_ms for e in subset) / len(subset), 2),
        }

    ai_events = [e for e in events if e.metric_type == "ai_request"]
    prompt_tokens = [e.tokens_prompt for e in ai_events if e.tokens_prompt is not None]
    comp_tokens = [e.tokens_completion for e in ai_events if e.tokens_completion is not None]
    token_usage = (
        {
            "available": True,
            "prompt_tokens": sum(prompt_tokens),
            "completion_tokens": sum(comp_tokens),
        }
        if prompt_tokens or comp_tokens
        else {
            "available": False,
            "reason": "Unavailable in demo adapter or provider did not return usage",
        }
    )

    doc_counts = {
        status_val: db.query(Document.id)
        .filter(Document.organization_id == org_id, Document.status == status_val)
        .count()
        for status_val in (
            DocumentStatus.PENDING.value,
            DocumentStatus.PROCESSING.value,
            DocumentStatus.COMPLETED.value,
            DocumentStatus.FAILED.value,
        )
    }

    return {
        "window_hours": hours,
        "ai_provider_mode": settings.ai_provider_mode,
        "embedding_provider_mode": settings.embedding_provider_mode,
        "api_requests": _summarize("api_request"),
        "ai_requests": _summarize("ai_request"),
        "retrieval": _summarize("retrieval"),
        "embeddings": _summarize("embedding"),
        "ingestion": _summarize("ingestion"),
        "agent_executions": _summarize("agent_execution"),
        "integrations": _summarize("integration"),
        "token_usage": token_usage,
        "document_pipeline": doc_counts,
    }


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == org_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details": json.loads(l.details_json or "{}"),
            "correlation_id": l.correlation_id,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


@router.post("/evaluation/run")
def run_ai_evaluation(
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("monitoring:read")),
    db: Session = Depends(get_db),
) -> dict:
    """Execute reproducible RAG & Ticket Classification evaluation suite."""
    return run_evaluation_suite(db, organization_id=org_id)
