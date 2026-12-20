from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dependencies.db import get_db
from schemas.product import PublicProductImageResponse

from services import image_service

router = APIRouter(tags=["Public Products"])


@router.get("/products/{product_id}/images", response_model=list[PublicProductImageResponse])
def list_product_images(product_id: UUID, db: Session = Depends(get_db)):
    return image_service.list_product_images(db, product_id, published_only=True)

