from __future__ import annotations

from datetime import datetime
from typing import Optional, List
from uuid import UUID
from decimal import Decimal
from pydantic import BaseModel, Field, EmailStr, field_validator


class CheckoutItem(BaseModel):
    product_id: UUID
    variant_id: Optional[UUID] = None
    quantity: int = Field(..., gt=0, le=100)


class CheckoutRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    phone: str = Field(..., min_length=5, max_length=40)
    email: Optional[EmailStr] = None
    delivery_address: str = Field(..., min_length=5, max_length=2000)
    area: Optional[str] = Field(None, max_length=120)
    city: str = Field(..., min_length=2, max_length=120)
    province: Optional[str] = Field(None, max_length=120)
    postal_code: Optional[str] = Field(None, max_length=30)
    customer_note: Optional[str] = Field(None, max_length=2000)
    payment_method: str = Field("cod", pattern="^(cod|bank_transfer|other)$")
    items: List[CheckoutItem] = Field(..., min_length=1)

    @field_validator("full_name", "delivery_address", "area", "city", "province", "postal_code", "customer_note", "phone")
    @classmethod
    def clean(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = " ".join(v.split()) if isinstance(v, str) else v
        v = v.strip() if isinstance(v, str) else v
        return v or None


class OrderItemResponse(BaseModel):
    id: UUID
    product_id: Optional[UUID] = None
    variant_id: Optional[UUID] = None
    product_name: str
    variant_name: str
    sku: Optional[str] = None
    unit_price: Decimal
    quantity: int
    line_total: Decimal
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderStatusHistoryResponse(BaseModel):
    id: UUID
    order_id: UUID
    old_status: Optional[str] = None
    new_status: str
    note: Optional[str] = None
    changed_by: Optional[UUID] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderResponse(BaseModel):
    id: UUID
    order_number: str
    customer_id: Optional[UUID] = None
    customer_name: str
    customer_phone: str
    customer_email: Optional[str] = None
    delivery_address: str
    area: Optional[str] = None
    city: str
    province: Optional[str] = None
    postal_code: Optional[str] = None
    customer_note: Optional[str] = None
    subtotal: Decimal
    discount_amount: Decimal
    shipping_amount: Decimal
    total_amount: Decimal
    payment_method: str
    payment_status: str
    order_status: str
    courier_name: Optional[str] = None
    tracking_number: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemResponse] = Field(default_factory=list)
    status_history: list[OrderStatusHistoryResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class OrderListResponse(BaseModel):
    id: UUID
    order_number: str
    customer_name: str
    customer_phone: str
    city: str
    total_amount: Decimal
    payment_status: str
    order_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderStatusUpdate(BaseModel):
    order_status: str = Field(..., pattern="^(pending|confirmed|processing|shipped|delivered|cancelled)$")
    note: Optional[str] = Field(None, max_length=1000)


class PaymentStatusUpdate(BaseModel):
    payment_status: str = Field(..., pattern="^(pending|paid|failed|refunded)$")
    note: Optional[str] = Field(None, max_length=1000)


class ShippingUpdate(BaseModel):
    courier_name: Optional[str] = Field(None, max_length=120)
    tracking_number: Optional[str] = Field(None, max_length=120)
    note: Optional[str] = Field(None, max_length=1000)
