from __future__ import annotations

from uuid import UUID
from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session

from database.models import ContactMessage
from schemas.contact import ContactCreate
from utils.exception_handlers import NotFoundError
from utils.logger import logger


def create_contact_message(db: Session, payload: ContactCreate) -> ContactMessage:
    msg = ContactMessage(**payload.model_dump())
    db.add(msg)
    db.commit()
    db.refresh(msg)
    logger.info("contact_message_created message_id=%s", msg.id)
    return msg


def list_messages(db: Session, *, status: str | None, page: int, page_size: int):
    stmt = select(ContactMessage)
    count_stmt = select(func.count()).select_from(ContactMessage)
    if status:
        stmt = stmt.where(ContactMessage.status == status)
        count_stmt = count_stmt.where(ContactMessage.status == status)
    total = db.execute(count_stmt).scalar_one()
    items = db.execute(stmt.order_by(desc(ContactMessage.created_at)).offset((page-1)*page_size).limit(page_size)).scalars().all()
    return items, total


def set_message_status(db: Session, message_id: UUID, *, status: str, admin_notes: str | None) -> ContactMessage:
    msg = db.get(ContactMessage, message_id)
    if not msg:
        raise NotFoundError("Message not found")
    msg.status = status
    if admin_notes is not None:
        msg.admin_notes = admin_notes.strip() or None
    db.commit()
    db.refresh(msg)
    logger.info("contact_message_updated message_id=%s status=%s", msg.id, status)
    return msg
