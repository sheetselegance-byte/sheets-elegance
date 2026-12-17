from datetime import datetime
from typing import Optional
from uuid import UUID
from decimal import Decimal
from pydantic import BaseModel, Field


class InventoryTransactionResponse(BaseModel):
    id: UUID
    variant_id: UUID
    order_id: Optional[UUID] = None
    transaction_type: str
    quantity_change: int
    quantity_before: int
    quantity_after: int
    reason: Optional[str] = None
    changed_by: Optional[UUID] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class InventoryItemResponse(BaseModel):
    variant_id: UUID
    product_id: UUID
    product_name: str
    variant_name: str
    sku: Optional[str] = None
    stock_quantity: int
    low_stock_threshold: int
    is_active: bool


class RestockRequest(BaseModel):
    variant_id: UUID
    quantity: int = Field(..., gt=0)
    reason: Optional[str] = Field(None, max_length=500)


class AdjustStockRequest(BaseModel):
    variant_id: UUID
    quantity_change: int = Field(..., description="Positive or negative adjustment; resulting stock must not be negative")
    reason: Optional[str] = Field(None, max_length=500)
