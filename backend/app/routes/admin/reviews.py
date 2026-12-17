from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dependencies.auth import get_current_admin
from dependencies.db import get_db
from schemas.common import PaginatedResponse, PaginationMeta
from schemas.review import ReviewResponse, ReviewStatusUpdate
from services import review_service

router = APIRouter(prefix="/admin/reviews", tags=["Reviews"], dependencies=[Depends(get_current_admin)])


@router.get("", response_model=PaginatedResponse[ReviewResponse])
def list_reviews(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None, pattern="^(pending|approved|rejected)$"),
    db: Session = Depends(get_db),
):
    items, total = review_service.list_reviews_admin(db, status=status, page=page, page_size=page_size)
    return {"items": items, "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.patch("/{review_id}/status", response_model=ReviewResponse)
def update_review_status(review_id: UUID, payload: ReviewStatusUpdate, db: Session = Depends(get_db)):
    return review_service.set_review_status(db, review_id, payload.moderation_status)
