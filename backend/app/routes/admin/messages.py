from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dependencies.auth import get_current_admin
from dependencies.db import get_db
from schemas.common import PaginatedResponse, PaginationMeta
from schemas.contact import ContactResponse, ContactStatusUpdate
from services import contact_service

router = APIRouter(prefix="/admin/messages", tags=["Contact"], dependencies=[Depends(get_current_admin)])


@router.get("", response_model=PaginatedResponse[ContactResponse])
def list_messages(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None, pattern="^(new|in_progress|resolved)$"),
    db: Session = Depends(get_db),
):
    items, total = contact_service.list_messages(db, status=status, page=page, page_size=page_size)
    return {"items": items, "meta": PaginationMeta(page=page, page_size=page_size, total=total, total_pages=(total + page_size - 1)//page_size)}


@router.patch("/{message_id}/status", response_model=ContactResponse)
def update_message_status(message_id: UUID, payload: ContactStatusUpdate, db: Session = Depends(get_db)):
    return contact_service.set_message_status(db, message_id, status=payload.status, admin_notes=payload.admin_notes)
