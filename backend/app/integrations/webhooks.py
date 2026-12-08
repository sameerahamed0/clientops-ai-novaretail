"""Incoming webhook signature verification, idempotency, and event processing."""

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.operations import WebhookEvent, WebhookSubscription
from app.monitoring.telemetry import INTEGRATION_CALLS_TOTAL


def compute_hmac_signature(payload_bytes: bytes, secret: str) -> str:
    """Compute hex HMAC-SHA256 signature for webhook payload verification."""
    return hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()


def verify_webhook_signature(payload_bytes: bytes, signature_header: str | None, secret: str) -> bool:
    """Constant-time HMAC-SHA256 verification supporting optional 'sha256=' prefix."""
    if not signature_header:
        return False
    provided = signature_header.strip()
    if provided.startswith("sha256="):
        provided = provided[len("sha256=") :]
    expected = compute_hmac_signature(payload_bytes, secret)
    return hmac.compare_digest(expected, provided)


def process_incoming_webhook(
    db: Session,
    *,
    organization_id: str,
    event_type: str,
    idempotency_key: str,
    raw_body: bytes,
    payload: dict[str, Any],
    signature_header: str | None,
) -> tuple[WebhookEvent, bool]:
    """Verify signature first, then enforce idempotency, log event, and process trigger."""
    sub = (
        db.query(WebhookSubscription)
        .filter(
            WebhookSubscription.organization_id == organization_id,
            WebhookSubscription.is_active.is_(True),
        )
        .first()
    )
    secret = sub.signing_secret if sub else get_settings().webhook_default_secret
    sig_valid = verify_webhook_signature(raw_body, signature_header, secret)

    if not sig_valid:
        INTEGRATION_CALLS_TOTAL.labels(adapter="webhook", status="invalid_signature").inc()
        # Return an unpersisted failed event so unauthenticated callers cannot burn idempotency keys
        rejected = WebhookEvent(
            organization_id=organization_id,
            subscription_id=sub.id if sub else None,
            idempotency_key=idempotency_key,
            event_type=event_type,
            signature_valid=False,
            payload_json=json.dumps(payload, default=str),
            status="failed",
            error_message="Invalid HMAC webhook signature",
        )
        return rejected, False

    existing = (
        db.query(WebhookEvent)
        .filter(
            WebhookEvent.organization_id == organization_id,
            WebhookEvent.idempotency_key == idempotency_key,
        )
        .first()
    )
    if existing:
        return existing, True

    event = WebhookEvent(
        organization_id=organization_id,
        subscription_id=sub.id if sub else None,
        idempotency_key=idempotency_key,
        event_type=event_type,
        signature_valid=True,
        payload_json=json.dumps(payload, default=str),
        status="received",
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    try:
        event.status = "processed"
        event.processed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(event)
        INTEGRATION_CALLS_TOTAL.labels(adapter="webhook", status="processed").inc()
    except Exception as exc:
        event.status = "failed"
        event.retry_count += 1
        event.error_message = str(exc)[:500]
        db.commit()
        db.refresh(event)
        INTEGRATION_CALLS_TOTAL.labels(adapter="webhook", status="failed").inc()

    return event, False
