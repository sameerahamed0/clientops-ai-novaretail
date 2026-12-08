"""Tests for Support Tickets, HITL Approval, LangGraph Agent, Webhooks, and Analytics."""

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.integrations.webhooks import compute_hmac_signature
from tests.conftest import auth_headers, register_org_user


def test_ticket_ai_triage_and_human_approval_workflow(client: TestClient) -> None:
    org = register_org_user(
        client,
        email="ops@novaflow.example",
        org_name="NovaFlow",
        org_slug="novaflow",
    )
    hdr = auth_headers(org["access_token"])

    # Upload refund policy
    client.post(
        "/api/v1/documents/upload",
        headers=hdr,
        files={
            "file": (
                "refund.md",
                b"Orders not shipped yet are eligible for immediate cancellation and full refund.",
                "text/markdown",
            )
        },
    )

    # Create ticket with auto_triage=True
    t_resp = client.post(
        "/api/v1/tickets",
        headers=hdr,
        json={
            "customer_name": "Elena Vance",
            "customer_email": "elena@customer.example",
            "subject": "Please cancel my unshipped order and refund",
            "description": "My order has not shipped yet, can I get a full refund?",
        },
    )
    assert t_resp.status_code == 201
    ticket = t_resp.json()
    assert ticket["category"] == "Refunds"
    assert ticket["status"] == "pending_approval"
    assert len(ticket["suggestions"]) == 1
    suggestion_id = ticket["suggestions"][0]["id"]

    # Human approves edited response
    rev = client.post(
        f"/api/v1/tickets/{ticket['id']}/suggestions/{suggestion_id}/review",
        headers=hdr,
        json={
            "decision": "edit_and_approve",
            "edited_response": "Hi Elena, we verified your order has not shipped and approved your full refund.",
            "new_status": "resolved",
            "resolution_notes": "Approved refund per policy.",
        },
    )
    assert rev.status_code == 200
    assert rev.json()["suggestion"]["decision_status"] == "edited_approved"
    assert rev.json()["ticket"]["status"] == "resolved"

    # Analytics reflects actual DB ticket & approval rate
    ana = client.get("/api/v1/analytics/overview", headers=hdr)
    assert ana.status_code == 200
    summary = ana.json()["summary"]
    assert summary["total_tickets"] == 1
    assert summary["resolved_tickets"] == 1
    assert summary["ai_approval_rate_pct"] == 100.0


def test_langgraph_agent_execution_and_approval(client: TestClient) -> None:
    org = register_org_user(
        client,
        email="mgr@agentops.example",
        org_name="AgentOps",
        org_slug="agentops",
    )
    hdr = auth_headers(org["access_token"])

    t_resp = client.post(
        "/api/v1/tickets",
        headers=hdr,
        json={
            "customer_name": "Marcus Chen",
            "customer_email": "marcus@customer.example",
            "subject": "Refund request",
            "description": "Order has not shipped, please issue refund.",
            "auto_triage": False,
        },
    )
    ticket_id = t_resp.json()["id"]

    run_resp = client.post(
        "/api/v1/agents/support-agent/run",
        headers=hdr,
        json={
            "user_request": "Inspect this ticket, check refund policy, and propose resolution.",
            "ticket_id": ticket_id,
        },
    )
    assert run_resp.status_code == 200
    ex = run_resp.json()
    assert ex["status"] == "awaiting_approval"
    assert ex["requires_approval"] is True
    assert len(ex["steps"]) >= 5

    # Approve agent proposed action
    dec = client.post(
        f"/api/v1/agents/executions/{ex['id']}/decision",
        headers=hdr,
        json={"approve": True, "notes": "Verified and approved by manager"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "completed"
    assert dec.json()["result"]["approved_action_outcome"]["executed"] is True


def test_webhook_hmac_verification_and_idempotency(client: TestClient) -> None:
    org = register_org_user(
        client,
        email="hook@hooks.example",
        org_name="HookCorp",
        org_slug="hookcorp",
    )
    org_id = org["organization"]["id"]
    secret = get_settings().webhook_default_secret
    body = b'{"event_type":"order.updated","idempotency_key":"evt-1001","data":{"order":"NR-202601"}}'
    sig = f"sha256={compute_hmac_signature(body, secret)}"

    # Invalid signature rejected
    bad = client.post(
        f"/api/v1/integrations/webhooks/incoming/{org_id}",
        content=body,
        headers={"Content-Type": "application/json", "X-ClientOps-Signature": "sha256=deadbeef"},
    )
    assert bad.status_code == 401

    # Valid signature accepted
    ok1 = client.post(
        f"/api/v1/integrations/webhooks/incoming/{org_id}",
        content=body,
        headers={"Content-Type": "application/json", "X-ClientOps-Signature": sig},
    )
    assert ok1.status_code == 200
    assert ok1.json()["duplicate"] is False

    # Replay with same idempotency_key detected as duplicate
    ok2 = client.post(
        f"/api/v1/integrations/webhooks/incoming/{org_id}",
        content=body,
        headers={"Content-Type": "application/json", "X-ClientOps-Signature": sig},
    )
    assert ok2.status_code == 200
    assert ok2.json()["duplicate"] is True
