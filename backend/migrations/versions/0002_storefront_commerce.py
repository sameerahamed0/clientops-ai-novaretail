"""Storefront commerce extensions: product metadata, order pricing/delivery, cart, wishlist, addresses, payments.

Revision ID: 0002_storefront_commerce
Revises: 0001_initial_schema
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa

from app.core.database import Base
import app.models  # noqa: F401

revision: str = "0002_storefront_commerce"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if context.is_offline_mode():
        # Offline SQL generation: 0001 Base.metadata.create_all already emits full current DDL;
        # emit idempotent Postgres ADD COLUMN IF NOT EXISTS statements for upgrades from older 0001 snapshots.
        op.execute(sa.text("ALTER TABLE commerce_products ADD COLUMN IF NOT EXISTS original_price DOUBLE PRECISION"))
        op.execute(sa.text("ALTER TABLE commerce_orders ADD COLUMN IF NOT EXISTS subtotal_amount DOUBLE PRECISION"))
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # Add new columns to existing commerce_products if missing
    prod_cols = {c["name"] for c in inspector.get_columns("commerce_products")}
    new_prod_cols = [
        ("original_price", sa.Column("original_price", sa.Float(), nullable=True)),
        ("description", sa.Column("description", sa.Text(), nullable=False, server_default="")),
        ("image_url", sa.Column("image_url", sa.String(500), nullable=False, server_default="")),
        ("gallery_json", sa.Column("gallery_json", sa.Text(), nullable=False, server_default="[]")),
        ("specs_json", sa.Column("specs_json", sa.Text(), nullable=False, server_default="{}")),
        ("variants_json", sa.Column("variants_json", sa.Text(), nullable=False, server_default="[]")),
        ("rating", sa.Column("rating", sa.Float(), nullable=True)),
        ("review_count", sa.Column("review_count", sa.Integer(), nullable=False, server_default="0")),
        ("is_featured", sa.Column("is_featured", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("is_new_arrival", sa.Column("is_new_arrival", sa.Boolean(), nullable=False, server_default=sa.false())),
        ("created_at", sa.Column("created_at", sa.DateTime(timezone=True), nullable=True)),
    ]
    for name, col in new_prod_cols:
        if name not in prod_cols:
            op.add_column("commerce_products", col)

    order_cols = {c["name"] for c in inspector.get_columns("commerce_orders")}
    new_order_cols = [
        ("subtotal_amount", sa.Column("subtotal_amount", sa.Float(), nullable=True)),
        ("shipping_cost", sa.Column("shipping_cost", sa.Float(), nullable=False, server_default="0.0")),
        ("discount_code", sa.Column("discount_code", sa.String(40), nullable=True)),
        ("discount_amount", sa.Column("discount_amount", sa.Float(), nullable=False, server_default="0.0")),
        ("delivery_method", sa.Column("delivery_method", sa.String(40), nullable=False, server_default="standard")),
        ("shipping_address_json", sa.Column("shipping_address_json", sa.Text(), nullable=False, server_default="{}")),
        ("estimated_delivery_at", sa.Column("estimated_delivery_at", sa.DateTime(timezone=True), nullable=True)),
    ]
    for name, col in new_order_cols:
        if name not in order_cols:
            op.add_column("commerce_orders", col)

    # Create any newly added tables safely
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    for tbl in ("payment_transactions", "newsletter_subscribers", "cart_items", "wishlist_items", "customer_addresses"):
        op.drop_table(tbl)
