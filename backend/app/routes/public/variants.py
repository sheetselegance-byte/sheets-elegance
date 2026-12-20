from uuid import UUID
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from dependencies.db import get_db
from schemas.product import VariantResponse
from services import variant_service

router = APIRouter(tags=["Variants"])


@router.get("/products/{product_id}/variants", response_model=list[VariantResponse])
def list_product_variants(product_id: UUID, db: Session = Depends(get_db)):
    return variant_service.list_product_variants(db, product_id, active_only=True, published_only=True)
