from datetime import datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID
from pydantic import BaseModel


class DashboardSummaryResponse(BaseModel):
    total_orders: int
    total_revenue: Decimal
    pending_orders: int
    delivered_orders: int
    total_products: int
    total_customers: int
    low_stock_count: int


class RecentOrderItem(BaseModel):
    id: UUID
    order_number: str
    customer_name: str
    total_amount: Decimal
    order_status: str
    payment_status: str
    created_at: datetime


class TopProductItem(BaseModel):
    product_id: Optional[UUID] = None
    product_name: str
    total_quantity: int
    total_revenue: Decimal


class LowStockItem(BaseModel):
    variant_id: UUID
    product_id: UUID
    product_name: str
    variant_name: str
    sku: Optional[str] = None
    stock_quantity: int
    low_stock_threshold: int
