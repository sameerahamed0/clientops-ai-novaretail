"""Customer Support Ticket routes with AI triage and human-in-the-loop approval."""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.auth import User
from app.models.tickets import SupportTicket, TicketAISuggestion, TicketStatus
from app.monitoring.telemetry import record_audit_log
from app.schemas.domain import (
    SuggestionReviewRequest,
    TicketCreateRequest,
    TicketUpdateRequest,
)
from app.security.rbac import require_permission, resolve_organization_id
from app.services.tickets import (
    VALID_CATEGORIES,
    analyze_and_draft_ticket,
    create_ticket,
    review_ticket_suggestion,
)

router = APIRouter(prefix="/tickets", tags=["Support Tickets"])


def _serialize_suggestion(s: TicketAISuggestion) -> dict:
    return {
        "id": s.id,
        "ticket_id": s.ticket_id,
        "predicted_category": s.predicted_category,
        "predicted_priority": s.predicted_priority,
        "sentiment": s.sentiment,
        "entities": json.loads(s.entities_json or "{}"),
        "recommended_actions": json.loads(s.recommended_actions_json or "[]"),
        "evidence_summary": s.evidence_summary,
        "citations": json.loads(s.citations_json or "[]"),
        "draft_response": s.draft_response,
        "final_response": s.final_response,
        "decision_status": s.decision_status,
        "reviewed_by": s.reviewed_by,
        "reviewed_at": s.reviewed_at.isoformat() if s.reviewed_at else None,
        "rejection_reason": s.rejection_reason,
        "provider_mode": s.provider_mode,
        "model_name": s.model_name,
        "created_at": s.created_at.isoformat(),
    }


def _serialize_ticket(t: SupportTicket, include_suggestions: bool = False) -> dict:
    data = {
        "id": t.id,
        "ticket_number": t.ticket_number,
        "organization_id": t.organization_id,
        "customer_name": t.customer_name,
        "customer_email": t.customer_email,
        "subject": t.subject,
        "description": t.description,
        "category": t.category,
        "priority": t.priority,
        "status": t.status,
        "assigned_agent_id": t.assigned_agent_id,
        "order_reference": t.order_reference,
        "sentiment": t.sentiment,
        "resolution_notes": t.resolution_notes,
        "created_at": t.created_at.isoformat(),
        "updated_at": t.updated_at.isoformat(),
        "resolved_at": t.resolved_at.isoformat() if t.resolved_at else None,
    }
    if include_suggestions:
        ordered = sorted(t.suggestions, key=lambda x: x.created_at, reverse=True)
        data["suggestions"] = [_serialize_suggestion(s) for s in ordered]
    return data


@router.get("")
def list_tickets(
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("tickets:read")),
    db: Session = Depends(get_db),
) -> list[dict]:
    q = db.query(SupportTicket).filter(SupportTicket.organization_id == org_id)
    if status_filter:
        q = q.filter(SupportTicket.status == status_filter)
    if category:
        q = q.filter(SupportTicket.category == category)
    if priority:
        q = q.filter(SupportTicket.priority == priority)
    tickets = q.order_by(SupportTicket.created_at.desc()).all()
    return [_serialize_ticket(t, include_suggestions=True) for t in tickets]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_support_ticket(
    payload: TicketCreateRequest,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("tickets:write")),
    db: Session = Depends(get_db),
) -> dict:
    ticket = create_ticket(
        db,
        organization_id=org_id,
        customer_name=payload.customer_name,
        customer_email=payload.customer_email,
        subject=payload.subject,
        description=payload.description,
        category=payload.category,
        priority=payload.priority,
        order_reference=payload.order_reference,
        actor_user_id=current_user.id,
        auto_triage=payload.auto_triage,
    )
    return _serialize_ticket(ticket, include_suggestions=True)


@router.get("/{ticket_id}")
def get_ticket_detail(
    ticket_id: str,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("tickets:read")),
    db: Session = Depends(get_db),
) -> dict:
    ticket = (
        db.query(SupportTicket)
        .filter(SupportTicket.id == ticket_id, SupportTicket.organization_id == org_id)
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return _serialize_ticket(ticket, include_suggestions=True)


@router.patch("/{ticket_id}")
def update_ticket(
    ticket_id: str,
    payload: TicketUpdateRequest,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("tickets:write")),
    db: Session = Depends(get_db),
) -> dict:
    ticket = (
        db.query(SupportTicket)
        .filter(SupportTicket.id == ticket_id, SupportTicket.organization_id == org_id)
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    if payload.priority is not None:
        ticket.priority = payload.priority
    if payload.status is not None:
        ticket.status = payload.status
        if payload.status in {TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value} and not ticket.resolved_at:
            ticket.resolved_at = datetime.now(timezone.utc)
    if payload.assigned_agent_id is not None:
        assignee = (
            db.query(User)
            .filter(User.id == payload.assigned_agent_id, User.organization_id == org_id)
            .first()
        )
        if not assignee:
            raise HTTPException(status_code=404, detail="Assigned agent not found in organization")
        ticket.assigned_agent_id = assignee.id
    if payload.category is not None:
        if payload.category not in VALID_CATEGORIES:
            raise HTTPException(status_code=400, detail="Invalid ticket category")
        ticket.category = payload.category
    if payload.resolution_notes is not None:
        ticket.resolution_notes = payload.resolution_notes

    db.commit()
    db.refresh(ticket)
    record_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="ticket.updated",
        resource_type="support_ticket",
        resource_id=ticket.id,
        details=payload.model_dump(exclude_none=True),
    )
    return _serialize_ticket(ticket, include_suggestions=True)


@router.post("/{ticket_id}/triage")
def run_ticket_ai_triage(
    ticket_id: str,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("tickets:write")),
    db: Session = Depends(get_db),
) -> dict:
    ticket = (
        db.query(SupportTicket)
        .filter(SupportTicket.id == ticket_id, SupportTicket.organization_id == org_id)
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    suggestion = analyze_and_draft_ticket(db, ticket=ticket, actor_user_id=current_user.id)
    db.refresh(ticket)
    return {
        "ticket": _serialize_ticket(ticket, include_suggestions=True),
        "latest_suggestion": _serialize_suggestion(suggestion),
    }


@router.post("/{ticket_id}/suggestions/{suggestion_id}/review")
def review_ai_suggestion(
    ticket_id: str,
    suggestion_id: str,
    payload: SuggestionReviewRequest,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("tickets:approve")),
    db: Session = Depends(get_db),
) -> dict:
    ticket = (
        db.query(SupportTicket)
        .filter(SupportTicket.id == ticket_id, SupportTicket.organization_id == org_id)
        .first()
    )
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")
    suggestion = (
        db.query(TicketAISuggestion)
        .filter(
            TicketAISuggestion.id == suggestion_id,
            TicketAISuggestion.ticket_id == ticket.id,
            TicketAISuggestion.organization_id == org_id,
        )
        .first()
    )
    if not suggestion:
        raise HTTPException(status_code=404, detail="AI suggestion not found")

    try:
        updated_s = review_ticket_suggestion(
            db,
            ticket=ticket,
            suggestion=suggestion,
            reviewer_id=current_user.id,
            decision=payload.decision,
            edited_response=payload.edited_response,
            rejection_reason=payload.rejection_reason,
            new_status=payload.new_status,
            resolution_notes=payload.resolution_notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "ticket": _serialize_ticket(ticket, include_suggestions=True),
        "suggestion": _serialize_suggestion(updated_s),
    }
