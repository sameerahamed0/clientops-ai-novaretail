"""E-commerce integration interface and NovaRetail Demo Commerce Adapter."""

import json
from abc import ABC, abstractmethod
from typing import Any

from sqlalchemy.orm import Session

from app.models.operations import CommerceCustomer, CommerceOrder, CommerceProduct
from app.monitoring.telemetry import INTEGRATION_CALLS_TOTAL


class BaseCommerceAdapter(ABC):
    """Abstract interface for e-commerce ERP/OMS integrations (Shopify, Magento, NovaRetail Demo)."""

    is_demo: bool = True

    @abstractmethod
    def list_customers(self, organization_id: str, search: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def get_customer_by_email(self, organization_id: str, email: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    def list_products(self, organization_id: str, limit: int = 50) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def list_orders(self, organization_id: str, status: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def get_order_by_number(self, organization_id: str, order_number: str) -> dict[str, Any] | None:
        ...


class NovaRetailDemoCommerceAdapter(BaseCommerceAdapter):
    """Simulated NovaRetail commerce backend querying tenant-isolated demo commerce tables."""

    is_demo = True

    def __init__(self, db: Session) -> None:
        self.db = db

    def list_customers(
        self, organization_id: str, search: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        q = self.db.query(CommerceCustomer).filter(
            CommerceCustomer.organization_id == organization_id
        )
        if search:
            like = f"%{search.strip()}%"
            q = q.filter(
                (CommerceCustomer.full_name.ilike(like))
                | (CommerceCustomer.email.ilike(like))
                | (CommerceCustomer.customer_code.ilike(like))
            )
        rows = q.order_by(CommerceCustomer.created_at.desc()).limit(limit).all()
        INTEGRATION_CALLS_TOTAL.labels(adapter="novaretail_demo", status="success").inc()
        return [
            {
                "id": r.id,
                "customer_code": r.customer_code,
                "full_name": r.full_name,
                "email": r.email,
                "tier": r.tier,
                "lifetime_value": r.lifetime_value,
                "adapter_mode": "novaretail_demo",
            }
            for r in rows
        ]

    def get_customer_by_email(self, organization_id: str, email: str) -> dict[str, Any] | None:
        r = (
            self.db.query(CommerceCustomer)
            .filter(
                CommerceCustomer.organization_id == organization_id,
                CommerceCustomer.email.ilike(email.strip()),
            )
            .first()
        )
        if not r:
            return None
        orders = (
            self.db.query(CommerceOrder)
            .filter(
                CommerceOrder.organization_id == organization_id,
                CommerceOrder.customer_id == r.id,
            )
            .order_by(CommerceOrder.ordered_at.desc())
            .limit(10)
            .all()
        )
        return {
            "id": r.id,
            "customer_code": r.customer_code,
            "full_name": r.full_name,
            "email": r.email,
            "tier": r.tier,
            "lifetime_value": r.lifetime_value,
            "recent_orders": [o.order_number for o in orders],
            "adapter_mode": "novaretail_demo",
        }

    def list_products(self, organization_id: str, limit: int = 50) -> list[dict[str, Any]]:
        rows = (
            self.db.query(CommerceProduct)
            .filter(CommerceProduct.organization_id == organization_id)
            .order_by(CommerceProduct.sku.asc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": r.id,
                "sku": r.sku,
                "name": r.name,
                "category": r.category,
                "price": r.price,
                "stock_qty": r.stock_qty,
                "is_active": r.is_active,
                "adapter_mode": "novaretail_demo",
            }
            for r in rows
        ]

    def list_orders(
        self, organization_id: str, status: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        q = self.db.query(CommerceOrder, CommerceCustomer).join(
            CommerceCustomer, CommerceOrder.customer_id == CommerceCustomer.id
        ).filter(CommerceOrder.organization_id == organization_id)
        if status:
            q = q.filter(CommerceOrder.order_status == status)
        rows = q.order_by(CommerceOrder.ordered_at.desc()).limit(limit).all()
        return [self._serialize_order(o, c) for o, c in rows]

    def get_order_by_number(self, organization_id: str, order_number: str) -> dict[str, Any] | None:
        normalized = order_number.strip().upper()
        row = (
            self.db.query(CommerceOrder, CommerceCustomer)
            .join(CommerceCustomer, CommerceOrder.customer_id == CommerceCustomer.id)
            .filter(
                CommerceOrder.organization_id == organization_id,
                CommerceOrder.order_number == normalized,
            )
            .first()
        )
        INTEGRATION_CALLS_TOTAL.labels(adapter="novaretail_demo", status="success").inc()
        if not row:
            return None
        return self._serialize_order(row[0], row[1])

    @staticmethod
    def _serialize_order(order: CommerceOrder, customer: CommerceCustomer) -> dict[str, Any]:
        try:
            items = json.loads(order.items_json)
        except Exception:
            items = []
        return {
            "id": order.id,
            "order_number": order.order_number,
            "customer_name": customer.full_name,
            "customer_email": customer.email,
            "order_status": order.order_status,
            "payment_status": order.payment_status,
            "shipping_status": order.shipping_status,
            "carrier": order.carrier,
            "tracking_number": order.tracking_number,
            "total_amount": order.total_amount,
            "items": items,
            "ordered_at": order.ordered_at.isoformat(),
            "adapter_mode": "novaretail_demo",
        }
