"""Business Intelligence & Analytics routes."""

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.analytics.service import compute_business_analytics, export_tickets_csv
from app.core.database import get_db
from app.models.auth import User
from app.security.rbac import require_permission, resolve_organization_id

router = APIRouter(prefix="/analytics", tags=["Business Analytics"])


@router.get("/overview")
def get_analytics_overview(
    days: int = Query(default=30, ge=1, le=365),
    category: str | None = Query(default=None),
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> dict:
    """Return real database-backed operational KPIs, charts, and AI approval metrics."""
    return compute_business_analytics(db, organization_id=org_id, days=days, category=category)


@router.get("/export/csv")
def export_analytics_csv(
    category: str | None = Query(default=None),
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("analytics:read")),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    """Export tenant support tickets report in CSV format."""
    csv_text = export_tickets_csv(db, organization_id=org_id, category=category)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="clientops_tickets_report.csv"'},
    )
