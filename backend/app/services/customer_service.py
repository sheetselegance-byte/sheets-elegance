from __future__ import annotations

from uuid import UUID
from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session

from database.models import Customer, Order
from schemas.customer import CustomerUpdate
from utils.common import normalize_phone
from utils.exception_handlers import NotFoundError, ConflictError
from utils.logger import logger


def list_customers(db: Session, *, page: int, page_size: int, search: str | None = None):
    stmt = select(Customer)
    count_stmt = select(func.count()).select_from(Customer)
    if search:
        q = f"%{search.strip()}%"
        from sqlalchemy import or_
        filt = or_(Customer.full_name.ilike(q), Customer.phone.ilike(q), Customer.email.ilike(q))
        stmt = stmt.where(filt)
        count_stmt = count_stmt.where(filt)
    total = db.execute(count_stmt).scalar_one()
    items = db.execute(stmt.order_by(desc(Customer.created_at)).offset((page-1)*page_size).limit(page_size)).scalars().all()
    return items, total


def get_customer(db: Session, customer_id: UUID) -> Customer:
    customer = db.get(Customer, customer_id)
    if not customer:
        raise NotFoundError("Customer not found")
    return customer


def list_customer_orders(db: Session, customer_id: UUID, *, page: int, page_size: int):
    get_customer(db, customer_id)
    stmt = select(Order).where(Order.customer_id == customer_id).order_by(desc(Order.created_at))
    total = db.execute(select(func.count()).select_from(Order).where(Order.customer_id == customer_id)).scalar_one()
    items = db.execute(stmt.offset((page-1)*page_size).limit(page_size)).scalars().all()
    return items, total


def update_customer(db: Session, customer_id: UUID, payload: CustomerUpdate) -> Customer:
    customer = get_customer(db, customer_id)
    data = payload.model_dump(exclude_unset=True)
    if "phone" in data and data["phone"] is not None:
        normalized = normalize_phone(data["phone"])
        if not normalized:
            raise ConflictError("Invalid phone number")
        existing = db.execute(select(Customer.id).where(Customer.phone_normalized == normalized, Customer.id != customer.id)).scalar_one_or_none()
        if existing:
            raise ConflictError("Another customer already uses this phone number")
        customer.phone = data["phone"].strip()
        customer.phone_normalized = normalized
    if "full_name" in data and data["full_name"] is not None:
        customer.full_name = " ".join(data["full_name"].split())
    if "email" in data:
        customer.email = str(data["email"]).strip() if data["email"] else None
    db.commit()
    db.refresh(customer)
    logger.info("customer_updated customer_id=%s", customer.id)
    return customer
