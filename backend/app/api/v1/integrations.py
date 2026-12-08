"""External Integrations, NovaRetail Demo Commerce Adapter, and Webhook routes."""

import json
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.integrations.commerce import NovaRetailDemoCommerceAdapter
from app.integrations.connector import ConnectorConfig, HttpExternalConnector
from app.integrations.webhooks import process_incoming_webhook
from app.models.auth import Organization, User
from app.models.operations import IntegrationConnector, WebhookEvent, WebhookSubscription
from app.monitoring.telemetry import record_audit_log
from app.schemas.domain import (
    ConnectorCreateRequest,
    IncomingWebhookPayload,
    WebhookSubscriptionCreate,
)
from app.security.rbac import require_permission, resolve_organization_id

router = APIRouter(prefix="/integrations", tags=["Integrations & Commerce"])


@router.get("/connectors")
def list_connectors(
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = (
        db.query(IntegrationConnector)
        .filter(IntegrationConnector.organization_id == org_id)
        .order_by(IntegrationConnector.created_at.desc())
        .all()
    )
    return [
        {
            "id": c.id,
            "name": c.name,
            "connector_type": c.connector_type,
            "adapter_key": c.adapter_key,
            "base_url": c.base_url,
            "auth_type": c.auth_type,
            "is_enabled": c.is_enabled,
            "is_demo_adapter": c.is_demo_adapter,
            "last_status": c.last_status,
            "last_health_check_at": c.last_health_check_at.isoformat()
            if c.last_health_check_at
            else None,
        }
        for c in rows
    ]


@router.post("/connectors", status_code=status.HTTP_201_CREATED)
def create_connector(
    payload: ConnectorCreateRequest,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("integrations:manage")),
    db: Session = Depends(get_db),
) -> dict:
    connector = IntegrationConnector(
        organization_id=org_id,
        name=payload.name.strip(),
        connector_type=payload.connector_type,
        adapter_key=payload.adapter_key.strip(),
        base_url=payload.base_url.strip(),
        auth_type=payload.auth_type,
        is_demo_adapter=payload.is_demo_adapter,
        last_status="healthy" if payload.is_demo_adapter else "configured",
    )
    db.add(connector)
    db.commit()
    db.refresh(connector)
    record_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="integration.connector_created",
        resource_type="integration_connector",
        resource_id=connector.id,
        details={"name": connector.name, "is_demo_adapter": connector.is_demo_adapter},
    )
    return {
        "id": connector.id,
        "name": connector.name,
        "connector_type": connector.connector_type,
        "adapter_key": connector.adapter_key,
        "is_demo_adapter": connector.is_demo_adapter,
        "last_status": connector.last_status,
    }


@router.post("/connectors/{connector_id}/health-check")
def check_connector_health(
    connector_id: str,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> dict:
    c = (
        db.query(IntegrationConnector)
        .filter(
            IntegrationConnector.id == connector_id,
            IntegrationConnector.organization_id == org_id,
        )
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Connector not found")

    if c.is_demo_adapter:
        res = {"status": "healthy", "adapter": c.adapter_key, "mode": "demo_simulator"}
    else:
        http_conn = HttpExternalConnector(
            ConnectorConfig(name=c.name, base_url=c.base_url, auth_type=c.auth_type)
        )
        res = http_conn.health_check()

    c.last_status = res["status"]
    c.last_health_check_at = datetime.now(timezone.utc)
    db.commit()
    return res


@router.get("/commerce/customers")
def list_commerce_customers(
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    adapter = NovaRetailDemoCommerceAdapter(db)
    return adapter.list_customers(org_id, search=search, limit=limit)


@router.get("/commerce/products")
def list_commerce_products(
    limit: int = Query(default=50, ge=1, le=200),
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    adapter = NovaRetailDemoCommerceAdapter(db)
    return adapter.list_products(org_id, limit=limit)


@router.get("/commerce/orders")
def list_commerce_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    adapter = NovaRetailDemoCommerceAdapter(db)
    return adapter.list_orders(org_id, status=status_filter, limit=limit)


@router.get("/commerce/orders/{order_number}")
def get_commerce_order(
    order_number: str,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> dict:
    adapter = NovaRetailDemoCommerceAdapter(db)
    order = adapter.get_order_by_number(org_id, order_number)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.get("/webhooks/subscriptions")
def list_webhook_subscriptions(
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    subs = (
        db.query(WebhookSubscription)
        .filter(WebhookSubscription.organization_id == org_id)
        .order_by(WebhookSubscription.created_at.desc())
        .all()
    )
    return [
        {
            "id": s.id,
            "name": s.name,
            "endpoint_url": s.endpoint_url,
            "event_types": json.loads(s.event_types_json or '["*"]'),
            "is_active": s.is_active,
            "created_at": s.created_at.isoformat(),
        }
        for s in subs
    ]


@router.post("/webhooks/subscriptions", status_code=status.HTTP_201_CREATED)
def create_webhook_subscription(
    payload: WebhookSubscriptionCreate,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("integrations:manage")),
    db: Session = Depends(get_db),
) -> dict:
    secret = payload.signing_secret or secrets.token_hex(24)
    sub = WebhookSubscription(
        organization_id=org_id,
        name=payload.name.strip(),
        endpoint_url=payload.endpoint_url.strip(),
        event_types_json=json.dumps(payload.event_types),
        signing_secret=secret,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    record_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="webhook.subscription_created",
        resource_type="webhook_subscription",
        resource_id=sub.id,
        details={"name": sub.name},
    )
    return {
        "id": sub.id,
        "name": sub.name,
        "endpoint_url": sub.endpoint_url,
        "event_types": payload.event_types,
        "is_active": sub.is_active,
        "signing_secret_preview": f"{secret[:4]}...{secret[-4:]}",
    }


@router.get("/webhooks/events")
def list_webhook_events(
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    events = (
        db.query(WebhookEvent)
        .filter(WebhookEvent.organization_id == org_id)
        .order_by(WebhookEvent.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": e.id,
            "idempotency_key": e.idempotency_key,
            "event_type": e.event_type,
            "signature_valid": e.signature_valid,
            "status": e.status,
            "retry_count": e.retry_count,
            "error_message": e.error_message,
            "created_at": e.created_at.isoformat(),
            "processed_at": e.processed_at.isoformat() if e.processed_at else None,
        }
        for e in events
    ]


@router.post("/webhooks/incoming/{organization_id}")
async def receive_incoming_webhook(
    organization_id: str,
    request: Request,
    x_clientops_signature: str | None = Header(default=None, alias="X-ClientOps-Signature"),
    db: Session = Depends(get_db),
) -> dict:
    """Receive, verify HMAC-SHA256 signature, enforce idempotency, and log external webhook."""
    org = db.query(Organization).filter(Organization.id == organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Target organization not found")

    raw_body = await request.body()
    try:
        parsed = IncomingWebhookPayload.model_validate_json(raw_body)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid webhook JSON payload: {exc}")

    event, is_duplicate = process_incoming_webhook(
        db,
        organization_id=organization_id,
        event_type=parsed.event_type,
        idempotency_key=parsed.idempotency_key,
        raw_body=raw_body,
        payload=parsed.model_dump(),
        signature_header=x_clientops_signature,
    )
    if not event.signature_valid:
        raise HTTPException(status_code=401, detail="Invalid webhook HMAC signature")

    return {
        "event_id": event.id,
        "status": "duplicate" if is_duplicate else event.status,
        "idempotency_key": event.idempotency_key,
        "duplicate": is_duplicate,
    }
