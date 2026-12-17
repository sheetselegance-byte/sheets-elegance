from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dependencies.auth import get_current_admin
from dependencies.db import get_db
from schemas.common import PaginatedResponse, PaginationMeta
from schemas.inventory import InventoryItemResponse, InventoryTransactionResponse, RestockRequest, AdjustStockRequest
from schemas.product import VariantResponse
from services import inventory_service

router = APIRouter(prefix="/admin/inventory", tags=["Inventory"], dependencies=[Depends(get_current_admin)])


@router.get("", response_model=PaginatedResponse[InventoryItemResponse])
def list_inventory(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    items, total = inventory_service.list_inventory(db, page=page, page_size=page_size)
    return {"items": items, "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.get("/low-stock", response_model=PaginatedResponse[InventoryItemResponse])
def low_stock(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    items, total = inventory_service.list_low_stock(db, page=page, page_size=page_size)
    return {"items": items, "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.get("/transactions", response_model=PaginatedResponse[InventoryTransactionResponse])
def transactions(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), variant_id: Optional[UUID] = None, db: Session = Depends(get_db)):
    items, total = inventory_service.list_transactions(db, page=page, page_size=page_size, variant_id=variant_id)
    return {"items": items, "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.post("/restock", response_model=VariantResponse)
def restock(payload: RestockRequest, db: Session = Depends(get_db), admin=Depends(get_current_admin)):
    return inventory_service.restock_variant(db, payload, admin_id=admin.id)


@router.post("/adjust", response_model=VariantResponse)
def adjust(payload: AdjustStockRequest, db: Session = Depends(get_db), admin=Depends(get_current_admin)):
    return inventory_service.adjust_stock(db, payload, admin_id=admin.id)
