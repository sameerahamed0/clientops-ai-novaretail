"""Integration and isolation tests for NovaRetail Customer Storefront APIs."""

from fastapi.testclient import TestClient

from scripts.seed_novaretail import seed_all
from tests.conftest import auth_headers


def _register_customer(client: TestClient, email: str, full_name: str = "Store Customer") -> dict:
    resp = client.post(
        "/api/v1/storefront/auth/register",
        json={"email": email, "password": "CustomerPass!123", "full_name": full_name},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_storefront_catalog_filtering_sorting_and_detail(client: TestClient) -> None:
    seed_all()

    cats = client.get("/api/v1/storefront/categories")
    assert cats.status_code == 200
    cat_names = {c["name"] for c in cats.json()}
    assert "Electronics" in cat_names
    assert "Fashion" in cat_names
    assert "Home & Living" in cat_names

    # Filter by category & sort price_asc
    cat_res = client.get("/api/v1/storefront/catalog?category=Electronics&sort=price_asc")
    assert cat_res.status_code == 200
    items = cat_res.json()["items"]
    assert len(items) >= 3
    prices = [i["price"] for i in items]
    assert prices == sorted(prices)

    # Search
    search_res = client.get("/api/v1/storefront/catalog?search=Smartwatch")
    assert search_res.status_code == 200
    assert any("Smartwatch" in p["name"] for p in search_res.json()["items"])

    # Product detail + related
    prod_id = items[0]["id"]
    detail = client.get(f"/api/v1/storefront/catalog/{prod_id}")
    assert detail.status_code == 200
    assert detail.json()["product"]["id"] == prod_id
    assert isinstance(detail.json()["related_products"], list)


def test_storefront_cart_checkout_and_order_tracking(client: TestClient) -> None:
    seed_all()
    cust_a = _register_customer(client, "shopper.a@example.com", "Shopper Alpha")
    hdr_a = auth_headers(cust_a["access_token"])

    prods = client.get("/api/v1/storefront/catalog?page_size=5").json()["items"]
    target = prods[0]
    initial_stock = target["stock_qty"]

    # Server-side cart pricing & discount check
    est = client.post(
        "/api/v1/storefront/cart/estimate",
        json={
            "items": [{"product_id": target["id"], "variant": "Standard", "quantity": 2}],
            "delivery_method": "express",
            "discount_code": "NOVA10",
        },
    )
    assert est.status_code == 200
    est_data = est.json()
    expected_sub = round(target["price"] * 2, 2)
    assert est_data["subtotal"] == expected_sub
    assert est_data["discount_amount"] == round(expected_sub * 0.10, 2)
    assert est_data["shipping_cost"] == 18.99

    # Persistent cart upsert
    cart_up = client.put(
        "/api/v1/storefront/cart/items",
        headers=hdr_a,
        json={"product_id": target["id"], "variant": "Standard", "quantity": 2},
    )
    assert cart_up.status_code == 200
    assert len(cart_up.json()["items"]) == 1

    # Simulated payment decline must NOT create order
    declined = client.post(
        "/api/v1/storefront/checkout",
        headers=hdr_a,
        json={
            "items": [{"product_id": target["id"], "variant": "Standard", "quantity": 1}],
            "shipping_address": {
                "full_name": "Shopper Alpha",
                "line1": "100 Liquid Way",
                "city": "Seattle",
                "state": "WA",
                "postal_code": "98101",
            },
            "delivery_method": "standard",
            "payment": {"cardholder_name": "Shopper Alpha", "last4": "4242", "simulate_decline": True},
        },
    )
    assert declined.status_code == 402

    # Valid sandbox checkout creates order, payment, decrements stock, clears cart
    ok = client.post(
        "/api/v1/storefront/checkout",
        headers=hdr_a,
        json={
            "items": [{"product_id": target["id"], "variant": "Standard", "quantity": 2}],
            "shipping_address": {
                "full_name": "Shopper Alpha",
                "line1": "100 Liquid Way",
                "city": "Seattle",
                "state": "WA",
                "postal_code": "98101",
            },
            "delivery_method": "express",
            "discount_code": "NOVA10",
            "payment": {"cardholder_name": "Shopper Alpha", "last4": "4242", "simulate_decline": False},
            "save_address": True,
        },
    )
    assert ok.status_code == 201, ok.text
    order = ok.json()["order"]
    assert order["order_status"] == "confirmed"
    assert order["payment_status"] == "paid"
    assert ok.json()["payment"]["is_sandbox"] is True
    assert ok.json()["payment"]["last4_masked"] == "4242"

    # Stock decremented
    refreshed = client.get(f"/api/v1/storefront/catalog/{target['id']}").json()["product"]
    assert refreshed["stock_qty"] == initial_stock - 2

    # Order visible in customer's order history and tracking
    history = client.get("/api/v1/storefront/orders", headers=hdr_a)
    assert history.status_code == 200
    assert any(o["order_number"] == order["order_number"] for o in history.json())

    track = client.get(f"/api/v1/storefront/orders/{order['order_number']}", headers=hdr_a)
    assert track.status_code == 200
    assert track.json()["shipping_status"] == "not_shipped"


def test_customer_isolation_rbac_support_and_ai_assistant(client: TestClient) -> None:
    seed_all()
    cust_a = _register_customer(client, "alice.shop@example.com", "Alice Shopper")
    cust_b = _register_customer(client, "bob.shop@example.com", "Bob Shopper")
    hdr_a = auth_headers(cust_a["access_token"])
    hdr_b = auth_headers(cust_b["access_token"])

    # Customer role must be blocked from internal ClientOps admin APIs
    assert client.get("/api/v1/tickets", headers=hdr_a).status_code == 403
    assert client.get("/api/v1/analytics/overview", headers=hdr_a).status_code == 403
    assert client.get("/api/v1/monitoring/audit-logs", headers=hdr_a).status_code == 403

    # Customer A places order and creates support ticket
    prod = client.get("/api/v1/storefront/catalog?page_size=1").json()["items"][0]
    order_num = client.post(
        "/api/v1/storefront/checkout",
        headers=hdr_a,
        json={
            "items": [{"product_id": prod["id"], "variant": "Standard", "quantity": 1}],
            "shipping_address": {
                "full_name": "Alice Shopper",
                "line1": "200 Pine St",
                "city": "Seattle",
                "state": "WA",
                "postal_code": "98101",
            },
            "delivery_method": "standard",
            "payment": {"cardholder_name": "Alice Shopper", "last4": "1111"},
        },
    ).json()["order"]["order_number"]

    tkt = client.post(
        "/api/v1/storefront/tickets",
        headers=hdr_a,
        json={
            "subject": "Question about my order",
            "description": f"Please confirm dispatch timing for {order_num}.",
            "order_reference": order_num,
        },
    )
    assert tkt.status_code == 201

    # Customer B cannot see Customer A's order or support ticket
    assert client.get(f"/api/v1/storefront/orders/{order_num}", headers=hdr_b).status_code == 404
    b_tickets = client.get("/api/v1/storefront/tickets", headers=hdr_b).json()
    assert not any(t["order_reference"] == order_num for t in b_tickets)

    # AI Assistant: unauthenticated personal order query requires sign-in
    anon_order = client.post(
        "/api/v1/storefront/ai/chat",
        json={"message": "Where is my order?"},
    )
    assert anon_order.status_code == 200
    assert anon_order.json()["requires_auth_for_orders"] is True

    # AI Assistant: authenticated order lookup returns real order
    auth_order = client.post(
        "/api/v1/storefront/ai/chat",
        headers=hdr_a,
        json={"message": f"Where is my order {order_num}?"},
    )
    assert auth_order.status_code == 200
    assert auth_order.json()["order"]["order_number"] == order_num

    # AI Assistant: product & policy query
    policy_q = client.post(
        "/api/v1/storefront/ai/chat",
        json={"message": "Can I return an unopened product?"},
    )
    assert policy_q.status_code == 200
    assert len(policy_q.json()["citations"]) >= 1

    # Newsletter subscription
    news = client.post("/api/v1/storefront/newsletter", json={"email": "vip@example.com"})
    assert news.status_code == 201
