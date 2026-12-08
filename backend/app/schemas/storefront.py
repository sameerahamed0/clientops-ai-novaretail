"""Pydantic schemas for NovaRetail Customer Storefront APIs."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class StorefrontRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=150)


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)


class AddressCreateRequest(BaseModel):
    label: str = Field(default="Home", max_length=60)
    full_name: str = Field(..., min_length=2, max_length=150)
    phone: str = Field(default="", max_length=40)
    line1: str = Field(..., min_length=3, max_length=255)
    line2: str = Field(default="", max_length=255)
    city: str = Field(..., min_length=2, max_length=100)
    state: str = Field(..., min_length=2, max_length=100)
    postal_code: str = Field(..., min_length=3, max_length=32)
    country: str = Field(default="United States", max_length=80)
    is_default: bool = False


class CartLineInput(BaseModel):
    product_id: str
    variant: str = Field(default="Standard", max_length=120)
    quantity: int = Field(..., ge=1, le=50)


class CartEstimateRequest(BaseModel):
    items: list[CartLineInput] = Field(default_factory=list)
    delivery_method: Literal["standard", "express", "priority"] = "standard"
    discount_code: Optional[str] = Field(default=None, max_length=40)


class CartMergeRequest(BaseModel):
    items: list[CartLineInput] = Field(default_factory=list)


class CheckoutShippingAddress(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    phone: str = Field(default="", max_length=40)
    line1: str = Field(..., min_length=3, max_length=255)
    line2: str = Field(default="", max_length=255)
    city: str = Field(..., min_length=2, max_length=100)
    state: str = Field(..., min_length=2, max_length=100)
    postal_code: str = Field(..., min_length=3, max_length=32)
    country: str = Field(default="United States", max_length=80)


class CheckoutPaymentInput(BaseModel):
    payment_mode: Literal["sandbox_card"] = "sandbox_card"
    cardholder_name: str = Field(..., min_length=2, max_length=120)
    # Only masked last-4 metadata is read; full PAN/CVV are never persisted
    last4: str = Field(..., min_length=4, max_length=4, pattern=r"^\d{4}$")
    simulate_decline: bool = False


class CheckoutRequest(BaseModel):
    items: list[CartLineInput] = Field(..., min_length=1)
    shipping_address: CheckoutShippingAddress
    delivery_method: Literal["standard", "express", "priority"] = "standard"
    discount_code: Optional[str] = Field(default=None, max_length=40)
    payment: CheckoutPaymentInput
    save_address: bool = False


class NewsletterRequest(BaseModel):
    email: EmailStr


class StorefrontSupportTicketRequest(BaseModel):
    subject: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=5, max_length=4000)
    order_reference: Optional[str] = Field(default=None, max_length=64)


class StorefrontAIChatRequest(BaseModel):
    message: str = Field(..., min_length=2, max_length=1500)
    compare_product_ids: list[str] = Field(default_factory=list, max_length=4)


class ProductOut(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    price: float
    original_price: Optional[float] = None
    discount_percent: Optional[int] = None
    stock_qty: int
    is_active: bool
    description: str
    image_url: str
    gallery: list[str]
    specs: dict[str, Any]
    variants: list[str]
    rating: Optional[float] = None
    review_count: int = 0
    is_featured: bool = False
    is_new_arrival: bool = False
    created_at: Optional[datetime] = None
