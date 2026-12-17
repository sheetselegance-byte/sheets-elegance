from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from dependencies.auth import get_current_admin
from dependencies.db import get_db
from schemas.product import VariantCreate, VariantUpdate, VariantResponse, VariantStatusUpdate, VariantStockUpdate
from schemas.common import MessageResponse
from services import variant_service

router = APIRouter(prefix="/admin", tags=["Variants"], dependencies=[Depends(get_current_admin)])


@router.get("/products/{product_id}/variants", response_model=list[VariantResponse])
def list_variants(product_id: UUID, db: Session = Depends(get_db)):
    return variant_service.list_product_variants(db, product_id, active_only=False)


@router.post("/products/{product_id}/variants", response_model=VariantResponse, status_code=201)
def create_variant(product_id: UUID, payload: VariantCreate, db: Session = Depends(get_db)):
    return variant_service.create_variant(db, product_id, payload)


@router.put("/variants/{variant_id}", response_model=VariantResponse)
def update_variant(variant_id: UUID, payload: VariantUpdate, db: Session = Depends(get_db)):
    return variant_service.update_variant(db, variant_id, payload)


@router.patch("/variants/{variant_id}/status", response_model=VariantResponse)
def update_variant_status(variant_id: UUID, payload: VariantStatusUpdate, db: Session = Depends(get_db)):
    return variant_service.set_variant_status(db, variant_id, payload.is_active)


@router.patch("/variants/{variant_id}/stock", response_model=VariantResponse)
def update_variant_stock(variant_id: UUID, payload: VariantStockUpdate, db: Session = Depends(get_db), admin=Depends(get_current_admin)):
    return variant_service.update_variant_stock(db, variant_id, stock_quantity=payload.stock_quantity, reason=payload.reason, admin_id=admin.id)
