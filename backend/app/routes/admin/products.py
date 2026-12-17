from typing import Optional
from uuid import UUID
from decimal import Decimal
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dependencies.auth import get_current_admin
from dependencies.db import get_db
from schemas.common import PaginatedResponse, PaginationMeta, MessageResponse
from schemas.product import ProductCreate, ProductUpdate, ProductResponse, ProductListResponse, ProductPublishUpdate
from services import product_service

router = APIRouter(prefix="/admin/products", tags=["Admin Products"], dependencies=[Depends(get_current_admin)])


def _list_to_response(products):
    out = []
    for p in products:
        primary = None
        for img in p.images:
            if img.is_primary:
                primary = img.image_url
                break
        if primary is None and p.images:
            primary = p.images[0].image_url
        out.append(ProductListResponse(
            id=p.id, category_id=p.category_id, product_name=p.product_name, slug=p.slug,
            short_description=p.short_description, base_price=p.base_price, sale_price=p.sale_price,
            best_seller=p.best_seller, new_arrival=p.new_arrival, is_featured=p.is_featured, status=p.status,
            created_at=p.created_at, updated_at=p.updated_at, primary_image_url=primary,
        ))
    return out


@router.get("", response_model=PaginatedResponse[ProductListResponse])
def list_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category_id: Optional[UUID] = None,
    search: Optional[str] = Query(None, max_length=200),
    min_price: Optional[Decimal] = Query(None, ge=0),
    max_price: Optional[Decimal] = Query(None, ge=0),
    status: Optional[str] = Query(None, pattern="^(draft|published|archived)$"),
    sort: str = Query("newest", pattern="^(newest|oldest|price_asc|price_desc|name_asc|name_desc)$"),
    db: Session = Depends(get_db),
):
    products, total = product_service.list_products(
        db, page=page, page_size=page_size, published_only=False, category_id=category_id,
        search=search, min_price=min_price, max_price=max_price, sort=sort, status=status,
    )
    return {"items": _list_to_response(products), "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.get("/{product_id}", response_model=ProductResponse)
def get_product(product_id: UUID, db: Session = Depends(get_db)):
    return product_service.get_product_by_id(db, product_id, published_only=False)


@router.post("", response_model=ProductResponse, status_code=201)
def create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    return product_service.create_product(db, payload)


@router.put("/{product_id}", response_model=ProductResponse)
def update_product(product_id: UUID, payload: ProductUpdate, db: Session = Depends(get_db)):
    return product_service.update_product(db, product_id, payload)


@router.patch("/{product_id}/publish", response_model=ProductResponse)
def publish_product(product_id: UUID, payload: ProductPublishUpdate, db: Session = Depends(get_db)):
    return product_service.set_product_status(db, product_id, payload.status)


@router.patch("/{product_id}/archive", response_model=ProductResponse)
def archive_product(product_id: UUID, db: Session = Depends(get_db)):
    return product_service.set_product_status(db, product_id, "archived")


@router.delete("/{product_id}", response_model=MessageResponse)
def delete_product(product_id: UUID, db: Session = Depends(get_db)):
    result = product_service.delete_product(db, product_id)
    return {"detail": f"Product deleted. Deleted images: {result['deleted_images']}"}
