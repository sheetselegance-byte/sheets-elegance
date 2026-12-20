from __future__ import annotations

from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.orm import Session


def _supports_for_update(db: Session) -> bool:
    bind = db.get_bind()
    return bool(bind and bind.dialect.name != "sqlite")


def _maybe_for_update(stmt, db: Session):
    return stmt.with_for_update() if _supports_for_update(db) else stmt

from database.models import Category, Product, ProductVariant, InventoryTransaction
from schemas.product import VariantCreate, VariantUpdate
from utils.exception_handlers import NotFoundError, BadRequestError, ConflictError
from utils.logger import logger


def _get_product(db: Session, product_id: UUID, *, published_only: bool = False) -> Product:
    if not published_only:
        product = db.get(Product, product_id)
    else:
        product = db.execute(
            select(Product).join(Category, Category.id == Product.category_id).where(
                Product.id == product_id,
                Product.status == "published",
                Category.is_active.is_(True),
            )
        ).scalar_one_or_none()
    if not product:
        raise NotFoundError("Product not found")
    return product


def _get_variant(db: Session, variant_id: UUID) -> ProductVariant:
    variant = db.get(ProductVariant, variant_id)
    if not variant:
        raise NotFoundError("Variant not found")
    return variant


def _ensure_unique_sku(db: Session, sku: str | None, exclude_id: UUID | None = None):
    if not sku:
        return
    stmt = select(ProductVariant.id).where(ProductVariant.sku == sku)
    if exclude_id:
        stmt = stmt.where(ProductVariant.id != exclude_id)
    if db.execute(stmt).scalar_one_or_none():
        raise ConflictError("Variant SKU already exists")


def list_product_variants(db: Session, product_id: UUID, *, active_only: bool = False, published_only: bool = False):
    _get_product(db, product_id, published_only=published_only)
    stmt = select(ProductVariant).where(ProductVariant.product_id == product_id)
    if active_only:
        stmt = stmt.where(ProductVariant.is_active.is_(True))
    stmt = stmt.order_by(ProductVariant.created_at.asc())
    return db.execute(stmt).scalars().all()


def create_variant(db: Session, product_id: UUID, payload: VariantCreate) -> ProductVariant:
    product = _get_product(db, product_id)
    _ensure_unique_sku(db, payload.sku)
    variant = ProductVariant(product_id=product.id, **payload.model_dump())
    db.add(variant)
    db.flush()
    if variant.stock_quantity:
        db.add(InventoryTransaction(
            variant_id=variant.id,
            transaction_type="initial_stock",
            quantity_change=variant.stock_quantity,
            quantity_before=0,
            quantity_after=variant.stock_quantity,
            reason="Initial variant stock",
            changed_by=None,
        ))
    db.commit()
    db.refresh(variant)
    logger.info("variant_created variant_id=%s product_id=%s sku=%s", variant.id, product.id, variant.sku)
    return variant


def update_variant(db: Session, variant_id: UUID, payload: VariantUpdate) -> ProductVariant:
    variant = _get_variant(db, variant_id)
    data = payload.model_dump(exclude_unset=True)
    if "sku" in data:
        _ensure_unique_sku(db, data["sku"], exclude_id=variant.id)
    stock_before = variant.stock_quantity
    for k, v in data.items():
        setattr(variant, k, v)
    if "stock_quantity" in data and variant.stock_quantity != stock_before:
        db.add(InventoryTransaction(
            variant_id=variant.id,
            transaction_type="manual_adjustment",
            quantity_change=variant.stock_quantity - stock_before,
            quantity_before=stock_before,
            quantity_after=variant.stock_quantity,
            reason="Stock changed during variant update",
            changed_by=None,
        ))
    db.commit()
    db.refresh(variant)
    logger.info("variant_updated variant_id=%s product_id=%s", variant.id, variant.product_id)
    return variant


def set_variant_status(db: Session, variant_id: UUID, is_active: bool) -> ProductVariant:
    variant = _get_variant(db, variant_id)
    variant.is_active = is_active
    db.commit()
    db.refresh(variant)
    logger.info("variant_status_updated variant_id=%s is_active=%s", variant.id, is_active)
    return variant


def update_variant_stock(db: Session, variant_id: UUID, *, stock_quantity: int, reason: str | None, admin_id: UUID | None):
    """Manual stock set with inventory transaction."""
    from database.models import InventoryTransaction
    stmt = select(ProductVariant).where(ProductVariant.id == variant_id)
    variant = db.execute(_maybe_for_update(stmt, db)).scalar_one_or_none()
    if not variant:
        raise NotFoundError("Variant not found")
    before = variant.stock_quantity
    after = stock_quantity
    change = after - before
    variant.stock_quantity = after
    tx = InventoryTransaction(
        variant_id=variant.id,
        transaction_type="manual_adjustment",
        quantity_change=change,
        quantity_before=before,
        quantity_after=after,
        reason=reason or "Manual stock update",
        changed_by=admin_id,
    )
    db.add(tx)
    db.commit()
    db.refresh(variant)
    logger.info("variant_stock_updated variant_id=%s before=%s after=%s admin_id=%s", variant.id, before, after, admin_id)
    return variant
