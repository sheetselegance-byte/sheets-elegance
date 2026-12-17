from __future__ import annotations

from uuid import UUID
from decimal import Decimal
from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session, selectinload


def _supports_for_update(db: Session) -> bool:
    bind = db.get_bind()
    return bool(bind and bind.dialect.name != "sqlite")


def _maybe_for_update(stmt, db: Session):
    return stmt.with_for_update() if _supports_for_update(db) else stmt

from database.models import ProductVariant, Product, InventoryTransaction
from schemas.inventory import RestockRequest, AdjustStockRequest
from utils.exception_handlers import NotFoundError, BadRequestError
from utils.logger import logger


def list_inventory(db: Session, *, page: int, page_size: int, low_stock_only: bool = False):
    stmt = (
        select(
            ProductVariant.id.label("variant_id"),
            ProductVariant.product_id,
            Product.product_name,
            ProductVariant.variant_name,
            ProductVariant.sku,
            ProductVariant.stock_quantity,
            ProductVariant.low_stock_threshold,
            ProductVariant.is_active,
        )
        .join(Product, Product.id == ProductVariant.product_id)
    )
    count_base = select(func.count()).select_from(ProductVariant)
    if low_stock_only:
        cond = ProductVariant.stock_quantity <= ProductVariant.low_stock_threshold
        stmt = stmt.where(cond)
        count_base = count_base.where(cond)

    total = db.execute(count_base).scalar_one()
    rows = db.execute(stmt.order_by(Product.product_name.asc(), ProductVariant.variant_name.asc()).offset((page-1)*page_size).limit(page_size)).mappings().all()
    return [dict(r) for r in rows], total


def list_low_stock(db: Session, *, page: int, page_size: int):
    return list_inventory(db, page=page, page_size=page_size, low_stock_only=True)


def list_transactions(db: Session, *, page: int, page_size: int, variant_id: UUID | None = None):
    stmt = select(InventoryTransaction)
    count_stmt = select(func.count()).select_from(InventoryTransaction)
    if variant_id:
        stmt = stmt.where(InventoryTransaction.variant_id == variant_id)
        count_stmt = count_stmt.where(InventoryTransaction.variant_id == variant_id)
    total = db.execute(count_stmt).scalar_one()
    items = db.execute(stmt.order_by(desc(InventoryTransaction.created_at)).offset((page-1)*page_size).limit(page_size)).scalars().all()
    return items, total


def restock_variant(db: Session, payload: RestockRequest, *, admin_id: UUID | None):
    stmt = select(ProductVariant).where(ProductVariant.id == payload.variant_id)
    variant = db.execute(_maybe_for_update(stmt, db)).scalar_one_or_none()
    if not variant:
        raise NotFoundError("Variant not found")
    before = variant.stock_quantity
    after = before + payload.quantity
    variant.stock_quantity = after
    tx = InventoryTransaction(
        variant_id=variant.id,
        transaction_type="restock",
        quantity_change=payload.quantity,
        quantity_before=before,
        quantity_after=after,
        reason=payload.reason or "Restock",
        changed_by=admin_id,
    )
    db.add(tx)
    db.commit()
    db.refresh(variant)
    logger.info("inventory_restock variant_id=%s qty=%s before=%s after=%s admin_id=%s", variant.id, payload.quantity, before, after, admin_id)
    return variant


def adjust_stock(db: Session, payload: AdjustStockRequest, *, admin_id: UUID | None):
    stmt = select(ProductVariant).where(ProductVariant.id == payload.variant_id)
    variant = db.execute(_maybe_for_update(stmt, db)).scalar_one_or_none()
    if not variant:
        raise NotFoundError("Variant not found")
    before = variant.stock_quantity
    after = before + payload.quantity_change
    if after < 0:
        raise BadRequestError("Adjustment would result in negative stock")
    variant.stock_quantity = after
    tx = InventoryTransaction(
        variant_id=variant.id,
        transaction_type="manual_adjustment",
        quantity_change=payload.quantity_change,
        quantity_before=before,
        quantity_after=after,
        reason=payload.reason or "Manual adjustment",
        changed_by=admin_id,
    )
    db.add(tx)
    db.commit()
    db.refresh(variant)
    logger.info("inventory_adjusted variant_id=%s change=%s before=%s after=%s admin_id=%s", variant.id, payload.quantity_change, before, after, admin_id)
    return variant
