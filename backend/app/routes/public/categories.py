from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from uuid import UUID

from dependencies.db import get_db
from schemas.category import CategoryResponse
from schemas.common import PaginatedResponse, PaginationMeta
from services import category_service

router = APIRouter(prefix="/categories", tags=["Public Categories"])


@router.get("", response_model=PaginatedResponse[CategoryResponse])
def list_categories(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    items, total = category_service.list_categories(db, active_only=True, page=page, page_size=page_size)
    return {
        "items": items,
        "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1) // page_size),
    }


@router.get("/{category_id}", response_model=CategoryResponse)
def get_category(category_id: UUID, db: Session = Depends(get_db)):
    return category_service.get_category(db, category_id, active_only=True)
