from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dependencies.auth import get_current_admin
from dependencies.db import get_db
from schemas.common import PaginatedResponse, PaginationMeta
from schemas.customer import CustomerResponse, CustomerUpdate
from schemas.order import OrderListResponse
from services import customer_service

router = APIRouter(prefix="/admin/customers", tags=["Customers"], dependencies=[Depends(get_current_admin)])


@router.get("", response_model=PaginatedResponse[CustomerResponse])
def list_customers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, max_length=200),
    db: Session = Depends(get_db),
):
    items, total = customer_service.list_customers(db, page=page, page_size=page_size, search=search)
    return {"items": items, "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(customer_id: UUID, db: Session = Depends(get_db)):
    return customer_service.get_customer(db, customer_id)


@router.get("/{customer_id}/orders", response_model=PaginatedResponse[OrderListResponse])
def get_customer_orders(customer_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    items, total = customer_service.list_customer_orders(db, customer_id, page=page, page_size=page_size)
    return {"items": items, "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(customer_id: UUID, payload: CustomerUpdate, db: Session = Depends(get_db)):
    return customer_service.update_customer(db, customer_id, payload)
