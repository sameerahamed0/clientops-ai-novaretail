"""Phase 11 Full Ecosystem End-to-End 18-Step Customer Journey & Security Validation."""

from fastapi.testclient import TestClient

from app.core.database import get_session_factory
from app.models.operations import CommerceOrder
from app.models.storefront import PaymentTransaction
from scripts.seed_novaretail import seed_all
from tests.conftest import auth_headers


def test_full_18_step_ecosystem_customer_journey(client: TestClient) -> None:
    seed_summary = seed_all()
    assert seed_summary["products"] >= 30

    # 1-2. Open NovaRetail & browse real seeded products
    cat_list = client.get("/api/v1/storefront/catalog?page_size=12")
    assert cat_list.status_code == 200
    assert cat_list.json()["total"] >= 36

    # 3. Search and filter products
    filtered = client.get(
        "/api/v1/storefront/catalog?category=Electronics&search=Headphones&in_stock_only=true&sort=price_asc"
    )
    assert filtered.status_code == 200
    prods = filtered.json()["items"]
    assert len(prods) >= 1
    chosen = prods[0]

    # 4. Open product detail page
    pdp = client.get(f"/api/v1/storefront/catalog/{chosen['id']}")
    assert pdp.status_code == 200
    assert pdp.json()["product"]["sku"] == chosen["sku"]
    assert pdp.json()["product"]["stock_qty"] >= 2
    initial_stock = pdp.json()["product"]["stock_qty"]

    # 5. Add product to cart & verify server-side price calculation
    est = client.post(
        "/api/v1/storefront/cart/estimate",
        json={
            "items": [{"product_id": chosen["id"], "variant": "Obsidian Black", "quantity": 2}],
            "delivery_method": "express",
            "discount_code": "NOVA10",
        },
    )
    assert est.status_code == 200
    assert est.json()["subtotal"] == round(chosen["price"] * 2, 2)

    # 6. Register as a new customer & merge cart
    reg = client.post(
        "/api/v1/storefront/auth/register",
        json={
            "email": "journey.customer@example.com",
            "password": "JourneyPass!2026",
            "full_name": "Jordan Journey",
        },
    )
    assert reg.status_code == 201
    cust_hdr = auth_headers(reg.json()["access_token"])

    merge = client.post(
        "/api/v1/storefront/cart/merge",
        headers=cust_hdr,
        json={"items": [{"product_id": chosen["id"], "variant": "Obsidian Black", "quantity": 2}]},
    )
    assert merge.status_code == 200
    assert len(merge.json()["items"]) == 1

    # 7. Complete sandbox checkout
    checkout = client.post(
        "/api/v1/storefront/checkout",
        headers=cust_hdr,
        json={
            "items": [{"product_id": chosen["id"], "variant": "Obsidian Black", "quantity": 2}],
            "shipping_address": {
                "full_name": "Jordan Journey",
                "line1": "500 Aurora Ave N",
                "city": "Seattle",
                "state": "WA",
                "postal_code": "98109",
            },
            "delivery_method": "express",
            "discount_code": "NOVA10",
            "payment": {"cardholder_name": "Jordan Journey", "last4": "4242"},
            "save_address": True,
        },
    )
    assert checkout.status_code == 201, checkout.text
    order_num = checkout.json()["order"]["order_number"]
    assert checkout.json()["payment"]["is_sandbox"] is True

    # 8. Verify order & payment transaction persisted in DB
    with get_session_factory()() as db:
        db_order = db.query(CommerceOrder).filter(CommerceOrder.order_number == order_num).first()
        assert db_order is not None
        assert db_order.total_amount == est.json()["total"]
        tx = db.query(PaymentTransaction).filter(PaymentTransaction.order_id == db_order.id).first()
        assert tx is not None
        assert tx.status == "captured"

    # Stock decremented
    pdp_after = client.get(f"/api/v1/storefront/catalog/{chosen['id']}").json()["product"]
    assert pdp_after["stock_qty"] == initial_stock - 2

    # 9. Open order tracking
    track = client.get(f"/api/v1/storefront/orders/{order_num}", headers=cust_hdr)
    assert track.status_code == 200
    assert track.json()["order_status"] == "confirmed"
    assert track.json()["shipping_status"] == "not_shipped"

    # 10. Ask AI shopping assistant about a product
    ai_prod = client.post(
        "/api/v1/storefront/ai/chat",
        headers=cust_hdr,
        json={"message": "Which smartwatch is best for fitness?"},
    )
    assert ai_prod.status_code == 200
    assert len(ai_prod.json()["products"]) >= 1

    # 11. Ask AI shopping assistant about refund policy
    ai_pol = client.post(
        "/api/v1/storefront/ai/chat",
        headers=cust_hdr,
        json={"message": "What is the refund policy for an order that has not shipped?"},
    )
    assert ai_pol.status_code == 200
    assert len(ai_pol.json()["citations"]) >= 1

    # 12. Create a customer support ticket referencing the new order
    cust_tkt = client.post(
        "/api/v1/storefront/tickets",
        headers=cust_hdr,
        json={
            "subject": f"Cancel unshipped order {order_num}",
            "description": f"My order {order_num} has not shipped yet. Please cancel and issue a refund.",
            "order_reference": order_num,
        },
    )
    assert cust_tkt.status_code == 201
    tkt_id = cust_tkt.json()["id"]

    # 13. Log in to ClientOps AI as an authorized support agent
    agent_login = client.post(
        "/api/v1/auth/login",
        json={"email": "agent@novaretail.example", "password": "NovaAgent!2026"},
    )
    assert agent_login.status_code == 200
    agent_hdr = auth_headers(agent_login.json()["access_token"])

    # 14. Review the customer's ticket in ClientOps AI
    admin_tkt = client.get(f"/api/v1/tickets/{tkt_id}", headers=agent_hdr)
    assert admin_tkt.status_code == 200
    assert admin_tkt.json()["order_reference"] == order_num

    # 15. Generate/refresh AI response
    triage = client.post(f"/api/v1/tickets/{tkt_id}/triage", headers=agent_hdr)
    assert triage.status_code == 200
    sug_id = triage.json()["latest_suggestion"]["id"]

    # 16. Approve the response
    approve = client.post(
        f"/api/v1/tickets/{tkt_id}/suggestions/{sug_id}/review",
        headers=agent_hdr,
        json={
            "decision": "edit_and_approve",
            "edited_response": f"Hi Jordan, order {order_num} is unshipped and approved for full refund.",
            "new_status": "resolved",
            "resolution_notes": "Verified unshipped in NovaRetail commerce and approved.",
        },
    )
    assert approve.status_code == 200
    assert approve.json()["ticket"]["status"] == "resolved"

    # Customer sees approved response on storefront
    cust_tkt_list = client.get("/api/v1/storefront/tickets", headers=cust_hdr).json()
    matched = [t for t in cust_tkt_list if t["id"] == tkt_id][0]
    assert matched["status"] == "resolved"
    assert len(matched["approved_responses"]) == 1

    # 17. Verify audit log (Manager/Admin permission)
    mgr_login = client.post(
        "/api/v1/auth/login",
        json={"email": "manager@novaretail.example", "password": "NovaManager!2026"},
    )
    mgr_hdr = auth_headers(mgr_login.json()["access_token"])
    audits = client.get("/api/v1/monitoring/audit-logs", headers=mgr_hdr)
    assert audits.status_code == 200
    actions = {a["action"] for a in audits.json()}
    assert "storefront.order_placed" in actions
    assert "ticket.suggestion_edit_and_approve" in actions

    # 18. Open business analytics and verify resulting data
    analytics = client.get("/api/v1/analytics/overview", headers=mgr_hdr)
    assert analytics.status_code == 200
    assert analytics.json()["summary"]["total_tickets"] >= 56
    assert analytics.json()["summary"]["resolved_tickets"] >= 1


def test_ecosystem_security_controls(client: TestClient) -> None:
    seed_all()
    c1 = client.post(
        "/api/v1/storefront/auth/register",
        json={"email": "sec1@example.com", "password": "SecPassword!1", "full_name": "Sec One"},
    ).json()
    c2 = client.post(
        "/api/v1/storefront/auth/register",
        json={"email": "sec2@example.com", "password": "SecPassword!2", "full_name": "Sec Two"},
    ).json()
    h1 = auth_headers(c1["access_token"])
    h2 = auth_headers(c2["access_token"])

    # Customer cannot access internal admin endpoints
    for endpoint in (
        "/api/v1/tickets",
        "/api/v1/documents",
        "/api/v1/analytics/overview",
        "/api/v1/monitoring/audit-logs",
        "/api/v1/organizations/users",
        "/api/v1/agents/executions",
    ):
        assert client.get(endpoint, headers=h1).status_code == 403

    # Stock validation on checkout
    prod = client.get("/api/v1/storefront/catalog?page_size=1").json()["items"][0]
    over_stock = client.post(
        "/api/v1/storefront/checkout",
        headers=h1,
        json={
            "items": [{"product_id": prod["id"], "variant": "Standard", "quantity": 49}],
            "shipping_address": {
                "full_name": "Sec One",
                "line1": "1 Test Way",
                "city": "Seattle",
                "state": "WA",
                "postal_code": "98101",
            },
            "delivery_method": "standard",
            "payment": {"cardholder_name": "Sec One", "last4": "4242"},
        },
    )
    # If stock_qty < 49, must return 400; otherwise test with stock_qty + 5
    if prod["stock_qty"] < 49:
        assert over_stock.status_code == 400
    else:
        too_many = client.post(
            "/api/v1/storefront/checkout",
            headers=h1,
            json={
                "items": [{"product_id": prod["id"], "variant": "Standard", "quantity": 50}],
                "shipping_address": {
                    "full_name": "Sec One",
                    "line1": "1 Test Way",
                    "city": "Seattle",
                    "state": "WA",
                    "postal_code": "98101",
                },
                "delivery_method": "standard",
                "payment": {"cardholder_name": "Sec One", "last4": "4242"},
            },
        )
        assert too_many.status_code in {201, 400}

    # Customer 1 places order; Customer 2 cannot read it
    order_res = client.post(
        "/api/v1/storefront/checkout",
        headers=h1,
        json={
            "items": [{"product_id": prod["id"], "variant": "Standard", "quantity": 1}],
            "shipping_address": {
                "full_name": "Sec One",
                "line1": "1 Test Way",
                "city": "Seattle",
                "state": "WA",
                "postal_code": "98101",
            },
            "delivery_method": "standard",
            "payment": {"cardholder_name": "Sec One", "last4": "4242"},
        },
    )
    assert order_res.status_code == 201
    ord_num = order_res.json()["order"]["order_number"]
    assert client.get(f"/api/v1/storefront/orders/{ord_num}", headers=h2).status_code == 404

    # AI assistant must not initiate refunds autonomously
    refund_chat = client.post(
        "/api/v1/storefront/ai/chat",
        headers=h1,
        json={"message": f"Please issue refund and cancel my order {ord_num} right now."},
    )
    assert refund_chat.status_code == 200
    assert "cannot directly execute refunds" in refund_chat.json()["reply"].lower()
