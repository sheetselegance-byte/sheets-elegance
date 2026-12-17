from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from uuid import UUID

from dependencies.auth import get_current_admin
from dependencies.db import get_db
from schemas.category import CategoryCreate, CategoryUpdate, CategoryResponse, CategoryStatusUpdate
from schemas.common import PaginatedResponse, PaginationMeta, MessageResponse
from services import category_service

router = APIRouter(prefix="/admin/categories", tags=["Admin Categories"], dependencies=[Depends(get_current_admin)])


@router.get("", response_model=PaginatedResponse[CategoryResponse])
def list_categories(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    items, total = category_service.list_categories(db, active_only=False, page=page, page_size=page_size)
    return {
        "items": items,
        "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1) // page_size),
    }


@router.post("", response_model=CategoryResponse, status_code=201)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)):
    return category_service.create_category(db, payload)


@router.put("/{category_id}", response_model=CategoryResponse)
def update_category(category_id: UUID, payload: CategoryUpdate, db: Session = Depends(get_db)):
    # PUT acts as full-ish update but we keep optional fields pragmatic
    return category_service.update_category(db, category_id, payload)


@router.patch("/{category_id}/status", response_model=CategoryResponse)
def update_category_status(category_id: UUID, payload: CategoryStatusUpdate, db: Session = Depends(get_db)):
    return category_service.set_category_status(db, category_id, payload.is_active)


@router.delete("/{category_id}", response_model=MessageResponse)
def delete_category(category_id: UUID, db: Session = Depends(get_db)):
    category_service.delete_category(db, category_id)
    return {"detail": "Category deleted"}
