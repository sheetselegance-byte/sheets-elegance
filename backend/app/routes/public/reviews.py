from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dependencies.db import get_db
from schemas.review import PublicReviewResponse, ReviewCreate, ReviewResponse

from schemas.common import PaginatedResponse, PaginationMeta
from services import review_service

router = APIRouter(tags=["Reviews"])


@router.get("/products/{product_id}/reviews", response_model=PaginatedResponse[PublicReviewResponse])

def list_product_reviews(product_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    items, total = review_service.list_product_reviews(db, product_id, public_only=True, page=page, page_size=page_size)
    return {"items": items, "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.post("/products/{product_id}/reviews", response_model=ReviewResponse, status_code=201)
def create_review(product_id: UUID, payload: ReviewCreate, db: Session = Depends(get_db)):
    return review_service.create_review(db, product_id, payload)
