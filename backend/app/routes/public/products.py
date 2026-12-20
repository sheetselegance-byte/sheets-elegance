from typing import Optional
from uuid import UUID
from decimal import Decimal
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dependencies.db import get_db
from schemas.common import PaginatedResponse, PaginationMeta
from schemas.product import ProductListResponse, PublicProductResponse

from services import product_service

router = APIRouter(tags=["Public Products"])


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


@router.get("/products", response_model=PaginatedResponse[ProductListResponse])
def list_products(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category_id: Optional[UUID] = None,
    search: Optional[str] = Query(None, max_length=200),
    min_price: Optional[Decimal] = Query(None, ge=0),
    max_price: Optional[Decimal] = Query(None, ge=0),
    is_featured: Optional[bool] = None,
    best_seller: Optional[bool] = None,
    new_arrival: Optional[bool] = None,
    sort: str = Query("newest", pattern="^(newest|oldest|price_asc|price_desc|name_asc|name_desc)$"),
    db: Session = Depends(get_db),
):
    products, total = product_service.list_products(
        db, page=page, page_size=page_size, published_only=True, category_id=category_id,
        search=search, min_price=min_price, max_price=max_price, featured=is_featured,
        best_seller=best_seller, new_arrival=new_arrival, sort=sort,
    )
    return {"items": _list_to_response(products), "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.get("/products/featured", response_model=PaginatedResponse[ProductListResponse])
def featured_products(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    products, total = product_service.list_products(db, page=page, page_size=page_size, published_only=True, featured=True)
    return {"items": _list_to_response(products), "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.get("/products/best-sellers", response_model=PaginatedResponse[ProductListResponse])
def best_sellers(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    products, total = product_service.list_products(db, page=page, page_size=page_size, published_only=True, best_seller=True)
    return {"items": _list_to_response(products), "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.get("/products/new-arrivals", response_model=PaginatedResponse[ProductListResponse])
def new_arrivals(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    products, total = product_service.list_products(db, page=page, page_size=page_size, published_only=True, new_arrival=True)
    return {"items": _list_to_response(products), "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.get("/products/{slug}", response_model=PublicProductResponse)

def get_product(slug: str, db: Session = Depends(get_db)):
    return product_service.get_product_by_slug(db, slug, published_only=True)


@router.get("/categories/{category_id}/products", response_model=PaginatedResponse[ProductListResponse])
def category_products(category_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    products, total = product_service.list_category_products(db, category_id, page=page, page_size=page_size)
    return {"items": _list_to_response(products), "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}
