"""End-to-end NovaRetail demonstration scenario and AI evaluation tests."""

from fastapi.testclient import TestClient

from scripts.seed_novaretail import seed_all
from tests.conftest import auth_headers


def test_novaretail_seed_e2e_demo_and_evaluation(client: TestClient) -> None:
    summary = seed_all()
    assert summary["customers"] >= 50
    assert summary["products"] >= 30
    assert summary["orders"] >= 100
    assert summary["tickets"] >= 50
    assert summary["documents"] >= 4

    # STEP 1: Organization admin logs in
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@novaretail.example", "password": "NovaAdmin!2026"},
    )
    assert admin_login.status_code == 200
    admin_hdr = auth_headers(admin_login.json()["access_token"])

    # STEP 2-3: Admin uploads refund policy & shipping policy (also tests ingestion)
    up_res = client.post(
        "/api/v1/documents/upload",
        headers=admin_hdr,
        data={"category": "Policies"},
        files={
            "file": (
                "Custom_Refund_Addendum.md",
                b"Unshipped orders receive a 100% full refund before carrier dispatch.",
                "text/markdown",
            )
        },
    )
    assert up_res.status_code == 201
    assert up_res.json()["status"] == "completed"

    # STEP 4-5: Support agent queries RAG about unshipped order refund policy
    agent_login = client.post(
        "/api/v1/auth/login",
        json={"email": "agent@novaretail.example", "password": "NovaAgent!2026"},
    )
    assert agent_login.status_code == 200
    agent_hdr = auth_headers(agent_login.json()["access_token"])

    rag = client.post(
        "/api/v1/rag/query",
        headers=agent_hdr,
        json={"question": "What is our refund policy for an order that has not shipped?"},
    )
    assert rag.status_code == 200
    msg = rag.json()["message"]
    assert msg["evidence_status"] in {"grounded", "partial"}
    assert len(msg["citations"]) >= 1

    # STEP 6-7: New customer support ticket arrives and AI classifies & drafts response
    tkt = client.post(
        "/api/v1/tickets",
        headers=agent_hdr,
        json={
            "customer_name": "Elena Vance",
            "customer_email": "elena.vance.0@customer.example",
            "subject": "Cancel unshipped order NR-202601",
            "description": "Order NR-202601 has not shipped yet. Please cancel and issue a refund.",
        },
    )
    assert tkt.status_code == 201
    t_data = tkt.json()
    assert t_data["order_reference"] == "NR-202601"
    assert t_data["status"] == "pending_approval"
    sug_id = t_data["suggestions"][0]["id"]

    # STEP 8-9: Support agent approves response, updates ticket, checks audit log
    rev = client.post(
        f"/api/v1/tickets/{t_data['id']}/suggestions/{sug_id}/review",
        headers=agent_hdr,
        json={"decision": "approve", "new_status": "resolved", "resolution_notes": "Demo approved"},
    )
    assert rev.status_code == 200
    assert rev.json()["ticket"]["status"] == "resolved"

    # STEP 10: Manager views analytics, monitoring, audit logs, and runs AI evaluation
    mgr_login = client.post(
        "/api/v1/auth/login",
        json={"email": "manager@novaretail.example", "password": "NovaManager!2026"},
    )
    assert mgr_login.status_code == 200
    mgr_hdr = auth_headers(mgr_login.json()["access_token"])

    analytics = client.get("/api/v1/analytics/overview", headers=mgr_hdr)
    assert analytics.status_code == 200
    assert analytics.json()["summary"]["total_tickets"] >= 56

    audit = client.get("/api/v1/monitoring/audit-logs", headers=mgr_hdr)
    assert audit.status_code == 200
    assert any(a["action"] == "ticket.suggestion_approve" for a in audit.json())

    ops = client.get("/api/v1/monitoring/operations", headers=mgr_hdr)
    assert ops.status_code == 200
    assert ops.json()["token_usage"]["available"] is False  # Never fabricated in demo mode

    eval_res = client.post("/api/v1/monitoring/evaluation/run", headers=mgr_hdr)
    assert eval_res.status_code == 200
    metrics = eval_res.json()["metrics"]
    assert metrics["rag_citation_correctness_rate"] >= 0.75
    assert metrics["ticket_classification_accuracy"] >= 0.75
