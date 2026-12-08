"""Customer Support Ticket operations, AI classification, drafting, and human-in-the-loop review."""

import json
import re
import time
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.ai.prompts import get_prompt
from app.ai.providers.llm import get_llm_provider
from app.ai.rag.engine import retrieve_chunks
from app.core.config import get_settings
from app.integrations.commerce import NovaRetailDemoCommerceAdapter
from app.models.tickets import (
    SuggestionDecision,
    SupportTicket,
    TicketAISuggestion,
    TicketCategory,
    TicketPriority,
    TicketStatus,
)
from app.monitoring.telemetry import (
    AI_LATENCY_SECONDS,
    AI_REQUESTS_TOTAL,
    record_audit_log,
    record_operational_metric,
)

VALID_CATEGORIES = {c.value for c in TicketCategory}
VALID_PRIORITIES = {p.value for p in TicketPriority}
VALID_SENTIMENTS = {"positive", "neutral", "frustrated", "angry"}


def _next_ticket_number(db: Session, org_prefix: str = "NR") -> str:
    count = db.query(SupportTicket.id).count() + 1001
    while db.query(SupportTicket.id).filter(SupportTicket.ticket_number == f"{org_prefix}-{count}").first():
        count += 1
    return f"{org_prefix}-{count}"


def _extract_entities(text: str, customer_email: str) -> dict[str, Any]:
    orders = sorted(set(m.upper() for m in re.findall(r"\b(?:NR|ORD)-\d+\b", text, re.IGNORECASE)))
    amounts = re.findall(r"\$\d+(?:\.\d{2})?", text)
    return {
        "order_numbers": orders,
        "monetary_amounts": amounts,
        "customer_email": customer_email,
    }


def _recommend_actions(category: str, order_data: dict[str, Any] | None) -> list[str]:
    actions: list[str] = []
    if category == TicketCategory.REFUNDS.value:
        if order_data and order_data.get("shipping_status") in {"not_shipped", "pending", "label_created"}:
            actions.append("Eligible for immediate pre-shipment cancellation & full refund (requires agent approval)")
        else:
            actions.append("Verify delivery/return eligibility under NovaRetail Refund Policy before issuing refund")
    elif category == TicketCategory.SHIPPING.value:
        actions.append("Verify carrier tracking status and share updated ETA with customer")
    elif category == TicketCategory.PAYMENTS.value:
        actions.append("Inspect payment authorization/settlement logs before any manual adjustment")
    elif category == TicketCategory.ORDER_ISSUES.value:
        actions.append("Cross-check order line items and fulfillment warehouse status")
    else:
        actions.append("Review cited knowledge base articles and confirm details with customer")

    if order_data:
        actions.append(
            f"Verified Order {order_data['order_number']}: status={order_data['order_status']}, "
            f"payment={order_data['payment_status']}, shipping={order_data['shipping_status']}"
        )
    return actions


def create_ticket(
    db: Session,
    *,
    organization_id: str,
    customer_name: str,
    customer_email: str,
    subject: str,
    description: str,
    category: str | None = None,
    priority: str | None = None,
    order_reference: str | None = None,
    actor_user_id: str | None = None,
    auto_triage: bool = True,
) -> SupportTicket:
    """Create a support ticket and optionally trigger AI classification & response drafting."""
    extracted = _extract_entities(f"{subject} {description}", customer_email)
    if not order_reference and extracted["order_numbers"]:
        order_reference = extracted["order_numbers"][0]

    ticket = SupportTicket(
        ticket_number=_next_ticket_number(db),
        organization_id=organization_id,
        customer_name=customer_name.strip(),
        customer_email=customer_email.strip(),
        subject=subject.strip(),
        description=description.strip(),
        category=category if category in VALID_CATEGORIES else TicketCategory.GENERAL_QUERIES.value,
        priority=priority if priority in VALID_PRIORITIES else TicketPriority.MEDIUM.value,
        status=TicketStatus.OPEN.value,
        order_reference=order_reference,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    record_audit_log(
        db,
        organization_id=organization_id,
        user_id=actor_user_id,
        action="ticket.created",
        resource_type="support_ticket",
        resource_id=ticket.id,
        details={"ticket_number": ticket.ticket_number, "subject": ticket.subject},
    )

    if auto_triage:
        analyze_and_draft_ticket(db, ticket=ticket, actor_user_id=actor_user_id)
        db.refresh(ticket)

    return ticket


def analyze_and_draft_ticket(
    db: Session,
    *,
    ticket: SupportTicket,
    actor_user_id: str | None = None,
) -> TicketAISuggestion:
    """Classify ticket, extract entities, retrieve policies, look up order, and draft reply for human approval."""
    t0 = time.perf_counter()
    llm = get_llm_provider()
    triage_prompt = get_prompt("ticket_triage")

    raw_text = f"Subject: {ticket.subject}\nDescription: {ticket.description}"
    llm_res = llm.generate(triage_prompt.system_prompt, raw_text, json_mode=True)

    parsed: dict[str, Any] = {}
    try:
        parsed = json.loads(llm_res.content)
    except Exception:
        parsed = {}

    predicted_category = parsed.get("category", TicketCategory.GENERAL_QUERIES.value)
    if predicted_category not in VALID_CATEGORIES:
        predicted_category = TicketCategory.GENERAL_QUERIES.value

    predicted_priority = str(parsed.get("priority", TicketPriority.MEDIUM.value)).lower()
    if predicted_priority not in VALID_PRIORITIES:
        predicted_priority = TicketPriority.MEDIUM.value

    sentiment = str(parsed.get("sentiment", "neutral")).lower()
    if sentiment not in VALID_SENTIMENTS:
        sentiment = "neutral"

    entities = _extract_entities(raw_text, ticket.customer_email)
    order_ref = ticket.order_reference or (
        entities["order_numbers"][0] if entities["order_numbers"] else None
    )

    commerce = NovaRetailDemoCommerceAdapter(db)
    order_data = (
        commerce.get_order_by_number(ticket.organization_id, order_ref) if order_ref else None
    )

    policy_chunks = retrieve_chunks(
        db,
        organization_id=ticket.organization_id,
        query=f"{predicted_category} {ticket.subject} {ticket.description}",
        top_k=3,
        similarity_threshold=0.15,
    )

    citations = [
        {
            "marker": f"S{idx}",
            "document_id": c.document_id,
            "filename": c.filename,
            "page_number": c.page_number,
            "chunk_index": c.chunk_index,
            "source_location": c.source_location,
            "score": c.score,
            "excerpt": c.content[:220],
        }
        for idx, c in enumerate(policy_chunks, start=1)
    ]

    recommended_actions = _recommend_actions(predicted_category, order_data)

    settings = get_settings()
    if settings.ai_provider_mode == "openai_compatible" and settings.llm_api_key.strip():
        draft_tpl = get_prompt("support_response_draft")
        context_lines = [
            f"[S{i}] ({c.filename}): {c.content}" for i, c in enumerate(policy_chunks, start=1)
        ]
        order_ctx = json.dumps(order_data) if order_data else "No matching order found."
        draft_res = llm.generate(
            draft_tpl.system_prompt,
            f"Customer: {ticket.customer_name}\nTicket: {raw_text}\nOrder: {order_ctx}\nPolicies:\n"
            + ("\n".join(context_lines) if context_lines else "No policy chunks retrieved."),
        )
        draft_response = draft_res.content.strip()
        provider_mode = draft_res.provider_mode
        model_name = draft_res.model_name
    else:
        draft_response = _build_demo_ticket_draft(
            ticket=ticket,
            category=predicted_category,
            order_data=order_data,
            citations=citations,
        )
        provider_mode = "demo"
        model_name = "clientops-demo-triage-v1"

    evidence_summary = (
        f"Classified as {predicted_category} (priority={predicted_priority}, sentiment={sentiment}) "
        f"using {len(citations)} retrieved policy chunk(s)"
        + (f" and order {order_data['order_number']} ({order_data['shipping_status']})." if order_data else ".")
    )

    suggestion = TicketAISuggestion(
        ticket_id=ticket.id,
        organization_id=ticket.organization_id,
        predicted_category=predicted_category,
        predicted_priority=predicted_priority,
        sentiment=sentiment,
        entities_json=json.dumps(entities),
        recommended_actions_json=json.dumps(recommended_actions),
        evidence_summary=evidence_summary,
        citations_json=json.dumps(citations),
        draft_response=draft_response,
        decision_status=SuggestionDecision.PENDING.value,
        provider_mode=provider_mode,
        model_name=model_name,
    )
    db.add(suggestion)

    ticket.category = predicted_category
    ticket.priority = predicted_priority
    ticket.sentiment = sentiment
    if order_ref and not ticket.order_reference:
        ticket.order_reference = order_ref
    ticket.status = TicketStatus.PENDING_APPROVAL.value
    db.commit()
    db.refresh(suggestion)

    latency_ms = (time.perf_counter() - t0) * 1000.0
    AI_REQUESTS_TOTAL.labels(operation="ticket_triage", provider_mode=provider_mode, status="success").inc()
    AI_LATENCY_SECONDS.labels(operation="ticket_triage").observe(latency_ms / 1000.0)
    record_operational_metric(
        db,
        organization_id=ticket.organization_id,
        metric_type="ai_request",
        success=True,
        latency_ms=latency_ms,
        provider_mode=provider_mode,
    )
    record_audit_log(
        db,
        organization_id=ticket.organization_id,
        user_id=actor_user_id,
        action="ticket.ai_triaged",
        resource_type="ticket_ai_suggestion",
        resource_id=suggestion.id,
        details={
            "ticket_id": ticket.id,
            "predicted_category": predicted_category,
            "predicted_priority": predicted_priority,
            "provider_mode": provider_mode,
        },
    )
    return suggestion


def _build_demo_ticket_draft(
    *,
    ticket: SupportTicket,
    category: str,
    order_data: dict[str, Any] | None,
    citations: list[dict[str, Any]],
) -> str:
    greeting = f"Hi {ticket.customer_name.split()[0]},"
    order_line = ""
    if order_data:
        order_line = (
            f"\n\nI checked order **{order_data['order_number']}**, which currently has "
            f"order status `{order_data['order_status']}`, payment status `{order_data['payment_status']}`, "
            f"and shipping status `{order_data['shipping_status']}`."
        )
    if citations:
        policy_note = (
            f"\n\nPer our `{citations[0]['filename']}` guidelines [{citations[0]['marker']}]: "
            f"\"{citations[0]['excerpt'].strip()}\""
        )
    else:
        policy_note = (
            "\n\nOur support team is reviewing your request against our current operational policies "
            "and will confirm the next steps shortly."
        )

    closing = (
        "\n\n[Draft prepared by ClientOps AI Demo Adapter — awaiting human agent approval before delivery]"
        "\n\nBest regards,\nNovaRetail Support Team"
    )
    return f"{greeting}\n\nThank you for contacting us regarding your {category.lower()} inquiry ({ticket.subject}).{order_line}{policy_note}{closing}"


def review_ticket_suggestion(
    db: Session,
    *,
    ticket: SupportTicket,
    suggestion: TicketAISuggestion,
    reviewer_id: str,
    decision: str,  # approve | edit_and_approve | reject
    edited_response: str | None = None,
    rejection_reason: str | None = None,
    new_status: str | None = None,
    resolution_notes: str | None = None,
) -> TicketAISuggestion:
    """Human-in-the-loop review and approval/rejection of an AI ticket suggestion."""
    now = datetime.now(timezone.utc)
    if decision == "approve":
        suggestion.decision_status = SuggestionDecision.APPROVED.value
        suggestion.final_response = suggestion.draft_response
        ticket.status = new_status or TicketStatus.RESOLVED.value
    elif decision == "edit_and_approve":
        if not edited_response or not edited_response.strip():
            raise ValueError("edited_response is required for edit_and_approve")
        suggestion.decision_status = SuggestionDecision.EDITED_APPROVED.value
        suggestion.final_response = edited_response.strip()
        ticket.status = new_status or TicketStatus.RESOLVED.value
    elif decision == "reject":
        suggestion.decision_status = SuggestionDecision.REJECTED.value
        suggestion.rejection_reason = (rejection_reason or "Rejected by human reviewer").strip()
        ticket.status = new_status or TicketStatus.IN_PROGRESS.value
    else:
        raise ValueError(f"Unsupported review decision: {decision}")

    suggestion.reviewed_by = reviewer_id
    suggestion.reviewed_at = now
    if resolution_notes:
        ticket.resolution_notes = resolution_notes.strip()
    if ticket.status in {TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value} and not ticket.resolved_at:
        ticket.resolved_at = now

    db.commit()
    db.refresh(suggestion)
    db.refresh(ticket)

    record_audit_log(
        db,
        organization_id=ticket.organization_id,
        user_id=reviewer_id,
        action=f"ticket.suggestion_{decision}",
        resource_type="support_ticket",
        resource_id=ticket.id,
        details={
            "suggestion_id": suggestion.id,
            "decision_status": suggestion.decision_status,
            "ticket_status": ticket.status,
        },
    )
    return suggestion
