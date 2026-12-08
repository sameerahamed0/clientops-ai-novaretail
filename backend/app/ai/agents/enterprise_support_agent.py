"""LangGraph Enterprise Support Agent with structured tools, RBAC, and human approval."""

import json
import re
import time
from datetime import datetime, timezone
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.rag.engine import retrieve_chunks
from app.analytics.service import compute_business_analytics
from app.integrations.commerce import NovaRetailDemoCommerceAdapter
from app.models.operations import AgentExecution
from app.models.tickets import SupportTicket, TicketStatus
from app.monitoring.telemetry import (
    AI_LATENCY_SECONDS,
    AI_REQUESTS_TOTAL,
    record_audit_log,
    record_operational_metric,
)
from app.security.rbac import has_permission
from app.services.tickets import create_ticket

MAX_AGENT_STEPS = 10


# --- Structured Tool Input Schemas ---
class SearchDocsInput(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(default=3, ge=1, le=8)


class TicketLookupInput(BaseModel):
    ticket_id: str | None = None
    ticket_number: str | None = None


class OrderLookupInput(BaseModel):
    order_number: str = Field(..., min_length=3, max_length=40)


class CustomerLookupInput(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)


class MetricsLookupInput(BaseModel):
    days: int = Field(default=30, ge=1, le=365)


class ProposedTicketUpdateInput(BaseModel):
    action_type: Literal[
        "send_approved_response_and_resolve",
        "create_support_ticket",
        "update_ticket_status",
        "escalate_refund_review",
    ]
    ticket_id: str | None = None
    new_status: str | None = None
    resolution_notes: str | None = None
    response_draft: str | None = None
    ticket_subject: str | None = None
    customer_name: str | None = None
    customer_email: str | None = None


# --- LangGraph State ---
class SupportAgentState(TypedDict, total=False):
    organization_id: str
    user_id: str
    user_role: str
    user_request: str
    ticket_id: str | None
    order_number: str | None
    customer_email: str | None
    classified_intent: str
    retrieved_docs: list[dict[str, Any]]
    ticket_info: dict[str, Any] | None
    order_info: dict[str, Any] | None
    customer_info: dict[str, Any] | None
    metrics_info: dict[str, Any] | None
    requires_approval: bool
    proposed_action: dict[str, Any] | None
    recommendation: str
    response_draft: str | None
    steps: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]
    step_count: int
    status: str
    error: str | None
    started_at: float
    timeout_seconds: float


class ControlledToolRegistry:
    """Executes strictly validated, tenant-isolated, RBAC-checked tools for the agent."""

    def __init__(self, db: Session, organization_id: str, user_role: str) -> None:
        self.db = db
        self.organization_id = organization_id
        self.user_role = user_role
        self.commerce = NovaRetailDemoCommerceAdapter(db)

    def _check_perm(self, permission: str, tool_name: str) -> None:
        if not has_permission(self.user_role, permission):
            raise PermissionError(
                f"Role '{self.user_role}' lacks permission '{permission}' for tool '{tool_name}'"
            )

    def search_enterprise_documents(self, raw_input: dict[str, Any]) -> dict[str, Any]:
        self._check_perm("rag:query", "search_enterprise_documents")
        inp = SearchDocsInput(**raw_input)
        chunks = retrieve_chunks(
            self.db,
            organization_id=self.organization_id,
            query=inp.query,
            top_k=inp.top_k,
            similarity_threshold=0.15,
        )
        return {
            "count": len(chunks),
            "results": [
                {
                    "filename": c.filename,
                    "page_number": c.page_number,
                    "chunk_index": c.chunk_index,
                    "source_location": c.source_location,
                    "score": c.score,
                    "excerpt": c.content[:400],
                }
                for c in chunks
            ],
        }

    def retrieve_ticket_information(self, raw_input: dict[str, Any]) -> dict[str, Any] | None:
        self._check_perm("tickets:read", "retrieve_ticket_information")
        inp = TicketLookupInput(**raw_input)
        q = self.db.query(SupportTicket).filter(
            SupportTicket.organization_id == self.organization_id
        )
        if inp.ticket_id:
            q = q.filter(SupportTicket.id == inp.ticket_id)
        elif inp.ticket_number:
            q = q.filter(SupportTicket.ticket_number == inp.ticket_number.upper())
        else:
            return None
        t = q.first()
        if not t:
            return None
        return {
            "id": t.id,
            "ticket_number": t.ticket_number,
            "customer_name": t.customer_name,
            "customer_email": t.customer_email,
            "subject": t.subject,
            "description": t.description,
            "category": t.category,
            "priority": t.priority,
            "status": t.status,
            "order_reference": t.order_reference,
            "sentiment": t.sentiment,
        }

    def retrieve_order_information(self, raw_input: dict[str, Any]) -> dict[str, Any] | None:
        self._check_perm("integrations:read", "retrieve_order_information")
        inp = OrderLookupInput(**raw_input)
        return self.commerce.get_order_by_number(self.organization_id, inp.order_number)

    def retrieve_customer_information(self, raw_input: dict[str, Any]) -> dict[str, Any] | None:
        self._check_perm("integrations:read", "retrieve_customer_information")
        inp = CustomerLookupInput(**raw_input)
        return self.commerce.get_customer_by_email(self.organization_id, inp.email)

    def retrieve_operational_metrics(self, raw_input: dict[str, Any]) -> dict[str, Any]:
        self._check_perm("analytics:read", "retrieve_operational_metrics")
        inp = MetricsLookupInput(**raw_input)
        return compute_business_analytics(
            self.db, organization_id=self.organization_id, days=inp.days
        )["summary"]


def _append_step(state: SupportAgentState, node: str, detail: str) -> None:
    steps = state.setdefault("steps", [])
    steps.append(
        {
            "step": len(steps) + 1,
            "node": node,
            "detail": detail,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    state["step_count"] = state.get("step_count", 0) + 1
    if state["step_count"] > MAX_AGENT_STEPS:
        raise RuntimeError("Agent exceeded maximum step budget (loop protection triggered)")
    elapsed = time.perf_counter() - state.get("started_at", time.perf_counter())
    if elapsed > state.get("timeout_seconds", 25.0):
        raise TimeoutError(f"Agent execution timed out after {elapsed:.2f}s")


def _record_tool(
    state: SupportAgentState,
    tool_name: str,
    tool_input: dict[str, Any],
    output_summary: Any,
    success: bool = True,
) -> None:
    calls = state.setdefault("tool_calls", [])
    calls.append(
        {
            "tool": tool_name,
            "input": tool_input,
            "success": success,
            "output": output_summary,
        }
    )


def build_support_agent_graph(tools: ControlledToolRegistry):
    """Compile the LangGraph StateGraph for the Enterprise Support Agent."""

    def understand_request(state: SupportAgentState) -> SupportAgentState:
        req = state["user_request"].strip()
        if not req:
            raise ValueError("User request cannot be empty")
        order_match = re.search(r"\b(NR-\d+|ORD-\d+)\b", req, re.IGNORECASE)
        email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", req)
        if order_match and not state.get("order_number"):
            state["order_number"] = order_match.group(1).upper()
        if email_match and not state.get("customer_email"):
            state["customer_email"] = email_match.group(0)
        _append_step(state, "understand_request", "Parsed request and extracted candidate identifiers")
        return state

    def classify_intent(state: SupportAgentState) -> SupportAgentState:
        lower = state["user_request"].lower()
        if any(w in lower for w in ("refund", "cancel", "reimburse")):
            intent = "refund_and_ticket_resolution"
        elif any(w in lower for w in ("create ticket", "open ticket", "log ticket")):
            intent = "ticket_creation"
        elif any(w in lower for w in ("metric", "kpi", "analytics", "performance")):
            intent = "operational_metrics_review"
        elif state.get("ticket_id") or "ticket" in lower:
            intent = "ticket_inspection_and_response"
        elif state.get("order_number") or "order" in lower:
            intent = "order_status_inquiry"
        else:
            intent = "knowledge_lookup"
        state["classified_intent"] = intent
        _append_step(state, "classify_intent", f"Classified intent as '{intent}'")
        return state

    def retrieve_knowledge(state: SupportAgentState) -> SupportAgentState:
        tool_inp = {"query": state["user_request"], "top_k": 3}
        try:
            res = tools.search_enterprise_documents(tool_inp)
            state["retrieved_docs"] = res["results"]
            _record_tool(state, "search_enterprise_documents", tool_inp, {"count": res["count"]})
        except Exception as exc:
            state["retrieved_docs"] = []
            _record_tool(state, "search_enterprise_documents", tool_inp, {"error": str(exc)}, False)
        _append_step(
            state,
            "retrieve_knowledge",
            f"Retrieved {len(state.get('retrieved_docs', []))} knowledge passage(s)",
        )
        return state

    def inspect_ticket_and_records(state: SupportAgentState) -> SupportAgentState:
        ticket_info = None
        if state.get("ticket_id"):
            t_inp = {"ticket_id": state["ticket_id"]}
            try:
                ticket_info = tools.retrieve_ticket_information(t_inp)
                _record_tool(state, "retrieve_ticket_information", t_inp, ticket_info)
                if ticket_info:
                    if ticket_info.get("order_reference") and not state.get("order_number"):
                        state["order_number"] = ticket_info["order_reference"]
                    if ticket_info.get("customer_email") and not state.get("customer_email"):
                        state["customer_email"] = ticket_info["customer_email"]
            except Exception as exc:
                _record_tool(state, "retrieve_ticket_information", t_inp, {"error": str(exc)}, False)
        state["ticket_info"] = ticket_info

        if state.get("order_number"):
            o_inp = {"order_number": state["order_number"]}
            try:
                order_info = tools.retrieve_order_information(o_inp)
                state["order_info"] = order_info
                _record_tool(state, "retrieve_order_information", o_inp, order_info)
            except Exception as exc:
                _record_tool(state, "retrieve_order_information", o_inp, {"error": str(exc)}, False)

        if state.get("customer_email"):
            c_inp = {"email": state["customer_email"]}
            try:
                cust_info = tools.retrieve_customer_information(c_inp)
                state["customer_info"] = cust_info
                _record_tool(state, "retrieve_customer_information", c_inp, cust_info)
            except Exception as exc:
                _record_tool(state, "retrieve_customer_information", c_inp, {"error": str(exc)}, False)

        if state.get("classified_intent") == "operational_metrics_review":
            m_inp = {"days": 30}
            try:
                m_info = tools.retrieve_operational_metrics(m_inp)
                state["metrics_info"] = m_info
                _record_tool(state, "retrieve_operational_metrics", m_inp, m_info)
            except Exception as exc:
                _record_tool(state, "retrieve_operational_metrics", m_inp, {"error": str(exc)}, False)

        _append_step(state, "inspect_ticket_and_records", "Inspected permitted ticket, order, customer, and metrics tools")
        return state

    def determine_permitted_action(state: SupportAgentState) -> SupportAgentState:
        intent = state.get("classified_intent", "knowledge_lookup")
        ticket_info = state.get("ticket_info")
        order_info = state.get("order_info")

        requires_approval = False
        proposed_action: dict[str, Any] | None = None

        if intent in {"refund_and_ticket_resolution", "ticket_inspection_and_response"} and ticket_info:
            requires_approval = True
            proposed_action = {
                "action_type": "send_approved_response_and_resolve",
                "ticket_id": ticket_info["id"],
                "new_status": TicketStatus.RESOLVED.value,
                "resolution_notes": (
                    "Agent recommendation approved by human operator."
                    + (
                        f" Verified order {order_info['order_number']} ({order_info['shipping_status']})."
                        if order_info
                        else ""
                    )
                ),
            }
        elif intent == "ticket_creation":
            requires_approval = True
            proposed_action = {
                "action_type": "create_support_ticket",
                "ticket_subject": f"Agent-triaged request: {state['user_request'][:80]}",
                "customer_name": (state.get("customer_info") or {}).get("full_name", "Enterprise Escalation"),
                "customer_email": state.get("customer_email") or "support@novaretail.example",
            }
        elif intent == "refund_and_ticket_resolution" and order_info:
            requires_approval = True
            proposed_action = {
                "action_type": "escalate_refund_review",
                "resolution_notes": (
                    f"Refund review proposed for order {order_info['order_number']} "
                    f"(shipping_status={order_info['shipping_status']})."
                ),
            }

        state["requires_approval"] = requires_approval
        state["proposed_action"] = proposed_action
        _append_step(
            state,
            "determine_permitted_action",
            f"requires_approval={requires_approval}"
            + (f", action={proposed_action['action_type']}" if proposed_action else ", read_only"),
        )
        return state

    def generate_recommendation(state: SupportAgentState) -> SupportAgentState:
        docs = state.get("retrieved_docs", [])
        order_info = state.get("order_info")
        ticket_info = state.get("ticket_info")
        metrics_info = state.get("metrics_info")

        lines: list[str] = []
        if ticket_info:
            lines.append(
                f"Ticket **{ticket_info['ticket_number']}** ({ticket_info['category']}, "
                f"priority={ticket_info['priority']}, status={ticket_info['status']}): {ticket_info['subject']}"
            )
        if order_info:
            lines.append(
                f"Verified Order **{order_info['order_number']}**: order_status=`{order_info['order_status']}`, "
                f"payment_status=`{order_info['payment_status']}`, shipping_status=`{order_info['shipping_status']}`."
            )
        elif state.get("order_number"):
            lines.append(
                f"Order `{state['order_number']}` was NOT found in the NovaRetail commerce system (no data fabricated)."
            )

        if docs:
            lines.append(
                f"Policy Grounding ({docs[0]['filename']}): \"{docs[0]['excerpt'][:240].strip()}\""
            )
        else:
            lines.append("No matching enterprise knowledge documents were retrieved for this request.")

        if metrics_info:
            lines.append(
                f"Operational Snapshot (30d): {metrics_info['total_tickets']} tickets, "
                f"{metrics_info['resolved_tickets']} resolved, "
                f"{metrics_info['ai_approval_rate_pct']}% AI approval rate."
            )

        draft = None
        if ticket_info:
            draft = (
                f"Hello {ticket_info['customer_name']},\n\n"
                + (
                    f"Regarding order {order_info['order_number']}, its current shipping status is "
                    f"'{order_info['shipping_status']}' and payment status is '{order_info['payment_status']}'. "
                    if order_info
                    else ""
                )
                + (
                    f"Per our policy ({docs[0]['filename']}): {docs[0]['excerpt'][:200].strip()}\n\n"
                    if docs
                    else "Our team has reviewed your request and will proceed per company guidelines.\n\n"
                )
                + "Best regards,\nNovaRetail Support"
            )
            if state.get("proposed_action"):
                state["proposed_action"]["response_draft"] = draft

        state["response_draft"] = draft
        state["recommendation"] = "\n".join(lines)
        _append_step(state, "generate_recommendation", "Generated grounded recommendation and optional response draft")
        return state

    def route_after_recommendation(state: SupportAgentState) -> str:
        return "request_human_approval" if state.get("requires_approval") else "record_execution_result"

    def request_human_approval(state: SupportAgentState) -> SupportAgentState:
        state["status"] = "awaiting_approval"
        _append_step(
            state,
            "request_human_approval",
            "Paused execution; consequential action requires human approval",
        )
        return state

    def record_execution_result(state: SupportAgentState) -> SupportAgentState:
        state["status"] = "completed"
        _append_step(state, "record_execution_result", "Completed read-only workflow cleanly")
        return state

    graph = StateGraph(SupportAgentState)
    graph.add_node("understand_request", understand_request)
    graph.add_node("classify_intent", classify_intent)
    graph.add_node("retrieve_knowledge", retrieve_knowledge)
    graph.add_node("inspect_ticket_and_records", inspect_ticket_and_records)
    graph.add_node("determine_permitted_action", determine_permitted_action)
    graph.add_node("generate_recommendation", generate_recommendation)
    graph.add_node("request_human_approval", request_human_approval)
    graph.add_node("record_execution_result", record_execution_result)

    graph.add_edge(START, "understand_request")
    graph.add_edge("understand_request", "classify_intent")
    graph.add_edge("classify_intent", "retrieve_knowledge")
    graph.add_edge("retrieve_knowledge", "inspect_ticket_and_records")
    graph.add_edge("inspect_ticket_and_records", "determine_permitted_action")
    graph.add_edge("determine_permitted_action", "generate_recommendation")
    graph.add_conditional_edges(
        "generate_recommendation",
        route_after_recommendation,
        {
            "request_human_approval": "request_human_approval",
            "record_execution_result": "record_execution_result",
        },
    )
    graph.add_edge("request_human_approval", END)
    graph.add_edge("record_execution_result", END)

    return graph.compile()


def run_enterprise_support_agent(
    db: Session,
    *,
    organization_id: str,
    user_id: str,
    user_role: str,
    user_request: str,
    ticket_id: str | None = None,
    timeout_seconds: float = 25.0,
) -> AgentExecution:
    """Invoke the LangGraph Enterprise Support Agent and persist its execution trace."""
    t0 = time.perf_counter()
    execution = AgentExecution(
        organization_id=organization_id,
        user_id=user_id,
        ticket_id=ticket_id,
        agent_name="Enterprise Support Agent",
        user_request=user_request,
        status="running",
    )
    db.add(execution)
    db.commit()
    db.refresh(execution)

    tools = ControlledToolRegistry(db=db, organization_id=organization_id, user_role=user_role)
    compiled = build_support_agent_graph(tools)

    initial_state: SupportAgentState = {
        "organization_id": organization_id,
        "user_id": user_id,
        "user_role": user_role,
        "user_request": user_request,
        "ticket_id": ticket_id,
        "steps": [],
        "tool_calls": [],
        "step_count": 0,
        "started_at": t0,
        "timeout_seconds": timeout_seconds,
    }

    try:
        final_state = compiled.invoke(initial_state)
        duration_ms = (time.perf_counter() - t0) * 1000.0
        execution.classified_intent = final_state.get("classified_intent")
        execution.status = final_state.get("status", "completed")
        execution.steps_json = json.dumps(final_state.get("steps", []), default=str)
        execution.tool_calls_json = json.dumps(final_state.get("tool_calls", []), default=str)
        execution.requires_approval = bool(final_state.get("requires_approval", False))
        execution.proposed_action_json = (
            json.dumps(final_state.get("proposed_action"), default=str)
            if final_state.get("proposed_action")
            else None
        )
        execution.result_json = json.dumps(
            {
                "recommendation": final_state.get("recommendation", ""),
                "response_draft": final_state.get("response_draft"),
                "retrieved_docs": final_state.get("retrieved_docs", []),
                "order_info": final_state.get("order_info"),
                "ticket_info": final_state.get("ticket_info"),
                "metrics_info": final_state.get("metrics_info"),
            },
            default=str,
        )
        execution.duration_ms = round(duration_ms, 2)
        db.commit()
        db.refresh(execution)

        AI_REQUESTS_TOTAL.labels(operation="agent", provider_mode="langgraph", status="success").inc()
        AI_LATENCY_SECONDS.labels(operation="agent").observe(duration_ms / 1000.0)
        record_operational_metric(
            db,
            organization_id=organization_id,
            metric_type="agent_execution",
            success=True,
            latency_ms=duration_ms,
            provider_mode="langgraph",
        )
        record_audit_log(
            db,
            organization_id=organization_id,
            user_id=user_id,
            action="agent.executed",
            resource_type="agent_execution",
            resource_id=execution.id,
            details={
                "intent": execution.classified_intent,
                "status": execution.status,
                "requires_approval": execution.requires_approval,
            },
        )
        return execution

    except TimeoutError as exc:
        duration_ms = (time.perf_counter() - t0) * 1000.0
        execution.status = "timed_out"
        execution.error_message = str(exc)
        execution.duration_ms = round(duration_ms, 2)
        db.commit()
        db.refresh(execution)
        record_operational_metric(
            db,
            organization_id=organization_id,
            metric_type="agent_execution",
            success=False,
            latency_ms=duration_ms,
            error_code="TimeoutError",
        )
        return execution

    except Exception as exc:
        duration_ms = (time.perf_counter() - t0) * 1000.0
        execution.status = "failed"
        execution.error_message = str(exc)[:1000]
        execution.duration_ms = round(duration_ms, 2)
        db.commit()
        db.refresh(execution)
        AI_REQUESTS_TOTAL.labels(operation="agent", provider_mode="langgraph", status="failed").inc()
        record_operational_metric(
            db,
            organization_id=organization_id,
            metric_type="agent_execution",
            success=False,
            latency_ms=duration_ms,
            error_code=type(exc).__name__,
        )
        return execution


def decide_agent_execution(
    db: Session,
    *,
    execution: AgentExecution,
    approver_id: str,
    approver_role: str,
    approve: bool,
    notes: str | None = None,
) -> AgentExecution:
    """Approve or reject a paused LangGraph execution and run permitted post-approval action."""
    if not has_permission(approver_role, "agents:approve"):
        raise PermissionError("Insufficient permissions to approve or reject agent actions")
    if execution.status != "awaiting_approval":
        raise ValueError(f"Execution is '{execution.status}', not awaiting_approval")

    now = datetime.now(timezone.utc)
    steps = json.loads(execution.steps_json or "[]")
    result = json.loads(execution.result_json or "{}")

    if not approve:
        execution.status = "rejected"
        execution.approved_by = approver_id
        execution.approved_at = now
        steps.append(
            {
                "step": len(steps) + 1,
                "node": "human_rejected",
                "detail": notes or "Proposed action rejected by human operator",
                "timestamp": now.isoformat(),
            }
        )
        execution.steps_json = json.dumps(steps)
        db.commit()
        db.refresh(execution)
        record_audit_log(
            db,
            organization_id=execution.organization_id,
            user_id=approver_id,
            action="agent.action_rejected",
            resource_type="agent_execution",
            resource_id=execution.id,
            details={"notes": notes},
        )
        return execution

    # Execute validated proposed action upon approval
    proposed_raw = json.loads(execution.proposed_action_json or "{}")
    action = ProposedTicketUpdateInput(**proposed_raw)
    action_outcome: dict[str, Any] = {"action_type": action.action_type, "executed": True}

    if action.action_type in {"send_approved_response_and_resolve", "update_ticket_status"} and action.ticket_id:
        ticket = (
            db.query(SupportTicket)
            .filter(
                SupportTicket.id == action.ticket_id,
                SupportTicket.organization_id == execution.organization_id,
            )
            .first()
        )
        if ticket:
            ticket.status = action.new_status or TicketStatus.RESOLVED.value
            ticket.resolution_notes = notes or action.resolution_notes or "Approved via Enterprise Support Agent"
            if ticket.status in {TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value}:
                ticket.resolved_at = now
            action_outcome["ticket_number"] = ticket.ticket_number
            action_outcome["new_status"] = ticket.status
    elif action.action_type == "create_support_ticket":
        created = create_ticket(
            db,
            organization_id=execution.organization_id,
            customer_name=action.customer_name or "Enterprise Customer",
            customer_email=action.customer_email or "support@novaretail.example",
            subject=action.ticket_subject or "Agent-created ticket",
            description=execution.user_request,
            actor_user_id=approver_id,
            auto_triage=False,
        )
        action_outcome["created_ticket_number"] = created.ticket_number
    elif action.action_type == "escalate_refund_review":
        action_outcome["escalation_note"] = notes or action.resolution_notes

    steps.append(
        {
            "step": len(steps) + 1,
            "node": "execute_approved_action",
            "detail": f"Executed approved action '{action.action_type}'",
            "timestamp": now.isoformat(),
        }
    )
    result["approved_action_outcome"] = action_outcome
    execution.status = "completed"
    execution.approved_by = approver_id
    execution.approved_at = now
    execution.steps_json = json.dumps(steps)
    execution.result_json = json.dumps(result, default=str)
    db.commit()
    db.refresh(execution)

    record_audit_log(
        db,
        organization_id=execution.organization_id,
        user_id=approver_id,
        action="agent.action_approved",
        resource_type="agent_execution",
        resource_id=execution.id,
        details=action_outcome,
    )
    return execution
