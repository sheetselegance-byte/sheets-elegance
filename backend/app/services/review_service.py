from __future__ import annotations

from uuid import UUID
from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session, selectinload

from database.models import Product, ProductReview, Order
from schemas.review import ReviewCreate
from utils.common import normalize_phone
from utils.exception_handlers import NotFoundError, BadRequestError

from utils.logger import logger


def list_product_reviews(db: Session, product_id: UUID, *, public_only: bool, page: int, page_size: int):
    product = db.get(Product, product_id)
    if not product or (public_only and product.status != "published"):
        raise NotFoundError("Product not found")
    stmt = select(ProductReview).where(ProductReview.product_id == product_id)
    count_stmt = select(func.count()).select_from(ProductReview).where(ProductReview.product_id == product_id)
    if public_only:
        stmt = stmt.where(ProductReview.moderation_status == "approved")
        count_stmt = count_stmt.where(ProductReview.moderation_status == "approved")
    total = db.execute(count_stmt).scalar_one()
    items = db.execute(stmt.order_by(desc(ProductReview.created_at)).offset((page-1)*page_size).limit(page_size)).scalars().all()
    return items, total


def create_review(db: Session, product_id: UUID, payload: ReviewCreate) -> ProductReview:
    product = db.get(Product, product_id)
    if not product or product.status != "published":
        raise NotFoundError("Product not found")

    verified = False
    if payload.order_id:
        order = db.get(Order, payload.order_id)
        if not order:
            raise BadRequestError("Invalid order_id")
        from database.models import OrderItem
        exists = db.execute(
            select(OrderItem.id).where(OrderItem.order_id == order.id, OrderItem.product_id == product.id)
        ).scalar_one_or_none()
        buyer_matches = (
            bool(payload.customer_email and order.customer_email and str(payload.customer_email).lower() == order.customer_email.lower())
            or bool(payload.phone and order.customer_phone and normalize_phone(payload.phone) == normalize_phone(order.customer_phone))
        )
        verified = bool(exists and buyer_matches and order.order_status == "delivered")


    review = ProductReview(
        product_id=product.id,
        order_id=payload.order_id,
        customer_name=payload.customer_name,
        rating=payload.rating,
        title=payload.title,
        review_text=payload.review_text,
        is_verified_purchase=verified,
        moderation_status="pending",
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    logger.info("review_created review_id=%s product_id=%s verified=%s", review.id, product.id, verified)
    return review


def list_reviews_admin(db: Session, *, status: str | None, page: int, page_size: int):
    stmt = select(ProductReview)
    count_stmt = select(func.count()).select_from(ProductReview)
    if status:
        stmt = stmt.where(ProductReview.moderation_status == status)
        count_stmt = count_stmt.where(ProductReview.moderation_status == status)
    total = db.execute(count_stmt).scalar_one()
    items = db.execute(stmt.order_by(desc(ProductReview.created_at)).offset((page-1)*page_size).limit(page_size)).scalars().all()
    return items, total


def set_review_status(db: Session, review_id: UUID, moderation_status: str) -> ProductReview:
    review = db.get(ProductReview, review_id)
    if not review:
        raise NotFoundError("Review not found")
    review.moderation_status = moderation_status
    db.commit()
    db.refresh(review)
    logger.info("review_moderated review_id=%s status=%s", review.id, moderation_status)
    return review
