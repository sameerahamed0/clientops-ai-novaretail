"""Idempotent demo data seeder for NovaRetail and secondary tenant Acme Logistics."""

import json
import os
import random
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import Base, get_engine, get_session_factory
from app.ingestion.pipeline import process_document
from app.models.auth import Organization, User, UserRole
from app.models.knowledge import Document
from app.models.operations import (
    CommerceCustomer,
    CommerceOrder,
    CommerceProduct,
    IntegrationConnector,
    WebhookSubscription,
)
from app.models.storefront import CustomerAddress
from app.models.tickets import (
    SuggestionDecision,
    SupportTicket,
    TicketAISuggestion,
    TicketCategory,
    TicketPriority,
    TicketStatus,
)
from app.monitoring.telemetry import record_audit_log
from app.security.passwords import hash_password

FIRST_NAMES = [
    "Elena", "Marcus", "Priya", "Daniel", "Sofia", "Liam", "Hannah", "Noah",
    "Maya", "Lucas", "Aria", "Ethan", "Chloe", "Oliver", "Zara", "Caleb",
]
LAST_NAMES = [
    "Vance", "Chen", "Patel", "Brooks", "Garcia", "Kim", "OConnor", "Bennett",
    "Singh", "Rivera", "Foster", "Hayes", "Nakamura", "Morales", "Turner", "Shah",
]

# 18 base items x 2 variants = 36 products across all 6 storefront categories
PRODUCT_CATALOG = [
    (
        "AudioGear Pro Wireless Headphones",
        "Electronics",
        199.99,
        249.00,
        "/images/prod-electronics.jpg",
        "Flagship spatial-audio wireless headphones with adaptive hybrid ANC, 42-hour battery life, and machined aluminum earcups.",
        {"Battery": "42 hours (ANC on)", "Bluetooth": "5.4 Multipoint", "Drivers": "40mm Beryllium", "Weight": "255g"},
        ["Obsidian Black", "Lunar Silver", "Electric Violet"],
        4.8,
        142,
    ),
    (
        "AudioGear Studio Earbuds",
        "Electronics",
        119.50,
        149.00,
        "/images/prod-electronics.jpg",
        "Pocket-sized acoustic earbuds featuring lossless USB-C charging case, IPX5 sweat resistance, and studio-tuned clarity.",
        {"Battery": "8h + 24h Case", "Rating": "IPX5", "ANC": "42dB Hybrid", "Weight": "4.8g per bud"},
        ["Matte Onyx", "Frost White"],
        4.7,
        98,
    ),
    (
        "VoltMax 65W GaN Charger",
        "Electronics",
        45.00,
        None,
        "/images/prod-electronics.jpg",
        "Ultra-compact Gallium Nitride dual USB-C fast charger engineered for laptops, tablets, and flagship phones.",
        {"Output": "65W PD 3.1", "Ports": "2x USB-C + 1x USB-A", "Safety": "ThermalGuard", "Weight": "112g"},
        ["Graphite", "Arctic White"],
        4.6,
        74,
    ),
    (
        "ChronoFit Pulse Smartwatch",
        "Watches & Accessories",
        229.00,
        279.00,
        "/images/prod-watch.jpg",
        "Sapphire-crystal fitness and health smartwatch with dual-band GPS, continuous HRV tracking, and 10-day battery.",
        {"Display": "1.43\" AMOLED Sapphire", "Water Rating": "5 ATM", "Battery": "10 Days", "Sensors": "HRV, SpO2, Dual-GPS"},
        ["Titanium Slate", "Midnight Carbon", "Champagne Gold"],
        4.9,
        215,
    ),
    (
        "ChronoFit Sport Band Pack",
        "Watches & Accessories",
        34.99,
        None,
        "/images/prod-watch.jpg",
        "Breathable fluoroelastomer and woven nylon strap trio built for ChronoFit 42mm & 46mm cases.",
        {"Material": "Fluoroelastomer + Nylon", "Width": "22mm Quick-Release", "Clasp": "Anodized Steel"},
        ["Slate / Cobalt / Sand", "Black / Olive / Crimson"],
        4.5,
        61,
    ),
    (
        "Veloce Minimalist Leather Tote",
        "Watches & Accessories",
        165.00,
        195.00,
        "/images/prod-fashion.jpg",
        "Full-grain vegetable-tanned leather everyday carryall with padded 16-inch laptop sleeve and magnetic closure.",
        {"Material": "Full-Grain Italian Leather", "Capacity": "18L", "Laptop Fit": "Up to 16\""},
        ["Espresso", "Warm Taupe", "Noir"],
        4.8,
        53,
    ),
    (
        "Aether Cashmere Knit Trench",
        "Fashion",
        285.00,
        340.00,
        "/images/prod-fashion.jpg",
        "Architectural tailored silhouette spun from ethically sourced merino-cashmere blend with concealed storm placket.",
        {"Fabric": "80% Merino Wool, 20% Cashmere", "Fit": "Relaxed Tailored", "Care": "Dry Clean"},
        ["Sandstone / S", "Sandstone / M", "Charcoal / L"],
        4.9,
        87,
    ),
    (
        "Solstice Technical Overshirt",
        "Fashion",
        128.00,
        None,
        "/images/prod-fashion.jpg",
        "Water-repellent Japanese twill overshirt engineered for seamless transition from studio commute to evening.",
        {"Fabric": "Recycled Technical Twill", "Finish": "PFC-Free DWR", "Pockets": "4 Concealed"},
        ["Deep Navy / M", "Sage / L", "Obsidian / M"],
        4.7,
        49,
    ),
    (
        "Lumen Silk-Modal Lounge Set",
        "Fashion",
        142.00,
        168.00,
        "/images/prod-fashion.jpg",
        "Fluid drape two-piece lounge ensemble crafted from breathable mulberry silk and Austrian modal.",
        {"Fabric": "30% Mulberry Silk, 70% Modal", "Finish": "Stone-Washed", "Origin": "Portugal"},
        ["Pearl Ivory / S", "Dusk Violet / M"],
        4.8,
        66,
    ),
    (
        "AuraSmart Wi-Fi Thermostat",
        "Home & Living",
        149.00,
        179.00,
        "/images/prod-home.jpg",
        "Frosted-glass smart climate controller with occupancy sensing, adaptive energy scheduling, and Matter support.",
        {"Connectivity": "Wi-Fi 6 + Matter", "Display": "2.8\" Glass OLED", "Compatibility": "95% HVAC Systems"},
        ["Frosted Glass", "Smoked Obsidian"],
        4.7,
        118,
    ),
    (
        "NovaBrew Thermal Espresso Maker",
        "Home & Living",
        249.00,
        299.00,
        "/images/prod-home.jpg",
        "15-bar PID-controlled stainless espresso station with micro-foam steam wand and rapid 25-second thermoblock.",
        {"Pressure": "15-Bar Italian Pump", "PID Control": "±1°C Stability", "Reservoir": "1.8L Removable"},
        ["Brushed Steel", "Matte Black"],
        4.9,
        164,
    ),
    (
        "AeroPure HEPA Air Purifier",
        "Home & Living",
        189.00,
        None,
        "/images/prod-home.jpg",
        "Whisper-quiet H13 True HEPA purifier capturing 99.97% of airborne particulates across rooms up to 520 sq ft.",
        {"Coverage": "520 sq ft", "Noise": "21 dB Sleep Mode", "Filter": "H13 HEPA + Carbon"},
        ["Alabaster White", "Slate Mist"],
        4.8,
        104,
    ),
    (
        "LumiDesk Architectural Lamp",
        "Home & Living",
        88.00,
        None,
        "/images/prod-home.jpg",
        "Touch-dimmable CRI-97 desk luminaire with circadian warmth tuning and wireless Qi2 charging base.",
        {"CRI": "97+ Full Spectrum", "Color Temp": "2700K–6000K", "Charging": "15W Qi2 Base"},
        ["Anodized Silver", "Matte Graphite"],
        4.6,
        58,
    ),
    (
        "VelvetDew Hyaluronic Serum",
        "Beauty & Personal Care",
        64.00,
        78.00,
        "/images/prod-beauty.jpg",
        "Triple-weight hyaluronic acid and niacinamide barrier elixir housed in recyclable UV-protected frosted glass.",
        {"Volume": "50ml / 1.7 fl oz", "Key Actives": "2% Multi-Weight HA, 5% Niacinamide", "Formula": "Fragrance-Free"},
        ["50ml Full Size", "30ml Travel"],
        4.9,
        190,
    ),
    (
        "Botanica LED Gua Sha Sculptor",
        "Beauty & Personal Care",
        92.00,
        None,
        "/images/prod-beauty.jpg",
        "Warm-therapy microcurrent and red-light facial contouring tool crafted from medical-grade stainless alloy.",
        {"Modes": "Red LED + 42°C Warmth + Microcurrent", "Battery": "USB-C 14 Days", "Waterproof": "IPX6"},
        ["Rose Quartz Alloy", "Champagne Steel"],
        4.7,
        83,
    ),
    (
        "SereneMist Botanical Cleanser",
        "Beauty & Personal Care",
        38.00,
        None,
        "/images/prod-beauty.jpg",
        "pH-balanced amino-acid gel cleanser infused with white tea and squalane for calm, hydrated skin.",
        {"Volume": "150ml", "pH": "5.2 Balanced", "Cruelty Free": "Leaping Bunny Certified"},
        ["150ml Bottle"],
        4.6,
        47,
    ),
    (
        "TrailBlaze Carbon Daypack 25L",
        "Sports & Outdoors",
        134.00,
        159.00,
        "/images/prod-outdoors.jpg",
        "Weatherproof ripstop alpine commuter pack with breathable air-mesh backpanel and waterproof zip compartments.",
        {"Volume": "25L", "Shell": "420D Carbonate Ripstop", "Weight": "890g"},
        ["Alpine Slate", "Glacier Blue"],
        4.8,
        112,
    ),
    (
        "TrailBlaze Insulated Flask 32oz",
        "Sports & Outdoors",
        36.00,
        None,
        "/images/prod-outdoors.jpg",
        "Double-wall vacuum-sealed 18/8 steel bottle keeping beverages icy for 36 hours or piping hot for 14 hours.",
        {"Capacity": "32 oz / 946ml", "Steel": "18/8 Pro-Grade", "Lid": "Leakproof Chug Cap"},
        ["Matte Cobalt", "Summit White", "Obsidian"],
        4.9,
        205,
    ),
]


def seed_all() -> dict[str, int]:
    """Create tables if needed and populate NovaRetail demo dataset idempotently."""
    settings = get_settings()
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    SessionLocal = get_session_factory()
    rng = random.Random(202601)

    with SessionLocal() as db:
        nova = db.query(Organization).filter(Organization.slug == "novaretail").first()
        if not nova:
            nova = Organization(
                name="NovaRetail",
                slug="novaretail",
                industry="E-Commerce & Consumer Goods",
                plan_tier="enterprise",
            )
            db.add(nova)
            db.flush()

        acme = db.query(Organization).filter(Organization.slug == "acme-logistics").first()
        if not acme:
            acme = Organization(
                name="Acme Logistics",
                slug="acme-logistics",
                industry="Supply Chain",
                plan_tier="growth",
            )
            db.add(acme)
            db.flush()

        demo_users = [
            ("superadmin@clientops.ai", "ClientOps!2026", "Jordan Mercer", UserRole.SUPER_ADMIN.value, nova.id),
            ("admin@novaretail.example", "NovaAdmin!2026", "Maya Lin", UserRole.ORG_ADMIN.value, nova.id),
            ("manager@novaretail.example", "NovaManager!2026", "Devon Brooks", UserRole.MANAGER.value, nova.id),
            ("agent@novaretail.example", "NovaAgent!2026", "Alex Rivera", UserRole.SUPPORT_AGENT.value, nova.id),
            ("viewer@novaretail.example", "NovaViewer!2026", "Samira Patel", UserRole.VIEWER.value, nova.id),
            ("elena.vance.0@customer.example", "NovaCustomer!2026", "Elena Vance", UserRole.CUSTOMER.value, nova.id),
            ("admin@acme.example", "AcmeAdmin!2026", "Taylor Vance", UserRole.ORG_ADMIN.value, acme.id),
        ]
        admin_user = None
        agent_user = None
        manager_user = None
        customer_user = None
        for email, pwd, name, role, org_id in demo_users:
            u = db.query(User).filter(User.email == email).first()
            if not u:
                u = User(
                    organization_id=org_id,
                    email=email,
                    full_name=name,
                    hashed_password=hash_password(pwd),
                    role=role,
                )
                db.add(u)
                db.flush()
            if email == "admin@novaretail.example":
                admin_user = u
            elif email == "agent@novaretail.example":
                agent_user = u
            elif email == "manager@novaretail.example":
                manager_user = u
            elif email == "elena.vance.0@customer.example":
                customer_user = u

        # Products (36 items across all 6 storefront categories)
        existing_prods = db.query(CommerceProduct).filter(CommerceProduct.organization_id == nova.id).count()
        products: list[CommerceProduct] = []
        now = datetime.now(timezone.utc)
        if existing_prods == 0:
            for idx in range(36):
                base = PRODUCT_CATALOG[idx % len(PRODUCT_CATALOG)]
                base_name, cat, base_price, orig_price, img, desc, specs, variants, rating, rev_cnt = base
                is_second_edition = idx >= len(PRODUCT_CATALOG)
                sku = f"NR-SKU-{1000 + idx}"
                price = round(base_price + (15.0 if is_second_edition else 0.0), 2)
                orig = round(orig_price + (15.0 if is_second_edition else 0.0), 2) if orig_price else None
                p = CommerceProduct(
                    organization_id=nova.id,
                    sku=sku,
                    name=f"{base_name} (Studio Edition)" if is_second_edition else base_name,
                    category=cat,
                    price=price,
                    original_price=orig,
                    stock_qty=rng.randint(8, 180),
                    description=desc,
                    image_url=img,
                    gallery_json=json.dumps([img]),
                    specs_json=json.dumps(specs),
                    variants_json=json.dumps(variants),
                    rating=rating,
                    review_count=rev_cnt,
                    is_featured=idx < 8,
                    is_new_arrival=idx % 3 == 0,
                    created_at=now - timedelta(days=idx),
                )
                db.add(p)
                products.append(p)
            db.flush()
        else:
            products = db.query(CommerceProduct).filter(CommerceProduct.organization_id == nova.id).all()

        # Customers (>= 50)
        existing_custs = db.query(CommerceCustomer).filter(CommerceCustomer.organization_id == nova.id).count()
        customers: list[CommerceCustomer] = []
        if existing_custs == 0:
            tiers = ["standard", "standard", "silver_vip", "gold_vip"]
            for i in range(60):
                fn = FIRST_NAMES[i % len(FIRST_NAMES)]
                ln = LAST_NAMES[(i * 3) % len(LAST_NAMES)]
                c = CommerceCustomer(
                    organization_id=nova.id,
                    customer_code=f"CUST-{5000 + i}",
                    full_name=f"{fn} {ln}",
                    email=f"{fn.lower()}.{ln.lower()}.{i}@customer.example",
                    tier=tiers[i % len(tiers)],
                    lifetime_value=round(rng.uniform(75.0, 2400.0), 2),
                )
                db.add(c)
                customers.append(c)
            db.flush()
        else:
            customers = db.query(CommerceCustomer).filter(CommerceCustomer.organization_id == nova.id).all()

        if customer_user and db.query(CustomerAddress).filter(CustomerAddress.user_id == customer_user.id).count() == 0:
            db.add(
                CustomerAddress(
                    organization_id=nova.id,
                    user_id=customer_user.id,
                    label="Home",
                    full_name="Elena Vance",
                    phone="+1-555-0142",
                    line1="480 Mercer Street, Apt 7B",
                    city="Seattle",
                    state="WA",
                    postal_code="98109",
                    country="United States",
                    is_default=True,
                )
            )

        # Orders (>= 100)
        existing_orders = db.query(CommerceOrder).filter(CommerceOrder.organization_id == nova.id).count()
        orders: list[CommerceOrder] = []
        if existing_orders == 0:
            order_states = [
                ("processing", "paid", "not_shipped", None, None, "express", 18.99),
                ("pending", "authorized", "not_shipped", None, None, "standard", 0.0),
                ("shipped", "paid", "in_transit", "UPS", "1Z999AA101", "express", 18.99),
                ("delivered", "paid", "delivered", "FedEx", "794644790", "standard", 0.0),
                ("delivered", "paid", "delivered", "USPS", "940011189", "standard", 0.0),
            ]
            for i in range(120):
                cust = customers[i % len(customers)]
                prod = products[i % len(products)]
                o_stat, p_stat, s_stat, carrier, track_prefix, deliv, ship_cost = (
                    order_states[0] if i == 0 else order_states[i % len(order_states)]
                )
                order_num = f"NR-{202601 + i}"
                qty = rng.randint(1, 3)
                sub = round(prod.price * qty, 2)
                ordered_dt = now - timedelta(days=rng.randint(0, 25), hours=rng.randint(0, 23))
                est_dt = ordered_dt + timedelta(days=2 if deliv == "express" else 5)
                o = CommerceOrder(
                    organization_id=nova.id,
                    order_number=order_num,
                    customer_id=cust.id,
                    order_status=o_stat,
                    payment_status=p_stat,
                    shipping_status=s_stat,
                    carrier=carrier,
                    tracking_number=f"{track_prefix}{1000 + i}" if track_prefix else None,
                    subtotal_amount=sub,
                    shipping_cost=ship_cost,
                    total_amount=round(sub + ship_cost, 2),
                    delivery_method=deliv,
                    shipping_address_json=json.dumps(
                        {
                            "full_name": cust.full_name,
                            "line1": "480 Mercer Street",
                            "city": "Seattle",
                            "state": "WA",
                            "postal_code": "98109",
                            "country": "United States",
                        }
                    ),
                    estimated_delivery_at=est_dt,
                    items_json=json.dumps(
                        [
                            {
                                "product_id": prod.id,
                                "sku": prod.sku,
                                "name": prod.name,
                                "variant": "Standard",
                                "qty": qty,
                                "price": prod.price,
                                "image_url": prod.image_url,
                            }
                        ]
                    ),
                    ordered_at=ordered_dt,
                )
                db.add(o)
                orders.append(o)
            db.flush()
        else:
            orders = db.query(CommerceOrder).filter(CommerceOrder.organization_id == nova.id).all()

        # Documents (Policies & KB)
        existing_docs = db.query(Document).filter(Document.organization_id == nova.id).count()
        if existing_docs == 0:
            sample_files = sorted((ROOT_DIR / "data" / "sample").rglob("*.md"))
            upload_org_dir = Path(settings.upload_dir) / nova.id
            upload_org_dir.mkdir(parents=True, exist_ok=True)
            for idx, src_path in enumerate(sample_files):
                dest_path = upload_org_dir / f"seed_{idx}_{src_path.name}"
                shutil.copy2(src_path, dest_path)
                cat = "Policies" if "policies" in str(src_path).lower() else "Knowledge Base"
                doc = Document(
                    organization_id=nova.id,
                    uploaded_by=admin_user.id if admin_user else None,
                    filename=dest_path.name,
                    original_filename=src_path.name,
                    content_type="text/markdown",
                    file_size_bytes=os.path.getsize(dest_path),
                    storage_path=str(dest_path),
                    category=cat,
                )
                db.add(doc)
                db.commit()
                db.refresh(doc)
                process_document(db, doc.id)

        # Support Tickets (>= 50)
        existing_tickets = db.query(SupportTicket).filter(SupportTicket.organization_id == nova.id).count()
        if existing_tickets == 0:
            templates = [
                (
                    "Cancel unshipped order and request refund",
                    "I placed this order yesterday and it has not shipped yet. Please cancel it and issue a full refund.",
                    TicketCategory.REFUNDS.value,
                    TicketPriority.HIGH.value,
                    "frustrated",
                ),
                (
                    "Express shipping tracking delayed",
                    "My Express Two-Day order shows label created 3 days ago with no carrier scan.",
                    TicketCategory.SHIPPING.value,
                    TicketPriority.HIGH.value,
                    "frustrated",
                ),
                (
                    "Duplicate charge on my Visa card",
                    "I noticed two identical charges on my statement for my recent checkout. Urgent check needed.",
                    TicketCategory.PAYMENTS.value,
                    TicketPriority.URGENT.value,
                    "angry",
                ),
                (
                    "Missing item in split shipment",
                    "Only 1 of 2 items arrived in the box today. Can you check if the second item has another tracking number?",
                    TicketCategory.ORDER_ISSUES.value,
                    TicketPriority.MEDIUM.value,
                    "neutral",
                ),
                (
                    "AudioGear Pro warranty coverage question",
                    "Does the 1-year hardware warranty cover battery degradation on AudioGear Pro headphones?",
                    TicketCategory.PRODUCT_INFO.value,
                    TicketPriority.LOW.value,
                    "positive",
                ),
                (
                    "Checkout page returning HTTP 500 error",
                    "When I click pay on mobile Safari I get an unexpected 500 server error.",
                    TicketCategory.TECHNICAL_ISSUES.value,
                    TicketPriority.HIGH.value,
                    "frustrated",
                ),
                (
                    "How do I qualify for Gold VIP free express shipping?",
                    "I spent $1,450 this year and wanted to check when Gold VIP tier activates.",
                    TicketCategory.GENERAL_QUERIES.value,
                    TicketPriority.LOW.value,
                    "positive",
                ),
            ]
            statuses = [
                TicketStatus.RESOLVED.value,
                TicketStatus.RESOLVED.value,
                TicketStatus.PENDING_APPROVAL.value,
                TicketStatus.OPEN.value,
                TicketStatus.IN_PROGRESS.value,
            ]
            for i in range(55):
                tpl = templates[i % len(templates)]
                cust = customers[i % len(customers)]
                ord_obj = orders[i % len(orders)]
                created_dt = now - timedelta(days=rng.randint(0, 14), hours=rng.randint(0, 20))
                st = TicketStatus.PENDING_APPROVAL.value if i < 6 else statuses[i % len(statuses)]
                resolved_dt = (
                    created_dt + timedelta(hours=rng.uniform(1.2, 18.0))
                    if st == TicketStatus.RESOLVED.value
                    else None
                )
                t = SupportTicket(
                    ticket_number=f"NR-{1001 + i}",
                    organization_id=nova.id,
                    customer_name=cust.full_name,
                    customer_email=cust.email,
                    subject=f"{tpl[0]} ({ord_obj.order_number})",
                    description=f"{tpl[1]} Order reference: {ord_obj.order_number}.",
                    category=tpl[2],
                    priority=tpl[3],
                    status=st,
                    assigned_agent_id=agent_user.id if agent_user and i % 2 == 0 else None,
                    order_reference=ord_obj.order_number,
                    sentiment=tpl[4],
                    resolution_notes="Resolved following policy verification." if resolved_dt else None,
                    created_at=created_dt,
                    updated_at=resolved_dt or created_dt,
                    resolved_at=resolved_dt,
                )
                db.add(t)
                db.flush()

                if st == TicketStatus.RESOLVED.value:
                    dec = SuggestionDecision.EDITED_APPROVED.value if i % 4 == 0 else SuggestionDecision.APPROVED.value
                elif st == TicketStatus.IN_PROGRESS.value and i % 3 == 0:
                    dec = SuggestionDecision.REJECTED.value
                else:
                    dec = SuggestionDecision.PENDING.value

                sug = TicketAISuggestion(
                    ticket_id=t.id,
                    organization_id=nova.id,
                    predicted_category=tpl[2],
                    predicted_priority=tpl[3],
                    sentiment=tpl[4],
                    entities_json=json.dumps({"order_numbers": [ord_obj.order_number], "customer_email": cust.email}),
                    recommended_actions_json=json.dumps([f"Verify {ord_obj.order_number} and apply {tpl[2]} policy"]),
                    evidence_summary=f"Matched {tpl[2]} policy and verified order {ord_obj.order_number}.",
                    citations_json=json.dumps([]),
                    draft_response=f"Hi {cust.full_name.split()[0]}, thank you for contacting NovaRetail regarding {ord_obj.order_number}. We are reviewing your {tpl[2].lower()} request.",
                    final_response=(
                        f"Hi {cust.full_name.split()[0]}, we verified order {ord_obj.order_number} and completed your {tpl[2].lower()} request."
                        if dec in {SuggestionDecision.APPROVED.value, SuggestionDecision.EDITED_APPROVED.value}
                        else None
                    ),
                    decision_status=dec,
                    reviewed_by=(manager_user.id if manager_user else None) if dec != SuggestionDecision.PENDING.value else None,
                    reviewed_at=resolved_dt if dec != SuggestionDecision.PENDING.value else None,
                    rejection_reason="Agent requested manual warehouse check first." if dec == SuggestionDecision.REJECTED.value else None,
                    provider_mode="demo",
                    model_name="clientops-demo-triage-v1",
                    created_at=created_dt,
                )
                db.add(sug)

        if db.query(IntegrationConnector).filter(IntegrationConnector.organization_id == nova.id).count() == 0:
            db.add_all(
                [
                    IntegrationConnector(
                        organization_id=nova.id,
                        name="NovaRetail Demo Commerce Adapter",
                        connector_type="ecommerce",
                        adapter_key="novaretail_demo",
                        base_url="internal://novaretail-demo-commerce",
                        auth_type="none",
                        is_enabled=True,
                        is_demo_adapter=True,
                        last_status="healthy",
                        last_health_check_at=now,
                    ),
                    IntegrationConnector(
                        organization_id=nova.id,
                        name="NovaRetail Inbound Webhooks",
                        connector_type="webhook",
                        adapter_key="hmac_webhook_v1",
                        base_url="/api/v1/integrations/webhooks/incoming",
                        auth_type="api_key_header",
                        is_enabled=True,
                        is_demo_adapter=False,
                        last_status="healthy",
                        last_health_check_at=now,
                    ),
                ]
            )
        if db.query(WebhookSubscription).filter(WebhookSubscription.organization_id == nova.id).count() == 0:
            db.add(
                WebhookSubscription(
                    organization_id=nova.id,
                    name="NovaRetail Order & Ticket Events",
                    endpoint_url="https://hooks.novaretail.example/clientops",
                    event_types_json=json.dumps(["order.updated", "ticket.created", "refund.requested"]),
                    signing_secret=settings.webhook_default_secret,
                    is_active=True,
                )
            )

        db.commit()
        record_audit_log(
            db,
            organization_id=nova.id,
            user_id=admin_user.id if admin_user else None,
            action="system.demo_seeded",
            resource_type="organization",
            resource_id=nova.id,
            details={"customers": 60, "products": 36, "orders": 120, "tickets": 55},
        )

        return {
            "customers": db.query(CommerceCustomer).filter(CommerceCustomer.organization_id == nova.id).count(),
            "products": db.query(CommerceProduct).filter(CommerceProduct.organization_id == nova.id).count(),
            "orders": db.query(CommerceOrder).filter(CommerceOrder.organization_id == nova.id).count(),
            "tickets": db.query(SupportTicket).filter(SupportTicket.organization_id == nova.id).count(),
            "documents": db.query(Document).filter(Document.organization_id == nova.id).count(),
        }


if __name__ == "__main__":
    summary = seed_all()
    print(f"NovaRetail demo seeding complete: {summary}")
