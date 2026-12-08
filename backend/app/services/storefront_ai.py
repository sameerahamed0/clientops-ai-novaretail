"""AI Shopping Assistant combining ClientOps RAG policies, live catalog, and authenticated order lookup."""

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.ai.rag.engine import answer_question
from app.models.auth import User
from app.models.operations import CommerceCustomer, CommerceOrder, CommerceProduct


def _search_catalog_products(
    db: Session, organization_id: str, query: str, limit: int = 4
) -> list[dict[str, Any]]:
    tokens = [t for t in re.findall(r"[a-z0-9]{2,}", query.lower()) if t not in {"the", "and", "for", "with", "which", "best", "these", "two", "are", "what"}]
    products = (
        db.query(CommerceProduct)
        .filter(
            CommerceProduct.organization_id == organization_id,
            CommerceProduct.is_active.is_(True),
        )
        .all()
    )
    scored: list[tuple[int, CommerceProduct]] = []
    for p in products:
        hay = f"{p.name} {p.category} {p.description} {p.specs_json}".lower()
        score = sum(2 if tok in p.name.lower() else (1 if tok in hay else 0) for tok in tokens)
        if score > 0:
            scored.append((score, p))
    scored.sort(key=lambda pair: (pair[0], pair[1].rating or 0.0), reverse=True)
    return [
        {
            "id": p.id,
            "sku": p.sku,
            "name": p.name,
            "category": p.category,
            "price": p.price,
            "original_price": p.original_price,
            "stock_qty": p.stock_qty,
            "rating": p.rating,
            "specs": json.loads(p.specs_json or "{}"),
            "image_url": p.image_url,
        }
        for _, p in scored[:limit]
    ]


def run_storefront_assistant(
    db: Session,
    *,
    organization_id: str,
    message: str,
    current_user: User | None = None,
    compare_product_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Answer customer shopping, comparison, policy, and authenticated order queries without hallucination."""
    lower = message.lower()

    # Check if customer asks about personal orders or refund actions
    asks_order = any(
        w in lower for w in ("my order", "where is my", "track", "order status", "nr-")
    )
    asks_refund_action = any(
        w in lower for w in ("issue refund", "process refund", "refund my", "cancel my order")
    )
    asks_policy = any(
        w in lower
        for w in ("return", "refund", "shipping", "delivery", "warranty", "policy", "vip", "unopened")
    )
    asks_compare = "compare" in lower or bool(compare_product_ids)

    actions_suggested: list[dict[str, str]] = []
    referenced_products: list[dict[str, Any]] = []
    citations: list[dict[str, Any]] = []
    order_summary: dict[str, Any] | None = None
    sections: list[str] = []

    # 1. Authenticated order lookup (never expose personal order data without auth)
    if asks_order:
        if current_user is None:
            sections.append(
                "To check your personal order status or tracking details, please **sign in to your NovaRetail account** first. "
                "Once signed in, I can look up your orders directly."
            )
            actions_suggested.append({"type": "navigate", "label": "Sign In to View Orders", "to": "/account"})
        else:
            cust = (
                db.query(CommerceCustomer)
                .filter(
                    CommerceCustomer.organization_id == organization_id,
                    CommerceCustomer.email.ilike(current_user.email),
                )
                .first()
            )
            order_match = re.search(r"\b(NR-\d+)\b", message, re.IGNORECASE)
            order_obj = None
            if cust:
                q = db.query(CommerceOrder).filter(
                    CommerceOrder.organization_id == organization_id,
                    CommerceOrder.customer_id == cust.id,
                )
                if order_match:
                    order_obj = q.filter(CommerceOrder.order_number == order_match.group(1).upper()).first()
                else:
                    order_obj = q.order_by(CommerceOrder.ordered_at.desc()).first()

            if order_obj:
                order_summary = {
                    "order_number": order_obj.order_number,
                    "order_status": order_obj.order_status,
                    "payment_status": order_obj.payment_status,
                    "shipping_status": order_obj.shipping_status,
                    "carrier": order_obj.carrier,
                    "tracking_number": order_obj.tracking_number,
                    "total_amount": order_obj.total_amount,
                }
                track_note = (
                    f" Carrier: {order_obj.carrier} ({order_obj.tracking_number})."
                    if order_obj.tracking_number
                    else " Tracking will be assigned once dispatched."
                )
                sections.append(
                    f"Your order **{order_obj.order_number}** (Total: \${order_obj.total_amount:.2f}) is currently "
                    f"`{order_obj.order_status}` with payment `{order_obj.payment_status}` and shipping `{order_obj.shipping_status}`.{track_note}"
                )
                actions_suggested.append(
                    {
                        "type": "navigate",
                        "label": f"Track {order_obj.order_number}",
                        "to": f"/orders/{order_obj.order_number}",
                    }
                )
            else:
                sections.append(
                    "I could not find a matching order under your signed-in account. "
                    "Please check your order number on the Order History page."
                )

    # 2. Refund/action safety boundary (requires support ticket + human approval)
    if asks_refund_action:
        sections.append(
            "For account security, I cannot directly execute refunds or cancellations. "
            "You can submit a support request, and a NovaRetail specialist will review and approve it per our policy."
        )
        actions_suggested.append(
            {"type": "navigate", "label": "Open Support Request", "to": "/support"}
        )

    # 3. Product Comparison or Catalog Discovery
    if compare_product_ids:
        rows = (
            db.query(CommerceProduct)
            .filter(
                CommerceProduct.organization_id == organization_id,
                CommerceProduct.id.in_(compare_product_ids),
            )
            .all()
        )
        referenced_products = [
            {
                "id": p.id,
                "sku": p.sku,
                "name": p.name,
                "category": p.category,
                "price": p.price,
                "original_price": p.original_price,
                "stock_qty": p.stock_qty,
                "rating": p.rating,
                "specs": json.loads(p.specs_json or "{}"),
                "image_url": p.image_url,
            }
            for p in rows
        ]
    elif not asks_order or asks_compare or not asks_policy:
        referenced_products = _search_catalog_products(db, organization_id, message, limit=4)

    if referenced_products:
        lines = []
        for p in referenced_products:
            spec_str = ", ".join(f"{k}: {v}" for k, v in list(p["specs"].items())[:3])
            stock_label = f"{p['stock_qty']} in stock" if p["stock_qty"] > 0 else "Out of stock"
            rating_label = f" • {p['rating']}★" if p["rating"] else ""
            lines.append(
                f"- **{p['name']}** (\${p['price']:.2f}, {stock_label}{rating_label})"
                + (f" — {spec_str}" if spec_str else "")
            )
        header = "Here is a side-by-side comparison from our live catalog:" if asks_compare else "Matching products in our live catalog:"
        sections.append(header + "\n" + "\n".join(lines))

    # 4. Policy RAG Reuse (from ClientOps AI knowledge base)
    if asks_policy or not sections:
        rag = answer_question(db, organization_id=organization_id, question=message, top_k=3)
        if rag.evidence_status != "insufficient":
            citations = rag.citations
            sections.append(rag.answer)
        elif not sections:
            sections.append(
                "I couldn't find matching products or policy details for that query. "
                "Try asking about specific products (e.g. smartwatches, headphones), shipping, returns, or your order status."
            )

    return {
        "reply": "\n\n".join(sections),
        "products": referenced_products,
        "citations": citations,
        "order": order_summary,
        "actions": actions_suggested,
        "requires_auth_for_orders": current_user is None and asks_order,
    }
