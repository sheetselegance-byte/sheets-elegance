from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from slugify import slugify
from sqlalchemy import select, func, or_, desc, asc
from sqlalchemy.orm import Session, selectinload

from database.models import Product, Category, ProductVariant, OrderItem, InventoryTransaction, ProductReview
from schemas.product import ProductCreate, ProductUpdate
from services.imagekit_service import imagekit_service
from utils.common import escape_like
from utils.exception_handlers import NotFoundError, ConflictError, BadRequestError

from utils.logger import logger


PRODUCT_SORTS = {
    "newest": desc(Product.created_at),
    "oldest": asc(Product.created_at),
    "price_asc": asc(Product.base_price),
    "price_desc": desc(Product.base_price),
    "name_asc": asc(Product.product_name),
    "name_desc": desc(Product.product_name),
}


def _product_load_options(*, published_only: bool = False):
    images = selectinload(Product.images)
    variants = selectinload(Product.variants)
    if published_only:
        variants = selectinload(Product.variants.and_(ProductVariant.is_active.is_(True)))
    return [images, variants]



def _ensure_category_exists(db: Session, category_id: UUID) -> None:
    exists = db.execute(select(Category.id).where(Category.id == category_id)).scalar_one_or_none()
    if not exists:
        raise BadRequestError("Invalid category_id")


def _ensure_unique_slug(db: Session, slug: str, exclude_id: UUID | None = None) -> None:
    stmt = select(Product.id).where(Product.slug == slug)
    if exclude_id:
        stmt = stmt.where(Product.id != exclude_id)
    if db.execute(stmt).scalar_one_or_none():
        raise ConflictError("Product slug already exists")


def get_product_by_id(db: Session, product_id: UUID, *, published_only: bool = False) -> Product:
    stmt = select(Product)
    if published_only:
        stmt = stmt.join(Category, Category.id == Product.category_id).where(
            Product.id == product_id,
            Product.status == "published",
            Category.is_active.is_(True),
        )
    else:
        stmt = stmt.where(Product.id == product_id)
    stmt = stmt.options(*_product_load_options(published_only=published_only))
    product = db.execute(stmt).scalar_one_or_none()

    if not product:
        raise NotFoundError("Product not found")
    product.images.sort(key=lambda i: (not i.is_primary, i.display_order, i.created_at))
    product.variants.sort(key=lambda v: v.created_at)
    return product


def get_product_by_slug(db: Session, slug: str, *, published_only: bool = True) -> Product:
    stmt = select(Product)
    if published_only:
        stmt = stmt.join(Category, Category.id == Product.category_id).where(
            Product.slug == slug,
            Product.status == "published",
            Category.is_active.is_(True),
        )
    else:
        stmt = stmt.where(Product.slug == slug)
    stmt = stmt.options(*_product_load_options(published_only=published_only))
    product = db.execute(stmt).scalar_one_or_none()

    if not product:
        raise NotFoundError("Product not found")
    product.images.sort(key=lambda i: (not i.is_primary, i.display_order, i.created_at))
    product.variants.sort(key=lambda v: v.created_at)
    return product


def list_products(
    db: Session,
    *,
    page: int,
    page_size: int,
    published_only: bool,
    category_id: UUID | None = None,
    search: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    featured: bool | None = None,
    best_seller: bool | None = None,
    new_arrival: bool | None = None,
    status: str | None = None,
    sort: str = "newest",
):
    filters = []
    if published_only:
        filters.extend([Product.status == "published", Category.is_active.is_(True)])
    if status:

        filters.append(Product.status == status)
    if category_id:
        filters.append(Product.category_id == category_id)
    if search:
        q = f"%{escape_like(search)}%"
        filters.append(or_(
            Product.product_name.ilike(q, escape="\\"),
            Product.short_description.ilike(q, escape="\\"),
            Product.material.ilike(q, escape="\\"),
        ))

    if min_price is not None:
        filters.append(Product.base_price >= min_price)
    if max_price is not None:
        filters.append(Product.base_price <= max_price)
    if featured is not None:
        filters.append(Product.is_featured.is_(featured))
    if best_seller is not None:
        filters.append(Product.best_seller.is_(best_seller))
    if new_arrival is not None:
        filters.append(Product.new_arrival.is_(new_arrival))

    base = select(Product)
    if published_only:
        base = base.join(Category, Category.id == Product.category_id)
    base = base.where(*filters)
    total = db.execute(select(func.count()).select_from(base.subquery())).scalar_one()
    order_clause = PRODUCT_SORTS.get(sort, PRODUCT_SORTS["newest"])
    stmt = base.options(*_product_load_options(published_only=published_only)).order_by(order_clause).offset((page - 1) * page_size).limit(page_size)

    products = db.execute(stmt).scalars().all()
    for p in products:
        p.images.sort(key=lambda i: (not i.is_primary, i.display_order, i.created_at))
    return products, total


def create_product(db: Session, payload: ProductCreate) -> Product:
    _ensure_category_exists(db, payload.category_id)
    slug = slugify(payload.slug or payload.product_name)
    if not slug:
        raise BadRequestError("Invalid product slug")
    _ensure_unique_slug(db, slug)
    product = Product(
        category_id=payload.category_id,
        product_name=payload.product_name,
        slug=slug,
        short_description=payload.short_description,
        full_description=payload.full_description,
        material=payload.material,
        care_instructions=payload.care_instructions,
        base_price=payload.base_price,
        sale_price=payload.sale_price,
        attributes=payload.attributes or {},
        best_seller=payload.best_seller,
        new_arrival=payload.new_arrival,
        is_featured=payload.is_featured,
        status=payload.status,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    logger.info("product_created product_id=%s slug=%s", product.id, product.slug)
    return get_product_by_id(db, product.id)


def update_product(db: Session, product_id: UUID, payload: ProductUpdate) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise NotFoundError("Product not found")
    data = payload.model_dump(exclude_unset=True)
    if "category_id" in data and data["category_id"] is not None:
        _ensure_category_exists(db, data["category_id"])
        product.category_id = data["category_id"]
    if "product_name" in data and data["product_name"] is not None:
        product.product_name = data["product_name"]
    if "slug" in data and data["slug"]:
        slug = slugify(data["slug"])
        _ensure_unique_slug(db, slug, exclude_id=product.id)
        product.slug = slug
    for field in ["short_description", "full_description", "material", "care_instructions", "base_price", "sale_price", "attributes", "best_seller", "new_arrival", "is_featured", "status"]:
        if field in data:
            setattr(product, field, data[field])
    db.commit()
    logger.info("product_updated product_id=%s", product.id)
    return get_product_by_id(db, product.id)


def set_product_status(db: Session, product_id: UUID, status: str) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise NotFoundError("Product not found")
    product.status = status
    db.commit()
    logger.info("product_status_updated product_id=%s status=%s", product.id, status)
    return get_product_by_id(db, product.id)


def delete_product(db: Session, product_id: UUID) -> dict:
    product = db.execute(
        select(Product).where(Product.id == product_id).options(selectinload(Product.images), selectinload(Product.variants))
    ).scalar_one_or_none()
    if not product:
        raise NotFoundError("Product not found")

    variant_ids = [v.id for v in product.variants]
    order_ref_filters = [OrderItem.product_id == product.id]
    if variant_ids:
        order_ref_filters.append(OrderItem.variant_id.in_(variant_ids))
    order_ref_count = db.execute(select(func.count()).select_from(OrderItem).where(or_(*order_ref_filters))).scalar_one()
    if order_ref_count > 0:
        raise ConflictError("Product has order history and cannot be hard-deleted. Archive it instead.")

    if variant_ids:
        inv_count = db.execute(select(func.count()).select_from(InventoryTransaction).where(InventoryTransaction.variant_id.in_(variant_ids))).scalar_one()
        if inv_count > 0:
            raise ConflictError("Product has inventory history and cannot be hard-deleted. Archive it instead.")

    review_count = db.execute(select(func.count()).select_from(ProductReview).where(ProductReview.product_id == product.id)).scalar_one()
    if review_count > 0:
        raise ConflictError("Product has reviews and cannot be hard-deleted. Archive it instead.")

    images = list(product.images)
    file_ids = [img.imagekit_file_id for img in images]

    db.delete(product)
    db.commit()

    for file_id in file_ids:
        try:
            imagekit_service.delete_file(file_id)
        except Exception:
            logger.exception("product_delete_imagekit_cleanup_failed product_id=%s", product_id)
    logger.info("product_deleted product_id=%s image_count=%s variant_count=%s", product_id, len(file_ids), len(variant_ids))
    return {"deleted_images": len(file_ids)}



def list_category_products(db: Session, category_id: UUID, *, page: int, page_size: int):
    category = db.get(Category, category_id)
    if not category or not category.is_active:
        raise NotFoundError("Category not found")
    return list_products(db, page=page, page_size=page_size, published_only=True, category_id=category_id)
