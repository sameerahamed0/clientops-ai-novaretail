"""LangGraph Enterprise Support Agent routes."""

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.agents.enterprise_support_agent import (
    decide_agent_execution,
    run_enterprise_support_agent,
)
from app.core.database import get_db
from app.models.auth import User
from app.models.operations import AgentExecution
from app.schemas.domain import AgentDecisionRequest, AgentRunRequest
from app.security.rbac import require_permission, resolve_organization_id

router = APIRouter(prefix="/agents", tags=["AI Agents"])


def _serialize_execution(ex: AgentExecution) -> dict:
    return {
        "id": ex.id,
        "organization_id": ex.organization_id,
        "user_id": ex.user_id,
        "ticket_id": ex.ticket_id,
        "agent_name": ex.agent_name,
        "user_request": ex.user_request,
        "classified_intent": ex.classified_intent,
        "status": ex.status,
        "steps": json.loads(ex.steps_json or "[]"),
        "tool_calls": json.loads(ex.tool_calls_json or "[]"),
        "proposed_action": json.loads(ex.proposed_action_json) if ex.proposed_action_json else None,
        "result": json.loads(ex.result_json) if ex.result_json else None,
        "requires_approval": ex.requires_approval,
        "approved_by": ex.approved_by,
        "approved_at": ex.approved_at.isoformat() if ex.approved_at else None,
        "error_message": ex.error_message,
        "duration_ms": ex.duration_ms,
        "created_at": ex.created_at.isoformat(),
    }


@router.post("/support-agent/run")
def run_support_agent(
    payload: AgentRunRequest,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("agents:run")),
    db: Session = Depends(get_db),
) -> dict:
    """Invoke the LangGraph Enterprise Support Agent workflow."""
    ex = run_enterprise_support_agent(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        user_role=current_user.role,
        user_request=payload.user_request,
        ticket_id=payload.ticket_id,
    )
    return _serialize_execution(ex)


@router.get("/executions")
def list_agent_executions(
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("agents:run")),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = (
        db.query(AgentExecution)
        .filter(AgentExecution.organization_id == org_id)
        .order_by(AgentExecution.created_at.desc())
        .limit(50)
        .all()
    )
    return [_serialize_execution(r) for r in rows]


@router.get("/executions/{execution_id}")
def get_agent_execution(
    execution_id: str,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("agents:run")),
    db: Session = Depends(get_db),
) -> dict:
    ex = (
        db.query(AgentExecution)
        .filter(AgentExecution.id == execution_id, AgentExecution.organization_id == org_id)
        .first()
    )
    if not ex:
        raise HTTPException(status_code=404, detail="Agent execution not found")
    return _serialize_execution(ex)


@router.post("/executions/{execution_id}/decision")
def approve_or_reject_agent_execution(
    execution_id: str,
    payload: AgentDecisionRequest,
    org_id: str = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("agents:approve")),
    db: Session = Depends(get_db),
) -> dict:
    ex = (
        db.query(AgentExecution)
        .filter(AgentExecution.id == execution_id, AgentExecution.organization_id == org_id)
        .first()
    )
    if not ex:
        raise HTTPException(status_code=404, detail="Agent execution not found")
    try:
        updated = decide_agent_execution(
            db,
            execution=ex,
            approver_id=current_user.id,
            approver_role=current_user.role,
            approve=payload.approve,
            notes=payload.notes,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return _serialize_execution(updated)
