"""NovaRetail Storefront REST API router integrated directly with ClientOps AI backend."""

import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials
from jwt import InvalidTokenError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.auth import Organization, User, UserRole
from app.models.operations import CommerceCustomer, CommerceOrder, CommerceProduct
from app.models.storefront import (
    CartItem,
    CustomerAddress,
    NewsletterSubscriber,
    PaymentTransaction,
    WishlistItem,
)
from app.models.tickets import SupportTicket
from app.monitoring.telemetry import record_audit_log
from app.schemas.auth import OrganizationOut, TokenResponse, UserOut
from app.schemas.storefront import (
    AddressCreateRequest,
    CartEstimateRequest,
    CartLineInput,
    CartMergeRequest,
    CheckoutRequest,
    NewsletterRequest,
    ProfileUpdateRequest,
    StorefrontAIChatRequest,
    StorefrontRegisterRequest,
    StorefrontSupportTicketRequest,
)
from app.security.jwt_handler import create_access_token, create_refresh_token, decode_token, is_token_revoked
from app.security.passwords import hash_password
from app.security.rbac import bearer_scheme, get_current_user
from app.services.storefront_ai import run_storefront_assistant
from app.services.tickets import create_ticket

router = APIRouter(prefix="/storefront", tags=["NovaRetail Storefront"])

DELIVERY_PRICING = {
    "standard": {"label": "Standard Ground (4-6 business days)", "cost": 7.99, "free_over": 75.0, "days": 5},
    "express": {"label": "Express Two-Day Air", "cost": 18.99, "free_over": None, "days": 2},
    "priority": {"label": "Next-Day Priority", "cost": 29.99, "free_over": None, "days": 1},
}

DISCOUNT_CODES = {
    "NOVA10": 0.10,
    "LIQUID15": 0.15,
}


def _get_novaretail_org(db: Session) -> Organization:
    org = db.query(Organization).filter(Organization.slug == "novaretail").first()
    if not org:
        raise HTTPException(status_code=404, detail="NovaRetail storefront organization is not initialized")
    return org


def _get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    if not credentials or not credentials.credentials:
        return None
    try:
        payload = decode_token(credentials.credentials)
    except InvalidTokenError:
        return None
    if payload.get("type") != "access" or is_token_revoked(db, payload.get("jti", "")):
        return None
    user = db.query(User).filter(User.id == payload.get("sub")).first()
    return user if user and user.is_active else None


def _ensure_customer_record(db: Session, org_id: str, user: User) -> CommerceCustomer:
    cust = (
        db.query(CommerceCustomer)
        .filter(
            CommerceCustomer.organization_id == org_id,
            CommerceCustomer.email.ilike(user.email),
        )
        .first()
    )
    if cust:
        return cust
    code = f"CUST-{secrets.randbelow(90000) + 10000}"
    cust = CommerceCustomer(
        organization_id=org_id,
        customer_code=code,
        full_name=user.full_name,
        email=user.email.lower(),
        tier="standard",
        lifetime_value=0.0,
    )
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return cust


def _serialize_product(p: CommerceProduct) -> dict[str, Any]:
    discount_pct = None
    if p.original_price and p.original_price > p.price:
        discount_pct = round(((p.original_price - p.price) / p.original_price) * 100)
    return {
        "id": p.id,
        "sku": p.sku,
        "name": p.name,
        "category": p.category,
        "price": p.price,
        "original_price": p.original_price,
        "discount_percent": discount_pct,
        "stock_qty": p.stock_qty,
        "is_active": p.is_active,
        "description": p.description,
        "image_url": p.image_url,
        "gallery": json.loads(p.gallery_json or "[]"),
        "specs": json.loads(p.specs_json or "{}"),
        "variants": json.loads(p.variants_json or "[]"),
        "rating": p.rating,
        "review_count": p.review_count,
        "is_featured": p.is_featured,
        "is_new_arrival": p.is_new_arrival,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


def _compute_server_pricing(
    db: Session,
    *,
    org_id: str,
    items: list[CartLineInput],
    delivery_method: str,
    discount_code: str | None,
) -> dict[str, Any]:
    """Validate every product & stock count server-side; never trust client prices."""
    if not items:
        return {
            "items": [],
            "subtotal": 0.0,
            "discount_code": None,
            "discount_amount": 0.0,
            "shipping_cost": 0.0,
            "total": 0.0,
            "delivery_method": delivery_method,
            "stock_errors": [],
        }

    prod_ids = [i.product_id for i in items]
    products = (
        db.query(CommerceProduct)
        .filter(
            CommerceProduct.organization_id == org_id,
            CommerceProduct.id.in_(prod_ids),
            CommerceProduct.is_active.is_(True),
        )
        .all()
    )
    by_id = {p.id: p for p in products}

    validated_lines: list[dict[str, Any]] = []
    stock_errors: list[str] = []
    subtotal = 0.0

    for line in items:
        prod = by_id.get(line.product_id)
        if not prod:
            stock_errors.append(f"Product '{line.product_id}' is unavailable")
            continue
        if prod.stock_qty < line.quantity:
            stock_errors.append(
                f"Insufficient stock for '{prod.name}': requested {line.quantity}, available {prod.stock_qty}"
            )
        line_total = round(prod.price * line.quantity, 2)
        subtotal += line_total
        validated_lines.append(
            {
                "product_id": prod.id,
                "sku": prod.sku,
                "name": prod.name,
                "variant": line.variant,
                "qty": line.quantity,
                "unit_price": prod.price,
                "line_total": line_total,
                "image_url": prod.image_url,
                "stock_qty": prod.stock_qty,
            }
        )

    subtotal = round(subtotal, 2)
    code_norm = discount_code.strip().upper() if discount_code and discount_code.strip() else None
    discount_amount = 0.0
    applied_code = None
    if code_norm and code_norm in DISCOUNT_CODES:
        applied_code = code_norm
        discount_amount = round(subtotal * DISCOUNT_CODES[code_norm], 2)

    discounted_sub = max(0.0, round(subtotal - discount_amount, 2))
    deliv_cfg = DELIVERY_PRICING.get(delivery_method, DELIVERY_PRICING["standard"])
    if discounted_sub == 0:
        shipping_cost = 0.0
    elif deliv_cfg["free_over"] is not None and discounted_sub >= deliv_cfg["free_over"]:
        shipping_cost = 0.0
    else:
        shipping_cost = float(deliv_cfg["cost"])

    total = round(discounted_sub + shipping_cost, 2)
    return {
        "items": validated_lines,
        "subtotal": subtotal,
        "discount_code": applied_code,
        "discount_amount": discount_amount,
        "shipping_cost": shipping_cost,
        "total": total,
        "delivery_method": delivery_method,
        "delivery_label": deliv_cfg["label"],
        "estimated_days": deliv_cfg["days"],
        "stock_errors": stock_errors,
    }


# --- Catalog Endpoints ---
@router.get("/catalog")
def list_storefront_catalog(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    in_stock_only: bool = Query(default=False),
    featured: bool | None = Query(default=None),
    new_arrival: bool | None = Query(default=None),
    sort: str = Query(default="featured"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=60),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    org = _get_novaretail_org(db)
    q = db.query(CommerceProduct).filter(
        CommerceProduct.organization_id == org.id,
        CommerceProduct.is_active.is_(True),
    )
    if category:
        q = q.filter(CommerceProduct.category == category)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (CommerceProduct.name.ilike(like))
            | (CommerceProduct.description.ilike(like))
            | (CommerceProduct.category.ilike(like))
            | (CommerceProduct.sku.ilike(like))
        )
    if min_price is not None:
        q = q.filter(CommerceProduct.price >= min_price)
    if max_price is not None:
        q = q.filter(CommerceProduct.price <= max_price)
    if in_stock_only:
        q = q.filter(CommerceProduct.stock_qty > 0)
    if featured is not None:
        q = q.filter(CommerceProduct.is_featured.is_(featured))
    if new_arrival is not None:
        q = q.filter(CommerceProduct.is_new_arrival.is_(new_arrival))

    if sort == "price_asc":
        q = q.order_by(CommerceProduct.price.asc())
    elif sort == "price_desc":
        q = q.order_by(CommerceProduct.price.desc())
    elif sort == "newest":
        q = q.order_by(CommerceProduct.created_at.desc())
    elif sort == "popularity":
        q = q.order_by(CommerceProduct.review_count.desc(), CommerceProduct.rating.desc())
    else:
        q = q.order_by(CommerceProduct.is_featured.desc(), CommerceProduct.sku.asc())

    total_count = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [_serialize_product(p) for p in items],
        "total": total_count,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total_count + page_size - 1) // page_size),
    }


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    org = _get_novaretail_org(db)
    prods = (
        db.query(CommerceProduct)
        .filter(CommerceProduct.organization_id == org.id, CommerceProduct.is_active.is_(True))
        .all()
    )
    counts: dict[str, int] = {}
    images: dict[str, str] = {}
    for p in prods:
        counts[p.category] = counts.get(p.category, 0) + 1
        if p.category not in images and p.image_url:
            images[p.category] = p.image_url
    return [
        {"name": cat, "count": cnt, "image_url": images.get(cat, "")}
        for cat, cnt in sorted(counts.items())
    ]


@router.get("/catalog/{product_id}")
def get_product_detail(product_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    org = _get_novaretail_org(db)
    prod = (
        db.query(CommerceProduct)
        .filter(
            CommerceProduct.id == product_id,
            CommerceProduct.organization_id == org.id,
            CommerceProduct.is_active.is_(True),
        )
        .first()
    )
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")
    related = (
        db.query(CommerceProduct)
        .filter(
            CommerceProduct.organization_id == org.id,
            CommerceProduct.category == prod.category,
            CommerceProduct.id != prod.id,
            CommerceProduct.is_active.is_(True),
        )
        .limit(4)
        .all()
    )
    return {
        "product": _serialize_product(prod),
        "related_products": [_serialize_product(r) for r in related],
    }


@router.post("/newsletter", status_code=status.HTTP_201_CREATED)
def subscribe_newsletter(payload: NewsletterRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    org = _get_novaretail_org(db)
    email = payload.email.lower()
    existing = (
        db.query(NewsletterSubscriber)
        .filter(NewsletterSubscriber.organization_id == org.id, NewsletterSubscriber.email == email)
        .first()
    )
    if not existing:
        db.add(NewsletterSubscriber(organization_id=org.id, email=email))
        db.commit()
    return {"status": "subscribed", "email": email}


# --- Customer Auth ---
@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_customer(payload: StorefrontRegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    org = _get_novaretail_org(db)
    email = payload.email.lower()
    if db.query(User.id).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="Email is already registered")

    user = User(
        organization_id=org.id,
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=UserRole.CUSTOMER.value,
    )
    db.add(user)
    db.flush()
    _ensure_customer_record(db, org.id, user)

    settings = get_settings()
    access, _, _ = create_access_token(user.id, org.id, user.role)
    refresh, _, _ = create_refresh_token(user.id, org.id, user.role)
    record_audit_log(
        db,
        organization_id=org.id,
        user_id=user.id,
        action="storefront.customer_registered",
        resource_type="user",
        resource_id=user.id,
        details={"email": user.email},
    )
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserOut.model_validate(user),
        organization=OrganizationOut.model_validate(org),
    )


# --- Cart Validation & Persistence ---
@router.post("/cart/estimate")
def estimate_cart(payload: CartEstimateRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    org = _get_novaretail_org(db)
    return _compute_server_pricing(
        db,
        org_id=org.id,
        items=payload.items,
        delivery_method=payload.delivery_method,
        discount_code=payload.discount_code,
    )


@router.get("/cart")
def get_saved_cart(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rows = (
        db.query(CartItem)
        .filter(
            CartItem.organization_id == current_user.organization_id,
            CartItem.user_id == current_user.id,
        )
        .all()
    )
    lines = [CartLineInput(product_id=r.product_id, variant=r.variant, quantity=r.quantity) for r in rows]
    pricing = _compute_server_pricing(
        db, org_id=current_user.organization_id, items=lines, delivery_method="standard", discount_code=None
    )
    # Attach item_id mapping
    id_map = {(r.product_id, r.variant): r.id for r in rows}
    for item in pricing["items"]:
        item["cart_item_id"] = id_map.get((item["product_id"], item["variant"]))
    return pricing


@router.put("/cart/items")
def upsert_cart_item(
    payload: CartLineInput,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    prod = (
        db.query(CommerceProduct)
        .filter(
            CommerceProduct.id == payload.product_id,
            CommerceProduct.organization_id == current_user.organization_id,
            CommerceProduct.is_active.is_(True),
        )
        .first()
    )
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")
    if prod.stock_qty < payload.quantity:
        raise HTTPException(status_code=400, detail=f"Only {prod.stock_qty} unit(s) available in stock")

    existing = (
        db.query(CartItem)
        .filter(
            CartItem.organization_id == current_user.organization_id,
            CartItem.user_id == current_user.id,
            CartItem.product_id == payload.product_id,
            CartItem.variant == payload.variant,
        )
        .first()
    )
    if existing:
        existing.quantity = payload.quantity
    else:
        db.add(
            CartItem(
                organization_id=current_user.organization_id,
                user_id=current_user.id,
                product_id=payload.product_id,
                variant=payload.variant,
                quantity=payload.quantity,
            )
        )
    db.commit()
    return get_saved_cart(current_user=current_user, db=db)


@router.post("/cart/merge")
def merge_guest_cart(
    payload: CartMergeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    for line in payload.items:
        prod = (
            db.query(CommerceProduct)
            .filter(
                CommerceProduct.id == line.product_id,
                CommerceProduct.organization_id == current_user.organization_id,
                CommerceProduct.is_active.is_(True),
            )
            .first()
        )
        if not prod or prod.stock_qty <= 0:
            continue
        existing = (
            db.query(CartItem)
            .filter(
                CartItem.organization_id == current_user.organization_id,
                CartItem.user_id == current_user.id,
                CartItem.product_id == line.product_id,
                CartItem.variant == line.variant,
            )
            .first()
        )
        qty = min(prod.stock_qty, (existing.quantity if existing else 0) + line.quantity)
        if existing:
            existing.quantity = qty
        else:
            db.add(
                CartItem(
                    organization_id=current_user.organization_id,
                    user_id=current_user.id,
                    product_id=line.product_id,
                    variant=line.variant,
                    quantity=qty,
                )
            )
    db.commit()
    return get_saved_cart(current_user=current_user, db=db)


@router.delete("/cart/items/{cart_item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_cart_item(
    cart_item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    row = (
        db.query(CartItem)
        .filter(
            CartItem.id == cart_item_id,
            CartItem.organization_id == current_user.organization_id,
            CartItem.user_id == current_user.id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Cart item not found")
    db.delete(row)
    db.commit()


# --- Checkout & Sandbox Payment ---
@router.post("/checkout", status_code=status.HTTP_201_CREATED)
def submit_checkout(
    payload: CheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    org_id = current_user.organization_id
    pricing = _compute_server_pricing(
        db,
        org_id=org_id,
        items=payload.items,
        delivery_method=payload.delivery_method,
        discount_code=payload.discount_code,
    )
    if pricing["stock_errors"]:
        raise HTTPException(status_code=400, detail="; ".join(pricing["stock_errors"]))
    if not pricing["items"] or pricing["total"] <= 0:
        raise HTTPException(status_code=400, detail="Cart contains no purchasable items")

    # Sandbox Payment Provider Abstraction (never stores card PAN/CVV)
    if payload.payment.simulate_decline:
        raise HTTPException(
            status_code=402,
            detail="Sandbox payment declined by test simulation flag",
        )

    customer = _ensure_customer_record(db, org_id, current_user)
    now = datetime.now(timezone.utc)
    order_number = f"NR-{secrets.randbelow(800000) + 300000}"
    while db.query(CommerceOrder.id).filter(CommerceOrder.order_number == order_number).first():
        order_number = f"NR-{secrets.randbelow(800000) + 300000}"

    # Decrement inventory safely
    for item in pricing["items"]:
        prod = db.query(CommerceProduct).filter(CommerceProduct.id == item["product_id"]).first()
        if not prod or prod.stock_qty < item["qty"]:
            raise HTTPException(status_code=409, detail=f"Insufficient stock for {item['name']}")
        prod.stock_qty -= item["qty"]

    est_delivery = now + timedelta(days=pricing["estimated_days"])
    order = CommerceOrder(
        organization_id=org_id,
        order_number=order_number,
        customer_id=customer.id,
        order_status="confirmed",
        payment_status="paid",
        shipping_status="not_shipped",
        subtotal_amount=pricing["subtotal"],
        shipping_cost=pricing["shipping_cost"],
        discount_code=pricing["discount_code"],
        discount_amount=pricing["discount_amount"],
        total_amount=pricing["total"],
        delivery_method=payload.delivery_method,
        shipping_address_json=json.dumps(payload.shipping_address.model_dump()),
        estimated_delivery_at=est_delivery,
        items_json=json.dumps(pricing["items"]),
        ordered_at=now,
    )
    db.add(order)
    db.flush()

    tx = PaymentTransaction(
        organization_id=org_id,
        order_id=order.id,
        provider="novaretail_sandbox",
        status="captured",
        amount=pricing["total"],
        currency="USD",
        reference_code=f"SBX-{secrets.token_hex(6).upper()}",
        last4_masked=payload.payment.last4,
        is_sandbox=True,
    )
    db.add(tx)

    customer.lifetime_value = round((customer.lifetime_value or 0.0) + pricing["total"], 2)

    if payload.save_address:
        addr = payload.shipping_address
        db.add(
            CustomerAddress(
                organization_id=org_id,
                user_id=current_user.id,
                label="Checkout Address",
                full_name=addr.full_name,
                phone=addr.phone,
                line1=addr.line1,
                line2=addr.line2,
                city=addr.city,
                state=addr.state,
                postal_code=addr.postal_code,
                country=addr.country,
            )
        )

    # Clear server cart
    db.query(CartItem).filter(
        CartItem.organization_id == org_id, CartItem.user_id == current_user.id
    ).delete()

    db.commit()
    db.refresh(order)
    db.refresh(tx)

    record_audit_log(
        db,
        organization_id=org_id,
        user_id=current_user.id,
        action="storefront.order_placed",
        resource_type="commerce_order",
        resource_id=order.id,
        details={"order_number": order.order_number, "total": order.total_amount, "sandbox": True},
    )

    return {
        "order": _serialize_customer_order(order),
        "payment": {
            "provider": tx.provider,
            "status": tx.status,
            "amount": tx.amount,
            "currency": tx.currency,
            "reference_code": tx.reference_code,
            "last4_masked": tx.last4_masked,
            "is_sandbox": tx.is_sandbox,
        },
    }


def _serialize_customer_order(o: CommerceOrder) -> dict[str, Any]:
    return {
        "id": o.id,
        "order_number": o.order_number,
        "order_status": o.order_status,
        "payment_status": o.payment_status,
        "shipping_status": o.shipping_status,
        "carrier": o.carrier,
        "tracking_number": o.tracking_number,
        "subtotal_amount": o.subtotal_amount if o.subtotal_amount is not None else o.total_amount,
        "shipping_cost": o.shipping_cost,
        "discount_code": o.discount_code,
        "discount_amount": o.discount_amount,
        "total_amount": o.total_amount,
        "delivery_method": o.delivery_method,
        "shipping_address": json.loads(o.shipping_address_json or "{}"),
        "items": json.loads(o.items_json or "[]"),
        "ordered_at": o.ordered_at.isoformat() if o.ordered_at else None,
        "estimated_delivery_at": o.estimated_delivery_at.isoformat()
        if o.estimated_delivery_at
        else None,
    }


# --- Customer Account, Addresses, Wishlist & Orders ---
@router.get("/account/profile")
def get_customer_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cust = _ensure_customer_record(db, current_user.organization_id, current_user)
    return {
        "user": UserOut.model_validate(current_user),
        "customer_code": cust.customer_code,
        "tier": cust.tier,
        "lifetime_value": cust.lifetime_value,
    }


@router.patch("/account/profile")
def update_customer_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    current_user.full_name = payload.full_name.strip()
    cust = _ensure_customer_record(db, current_user.organization_id, current_user)
    cust.full_name = current_user.full_name
    db.commit()
    db.refresh(current_user)
    return {
        "user": UserOut.model_validate(current_user),
        "customer_code": cust.customer_code,
        "tier": cust.tier,
        "lifetime_value": cust.lifetime_value,
    }


@router.get("/account/addresses")
def list_addresses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        db.query(CustomerAddress)
        .filter(
            CustomerAddress.organization_id == current_user.organization_id,
            CustomerAddress.user_id == current_user.id,
        )
        .order_by(CustomerAddress.is_default.desc(), CustomerAddress.created_at.desc())
        .all()
    )
    return [
        {
            "id": a.id,
            "label": a.label,
            "full_name": a.full_name,
            "phone": a.phone,
            "line1": a.line1,
            "line2": a.line2,
            "city": a.city,
            "state": a.state,
            "postal_code": a.postal_code,
            "country": a.country,
            "is_default": a.is_default,
        }
        for a in rows
    ]


@router.post("/account/addresses", status_code=status.HTTP_201_CREATED)
def add_address(
    payload: AddressCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if payload.is_default:
        db.query(CustomerAddress).filter(
            CustomerAddress.organization_id == current_user.organization_id,
            CustomerAddress.user_id == current_user.id,
        ).update({"is_default": False})
    addr = CustomerAddress(
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        **payload.model_dump(),
    )
    db.add(addr)
    db.commit()
    db.refresh(addr)
    return {
        "id": addr.id,
        "label": addr.label,
        "full_name": addr.full_name,
        "phone": addr.phone,
        "line1": addr.line1,
        "line2": addr.line2,
        "city": addr.city,
        "state": addr.state,
        "postal_code": addr.postal_code,
        "country": addr.country,
        "is_default": addr.is_default,
    }


@router.delete("/account/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_address(
    address_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    row = (
        db.query(CustomerAddress)
        .filter(
            CustomerAddress.id == address_id,
            CustomerAddress.organization_id == current_user.organization_id,
            CustomerAddress.user_id == current_user.id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Address not found")
    db.delete(row)
    db.commit()


@router.get("/account/wishlist")
def list_wishlist(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        db.query(WishlistItem, CommerceProduct)
        .join(CommerceProduct, WishlistItem.product_id == CommerceProduct.id)
        .filter(
            WishlistItem.organization_id == current_user.organization_id,
            WishlistItem.user_id == current_user.id,
        )
        .order_by(WishlistItem.created_at.desc())
        .all()
    )
    return [_serialize_product(prod) for _, prod in rows]


@router.post("/account/wishlist/{product_id}", status_code=status.HTTP_201_CREATED)
def add_to_wishlist(
    product_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    prod = (
        db.query(CommerceProduct)
        .filter(
            CommerceProduct.id == product_id,
            CommerceProduct.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")
    existing = (
        db.query(WishlistItem)
        .filter(
            WishlistItem.organization_id == current_user.organization_id,
            WishlistItem.user_id == current_user.id,
            WishlistItem.product_id == product_id,
        )
        .first()
    )
    if not existing:
        db.add(
            WishlistItem(
                organization_id=current_user.organization_id,
                user_id=current_user.id,
                product_id=product_id,
            )
        )
        db.commit()
    return {"status": "saved", "product_id": product_id}


@router.delete("/account/wishlist/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_wishlist(
    product_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    row = (
        db.query(WishlistItem)
        .filter(
            WishlistItem.organization_id == current_user.organization_id,
            WishlistItem.user_id == current_user.id,
            WishlistItem.product_id == product_id,
        )
        .first()
    )
    if row:
        db.delete(row)
        db.commit()


@router.get("/orders")
def list_my_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    cust = _ensure_customer_record(db, current_user.organization_id, current_user)
    rows = (
        db.query(CommerceOrder)
        .filter(
            CommerceOrder.organization_id == current_user.organization_id,
            CommerceOrder.customer_id == cust.id,
        )
        .order_by(CommerceOrder.ordered_at.desc())
        .all()
    )
    return [_serialize_customer_order(o) for o in rows]


@router.get("/orders/{order_number}")
def get_my_order_detail(
    order_number: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cust = _ensure_customer_record(db, current_user.organization_id, current_user)
    order = (
        db.query(CommerceOrder)
        .filter(
            CommerceOrder.organization_id == current_user.organization_id,
            CommerceOrder.customer_id == cust.id,
            CommerceOrder.order_number == order_number.strip().upper(),
        )
        .first()
    )
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return _serialize_customer_order(order)


# --- Customer Support Tickets (Restricted strictly to authenticated customer's own email) ---
def _serialize_customer_ticket(t: SupportTicket) -> dict[str, Any]:
    approved_replies = [
        {
            "id": s.id,
            "response": s.final_response,
            "reviewed_at": s.reviewed_at.isoformat() if s.reviewed_at else None,
        }
        for s in sorted(t.suggestions, key=lambda x: x.created_at, reverse=True)
        if s.decision_status in {"approved", "edited_approved"} and s.final_response
    ]
    return {
        "id": t.id,
        "ticket_number": t.ticket_number,
        "subject": t.subject,
        "description": t.description,
        "category": t.category,
        "priority": t.priority,
        "status": t.status,
        "order_reference": t.order_reference,
        "resolution_notes": t.resolution_notes,
        "approved_responses": approved_replies,
        "created_at": t.created_at.isoformat(),
        "updated_at": t.updated_at.isoformat(),
    }


@router.get("/tickets")
def list_my_support_tickets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        db.query(SupportTicket)
        .filter(
            SupportTicket.organization_id == current_user.organization_id,
            SupportTicket.customer_email.ilike(current_user.email),
        )
        .order_by(SupportTicket.created_at.desc())
        .all()
    )
    return [_serialize_customer_ticket(t) for t in rows]


@router.post("/tickets", status_code=status.HTTP_201_CREATED)
def submit_customer_support_ticket(
    payload: StorefrontSupportTicketRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    ticket = create_ticket(
        db,
        organization_id=current_user.organization_id,
        customer_name=current_user.full_name,
        customer_email=current_user.email,
        subject=payload.subject,
        description=payload.description,
        order_reference=payload.order_reference,
        actor_user_id=current_user.id,
        auto_triage=True,
    )
    return _serialize_customer_ticket(ticket)


# --- AI Shopping Assistant ---
@router.post("/ai/chat")
def storefront_ai_chat(
    payload: StorefrontAIChatRequest,
    current_user: User | None = Depends(_get_optional_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    org = _get_novaretail_org(db)
    return run_storefront_assistant(
        db,
        organization_id=org.id,
        message=payload.message,
        current_user=current_user,
        compare_product_ids=payload.compare_product_ids,
    )
