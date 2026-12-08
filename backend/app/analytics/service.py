"""Real database-backed business analytics using SQLAlchemy and Pandas."""

import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.models.knowledge import AIMessage, Document, DocumentStatus
from app.models.tickets import SuggestionDecision, SupportTicket, TicketAISuggestion, TicketStatus


def compute_business_analytics(
    db: Session,
    *,
    organization_id: str,
    days: int = 30,
    category: str | None = None,
) -> dict[str, Any]:
    """Compute operational KPIs, distributions, daily trends, and AI performance metrics."""
    since = datetime.now(timezone.utc) - timedelta(days=max(1, days))
    ticket_q = db.query(SupportTicket).filter(
        SupportTicket.organization_id == organization_id,
        SupportTicket.created_at >= since,
    )
    if category:
        ticket_q = ticket_q.filter(SupportTicket.category == category)
    tickets = ticket_q.all()

    total_tickets = len(tickets)
    open_tickets = sum(1 for t in tickets if t.status == TicketStatus.OPEN.value)
    pending_tickets = sum(1 for t in tickets if t.status == TicketStatus.PENDING_APPROVAL.value)
    in_progress_tickets = sum(1 for t in tickets if t.status == TicketStatus.IN_PROGRESS.value)
    resolved_tickets = sum(
        1 for t in tickets if t.status in {TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value}
    )

    resolution_hours: list[float] = []
    for t in tickets:
        if t.resolved_at and t.created_at:
            c_at = t.created_at if t.created_at.tzinfo else t.created_at.replace(tzinfo=timezone.utc)
            r_at = t.resolved_at if t.resolved_at.tzinfo else t.resolved_at.replace(tzinfo=timezone.utc)
            delta_h = (r_at - c_at).total_seconds() / 3600.0
            if delta_h >= 0:
                resolution_hours.append(delta_h)
    avg_resolution_hours = (
        round(sum(resolution_hours) / len(resolution_hours), 2) if resolution_hours else 0.0
    )

    if tickets:
        df = pd.DataFrame(
            [
                {
                    "category": t.category,
                    "priority": t.priority,
                    "sentiment": t.sentiment or "unclassified",
                    "status": t.status,
                    "date": (
                        t.created_at.date().isoformat()
                        if t.created_at
                        else datetime.now(timezone.utc).date().isoformat()
                    ),
                }
                for t in tickets
            ]
        )
        by_category = [
            {"category": str(k), "count": int(v)}
            for k, v in df["category"].value_counts().items()
        ]
        by_priority = [
            {"priority": str(k), "count": int(v)}
            for k, v in df["priority"].value_counts().items()
        ]
        by_sentiment = [
            {"sentiment": str(k), "count": int(v)}
            for k, v in df["sentiment"].value_counts().items()
        ]
        daily_counts = (
            df.groupby("date")
            .agg(
                total=("status", "count"),
                resolved=("status", lambda s: int(sum(x in {"resolved", "closed"} for x in s))),
            )
            .reset_index()
            .sort_values("date")
        )
        daily_trends = [
            {
                "date": str(row["date"]),
                "total": int(row["total"]),
                "resolved": int(row["resolved"]),
            }
            for _, row in daily_counts.iterrows()
        ]
    else:
        by_category = []
        by_priority = []
        by_sentiment = []
        daily_trends = []

    # AI Suggestion approval & rejection rates
    suggestions = (
        db.query(TicketAISuggestion)
        .filter(
            TicketAISuggestion.organization_id == organization_id,
            TicketAISuggestion.created_at >= since,
        )
        .all()
    )
    reviewed = [
        s
        for s in suggestions
        if s.decision_status
        in {
            SuggestionDecision.APPROVED.value,
            SuggestionDecision.EDITED_APPROVED.value,
            SuggestionDecision.REJECTED.value,
        }
    ]
    approved_count = sum(
        1
        for s in reviewed
        if s.decision_status
        in {SuggestionDecision.APPROVED.value, SuggestionDecision.EDITED_APPROVED.value}
    )
    rejected_count = sum(
        1 for s in reviewed if s.decision_status == SuggestionDecision.REJECTED.value
    )
    approval_rate = round((approved_count / len(reviewed)) * 100.0, 1) if reviewed else 0.0
    rejection_rate = round((rejected_count / len(reviewed)) * 100.0, 1) if reviewed else 0.0

    # Knowledge retrieval usage
    rag_messages = (
        db.query(AIMessage)
        .filter(
            AIMessage.organization_id == organization_id,
            AIMessage.role == "assistant",
            AIMessage.created_at >= since,
        )
        .all()
    )
    rag_query_count = len(rag_messages)
    grounded_count = sum(1 for m in rag_messages if m.evidence_status == "grounded")
    completed_docs = (
        db.query(Document.id)
        .filter(
            Document.organization_id == organization_id,
            Document.status == DocumentStatus.COMPLETED.value,
        )
        .count()
    )

    return {
        "window_days": days,
        "category_filter": category,
        "summary": {
            "total_tickets": total_tickets,
            "open_tickets": open_tickets,
            "pending_approval_tickets": pending_tickets,
            "in_progress_tickets": in_progress_tickets,
            "resolved_tickets": resolved_tickets,
            "avg_resolution_hours": avg_resolution_hours,
            "total_ai_suggestions": len(suggestions),
            "reviewed_ai_suggestions": len(reviewed),
            "ai_approval_rate_pct": approval_rate,
            "ai_rejection_rate_pct": rejection_rate,
            "rag_queries": rag_query_count,
            "rag_grounded_queries": grounded_count,
            "indexed_documents": completed_docs,
        },
        "tickets_by_category": by_category,
        "tickets_by_priority": by_priority,
        "sentiment_distribution": by_sentiment,
        "daily_ticket_trends": daily_trends,
    }


def export_tickets_csv(
    db: Session,
    *,
    organization_id: str,
    category: str | None = None,
) -> str:
    """Export tenant-scoped support tickets as CSV text."""
    q = db.query(SupportTicket).filter(SupportTicket.organization_id == organization_id)
    if category:
        q = q.filter(SupportTicket.category == category)
    rows = q.order_by(SupportTicket.created_at.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "ticket_number",
            "customer_name",
            "customer_email",
            "subject",
            "category",
            "priority",
            "status",
            "sentiment",
            "order_reference",
            "created_at",
            "resolved_at",
        ]
    )
    for t in rows:
        writer.writerow(
            [
                t.ticket_number,
                t.customer_name,
                t.customer_email,
                t.subject,
                t.category,
                t.priority,
                t.status,
                t.sentiment or "",
                t.order_reference or "",
                t.created_at.isoformat() if t.created_at else "",
                t.resolved_at.isoformat() if t.resolved_at else "",
            ]
        )
    return buf.getvalue()
