from typing import Optional
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dependencies.auth import get_current_admin
from dependencies.db import get_db
from schemas.common import PaginatedResponse, PaginationMeta
from schemas.order import OrderResponse, OrderListResponse, OrderStatusUpdate, PaymentStatusUpdate, ShippingUpdate
from services import order_service

router = APIRouter(prefix="/admin/orders", tags=["Orders"], dependencies=[Depends(get_current_admin)])


@router.get("", response_model=PaginatedResponse[OrderListResponse])
def list_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None, pattern="^(pending|confirmed|processing|shipped|delivered|cancelled)$"),
    payment_status: Optional[str] = Query(None, pattern="^(pending|paid|failed|refunded)$"),
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    items, total = order_service.list_orders(db, page=page, page_size=page_size, status=status, payment_status=payment_status, date_from=date_from, date_to=date_to)
    return {"items": items, "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: UUID, db: Session = Depends(get_db)):
    return order_service.get_order(db, order_id)


@router.patch("/{order_id}/status", response_model=OrderResponse)
def update_order_status(order_id: UUID, payload: OrderStatusUpdate, db: Session = Depends(get_db), admin=Depends(get_current_admin)):
    return order_service.update_order_status(db, order_id, payload, admin_id=admin.id)


@router.patch("/{order_id}/payment", response_model=OrderResponse)
def update_payment(order_id: UUID, payload: PaymentStatusUpdate, db: Session = Depends(get_db), admin=Depends(get_current_admin)):
    return order_service.update_payment_status(db, order_id, payload, admin_id=admin.id)


@router.patch("/{order_id}/shipping", response_model=OrderResponse)
def update_shipping(order_id: UUID, payload: ShippingUpdate, db: Session = Depends(get_db), admin=Depends(get_current_admin)):
    return order_service.update_shipping(db, order_id, payload, admin_id=admin.id)
