"""Tests for Authentication, JWT lifecycle, RBAC, and strict multi-tenant isolation."""

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, register_org_user


def test_register_login_refresh_and_logout_revocation(client: TestClient) -> None:
    reg = register_org_user(
        client,
        email="alice@alpha.example",
        org_name="Alpha Corp",
        org_slug="alpha-corp",
    )
    access = reg["access_token"]
    refresh = reg["refresh_token"]

    me = client.get("/api/v1/auth/me", headers=auth_headers(access))
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "alice@alpha.example"
    assert me.json()["user"]["role"] == "org_admin"

    # Refresh rotation
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200
    new_access = ref.json()["access_token"]
    assert new_access

    # Old refresh token must be revoked
    reuse_ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert reuse_ref.status_code == 401

    # Logout revokes access token
    out = client.post("/api/v1/auth/logout", json={}, headers=auth_headers(new_access))
    assert out.status_code == 200

    blocked = client.get("/api/v1/auth/me", headers=auth_headers(new_access))
    assert blocked.status_code == 401


def test_rbac_enforcement_and_tenant_isolation(client: TestClient) -> None:
    alpha = register_org_user(
        client,
        email="admin@alpha.example",
        org_name="Alpha Retail",
        org_slug="alpha-retail",
    )
    beta = register_org_user(
        client,
        email="admin@beta.example",
        org_name="Beta Goods",
        org_slug="beta-goods",
    )
    alpha_hdr = auth_headers(alpha["access_token"])
    beta_hdr = auth_headers(beta["access_token"])

    # Create a viewer in Alpha
    v_resp = client.post(
        "/api/v1/organizations/users",
        headers=alpha_hdr,
        json={
            "email": "viewer@alpha.example",
            "password": "ViewerPass!123",
            "full_name": "Alpha Viewer",
            "role": "viewer",
        },
    )
    assert v_resp.status_code == 201

    v_login = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@alpha.example", "password": "ViewerPass!123"},
    ).json()
    viewer_hdr = auth_headers(v_login["access_token"])

    # Viewer cannot upload documents or manage users
    deny_user_mgmt = client.get("/api/v1/organizations/users", headers=viewer_hdr)
    assert deny_user_mgmt.status_code == 403

    deny_upload = client.post(
        "/api/v1/documents/upload",
        headers=viewer_hdr,
        files={"file": ("note.txt", b"Hello policy", "text/plain")},
    )
    assert deny_upload.status_code == 403

    # Alpha admin uploads a secret Alpha policy & creates an Alpha ticket
    up = client.post(
        "/api/v1/documents/upload",
        headers=alpha_hdr,
        files={
            "file": (
                "alpha_secret.md",
                b"Alpha Retail secret refund code: ALPHA-999-SECRET.",
                "text/markdown",
            )
        },
    )
    assert up.status_code == 201
    alpha_doc_id = up.json()["id"]

    tkt = client.post(
        "/api/v1/tickets",
        headers=alpha_hdr,
        json={
            "customer_name": "Jane Doe",
            "customer_email": "jane@customer.example",
            "subject": "Alpha order inquiry",
            "description": "Where is my Alpha order?",
        },
    )
    assert tkt.status_code == 201
    alpha_ticket_id = tkt.json()["id"]

    # Beta must NOT see Alpha's document, chunks, ticket, or RAG facts
    assert client.get(f"/api/v1/documents/{alpha_doc_id}", headers=beta_hdr).status_code == 404
    assert client.get(f"/api/v1/documents/{alpha_doc_id}/chunks", headers=beta_hdr).status_code == 404
    assert client.get(f"/api/v1/tickets/{alpha_ticket_id}", headers=beta_hdr).status_code == 404

    beta_rag = client.post(
        "/api/v1/rag/query",
        headers=beta_hdr,
        json={"question": "What is ALPHA-999-SECRET refund code?"},
    )
    assert beta_rag.status_code == 200
    assert beta_rag.json()["message"]["evidence_status"] == "insufficient"
    assert "ALPHA-999-SECRET" not in beta_rag.json()["message"]["content"]

    # Beta attempting X-Organization-ID spoofing must get 403
    spoof = client.get(
        "/api/v1/tickets",
        headers={**beta_hdr, "X-Organization-ID": alpha["organization"]["id"]},
    )
    assert spoof.status_code == 403
