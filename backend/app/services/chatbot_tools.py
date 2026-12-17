from __future__ import annotations

from contextlib import contextmanager
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

try:
    from langchain_core.tools import tool
except Exception:  # pragma: no cover
    from services._langchain_tool_shim import tool  # type: ignore

from pydantic import BaseModel, Field
from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.orm import defer

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from database.connection import SessionLocal
from database.models import Category, Product, ProductImage, ProductVariant
from utils.logger import logger


@contextmanager
def _session_scope():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _money(value: Any) -> str | None:
    if value is None:
        return None
    return str(Decimal(str(value)).quantize(Decimal("0.01")))


def _primary_image_url(images: list[ProductImage]) -> str | None:
    if not images:
        return None
    primary = [img for img in images if img.is_primary]
    chosen = sorted(primary or images, key=lambda i: (i.display_order, i.created_at))[0]
    return chosen.image_url


def _image_payload(img: ProductImage) -> dict[str, Any]:
    return {
        "id": str(img.id),
        "image_url": img.image_url,
        "alt_text": img.alt_text,
        "is_primary": img.is_primary,
        "display_order": img.display_order,
    }


def _availability(stock_quantity: int, low_stock_threshold: int) -> str:
    if stock_quantity <= 0:
        return "out_of_stock"
    if stock_quantity <= max(low_stock_threshold, 0):
        return "low_stock"
    return "available"


def _published_product_stmt():
    return (
        select(Product)
        .join(Category, Category.id == Product.category_id)
        .where(Product.status == "published", Category.is_active.is_(True))
    )


def _get_product_by_id_or_slug(db: Session, product_ref: str) -> Product | None:
    stmt = (
        _published_product_stmt()
        .options(
            selectinload(Product.category),
            selectinload(Product.images),
            selectinload(Product.variants).selectinload(ProductVariant.images),
        )
        .where(Product.slug == product_ref.strip().lower())

    )
    # also try UUID direct match
    try:
        product_uuid = UUID(product_ref.strip())
        stmt = (
            _published_product_stmt()
            .options(
                selectinload(Product.category),
                selectinload(Product.images),
                selectinload(Product.variants).selectinload(ProductVariant.images),
            )
            .where(or_(Product.id == product_uuid, Product.slug == product_ref.strip().lower()))
        )
    except Exception:
        pass
    return db.execute(stmt).scalars().first()


class SearchProductsInput(BaseModel):
    keyword: Optional[str] = Field(default=None, description="Search keyword for product name, description, material, or attributes")
    category_name: Optional[str] = Field(default=None, description="Category name to filter products")
    best_seller: Optional[bool] = Field(default=None, description="Filter best seller products")
    new_arrival: Optional[bool] = Field(default=None, description="Filter new arrival products")
    limit: int = Field(default=10, ge=1, le=10, description="Max results (1-10)")


class ProductRefInput(BaseModel):
    product_ref: str = Field(description="Product UUID or product slug")


class AvailabilityInput(BaseModel):
    product_ref: str = Field(description="Product UUID or product slug")
    size: Optional[str] = Field(default=None, description="Requested size label")
    colour: Optional[str] = Field(default=None, description="Requested colour name")


class FeaturedProductsInput(BaseModel):
    product_type: str = Field(description="One of: featured, best_seller, new_arrival")
    limit: int = Field(default=10, ge=1, le=10, description="Max results (1-10)")


@tool("get_categories")
def get_categories() -> list[dict[str, Any]]:
    """Get all active product categories for Sheets Elegance. Returns category id, name, and slug."""
    try:
        with _session_scope() as db:
            rows = db.execute(
                select(Category).where(Category.is_active.is_(True)).order_by(Category.name.asc())
            ).scalars().all()
            return [{"category_id": str(c.id), "name": c.name, "slug": c.slug} for c in rows]
    except SQLAlchemyError:
        logger.exception("chatbot_tool_error tool=get_categories")
        return [{"error": "Unable to fetch categories right now."}]


@tool("search_products", args_schema=SearchProductsInput)
def search_products(
    keyword: Optional[str] = None,
    category_name: Optional[str] = None,
    best_seller: Optional[bool] = None,
    new_arrival: Optional[bool] = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Search published products in active categories by keyword/category/flags. Use for product discovery, recommendations, and price questions."""
    try:
        safe_limit = max(1, min(int(limit or 10), 10))
        with _session_scope() as db:
            stmt = (
                _published_product_stmt()
                .options(
                    selectinload(Product.category),
                    selectinload(Product.images),
                    defer(Product.full_description),
                    defer(Product.care_instructions),
                )

                .order_by(Product.is_featured.desc(), Product.updated_at.desc())
                .limit(safe_limit)
            )
            if keyword and keyword.strip():
                pattern = f"%{keyword.strip().lower()}%"
                attrs_text = func.lower(cast(Product.attributes, Text))

                stmt = stmt.where(
                    or_(
                        func.lower(Product.product_name).like(pattern),
                        func.lower(func.coalesce(Product.short_description, "")).like(pattern),
                        func.lower(func.coalesce(Product.full_description, "")).like(pattern),
                        func.lower(func.coalesce(Product.material, "")).like(pattern),
                        attrs_text.like(pattern),
                    )
                )
            if category_name and category_name.strip():
                stmt = stmt.where(func.lower(Category.name) == category_name.strip().lower())
            if best_seller is not None:
                stmt = stmt.where(Product.best_seller.is_(bool(best_seller)))
            if new_arrival is not None:
                stmt = stmt.where(Product.new_arrival.is_(bool(new_arrival)))

            products = db.execute(stmt).scalars().unique().all()
            return [
                {
                    "product_id": str(p.id),
                    "name": p.product_name,
                    "slug": p.slug,
                    "category_name": p.category.name if p.category else None,
                    "short_description": p.short_description,
                    "material": p.material,
                    "base_price_pkr": _money(p.base_price),
                    "sale_price_pkr": _money(p.sale_price),
                    "best_seller": p.best_seller,
                    "new_arrival": p.new_arrival,
                    "attributes": p.attributes or {},
                    "primary_image_url": _primary_image_url(list(p.images)),
                }
                for p in products
            ]
    except SQLAlchemyError:
        logger.exception("chatbot_tool_error tool=search_products")
        return [{"error": "Unable to search products right now."}]


@tool("get_product_details", args_schema=ProductRefInput)
def get_product_details(product_ref: str) -> dict[str, Any]:
    """Get full details for one published product by product ID or slug, including active variants, prices, stock, and images."""
    try:
        with _session_scope() as db:
            product = _get_product_by_id_or_slug(db, product_ref)
            if not product:
                return {"found": False, "message": "No published product found for that reference."}

            active_variants = [v for v in product.variants if v.is_active]
            active_variants.sort(key=lambda v: ((v.size_label or ""), (v.color_name or ""), v.variant_name))
            images = sorted(list(product.images), key=lambda i: (not i.is_primary, i.display_order, i.created_at))
            return {
                "found": True,
                "product_id": str(product.id),
                "name": product.product_name,
                "slug": product.slug,
                "category": product.category.name if product.category else None,
                "full_description": product.full_description,
                "short_description": product.short_description,
                "material": product.material,
                "care_instructions": product.care_instructions,
                "attributes": product.attributes or {},
                "base_price_pkr": _money(product.base_price),
                "sale_price_pkr": _money(product.sale_price),
                "primary_image_url": _primary_image_url(list(product.images)),
                "images": [_image_payload(img) for img in images],
                "variants": [
                    {
                        "variant_id": str(v.id),
                        "variant_name": v.variant_name,
                        "size": v.size_label,
                        "colour": v.color_name,
                        "sku": v.sku,
                        "price_pkr": _money(v.price if v.price is not None else (product.sale_price if product.sale_price is not None else product.base_price)),
                        "sale_price_pkr": _money(v.sale_price),
                        "stock_quantity": v.stock_quantity,
                        "availability": _availability(v.stock_quantity, v.low_stock_threshold),
                    }
                    for v in active_variants
                ],
            }
    except SQLAlchemyError:
        logger.exception("chatbot_tool_error tool=get_product_details product_ref=%s", product_ref)
        return {"error": "Unable to fetch product details right now."}


@tool("check_product_availability", args_schema=AvailabilityInput)
def check_product_availability(product_ref: str, size: Optional[str] = None, colour: Optional[str] = None) -> dict[str, Any]:
    """Check stock/availability for a published product's active variant by product ID/slug and optional size/colour. Never guesses stock."""
    try:
        with _session_scope() as db:
            product = _get_product_by_id_or_slug(db, product_ref)
            if not product:
                return {"found": False, "message": "No published product found for that reference."}

            variants = [v for v in product.variants if v.is_active]
            if size and size.strip():
                variants = [v for v in variants if (v.size_label or "").strip().lower() == size.strip().lower()]
            if colour and colour.strip():
                variants = [v for v in variants if (v.color_name or "").strip().lower() == colour.strip().lower()]

            if not variants:
                return {
                    "found": False,
                    "product_name": product.product_name,
                    "message": "No matching active variant found for the requested size/colour.",
                    "requested": {"size": size, "colour": colour},
                }

            # If multiple matches, return all matches so the assistant can clarify.
            matches = []
            for v in variants:
                matches.append({
                    "variant_id": str(v.id),
                    "variant_name": v.variant_name,
                    "size": v.size_label,
                    "colour": v.color_name,
                    "stock_quantity": v.stock_quantity,
                    "availability": _availability(v.stock_quantity, v.low_stock_threshold),
                    "price_pkr": _money(v.price if v.price is not None else (product.sale_price if product.sale_price is not None else product.base_price)),
                    "sale_price_pkr": _money(v.sale_price),
                })
            return {
                "found": True,
                "product_name": product.product_name,
                "product_id": str(product.id),
                "requested": {"size": size, "colour": colour},
                "matches": matches,
                "match_count": len(matches),
            }
    except SQLAlchemyError:
        logger.exception("chatbot_tool_error tool=check_product_availability product_ref=%s", product_ref)
        return {"error": "Unable to check availability right now."}


@tool("get_featured_products", args_schema=FeaturedProductsInput)
def get_featured_products(product_type: str, limit: int = 10) -> list[dict[str, Any]]:
    """Get published products by type: featured, best_seller, or new_arrival. Returns name, category, prices, and primary image."""
    try:
        kind = (product_type or "").strip().lower()
        if kind not in {"featured", "best_seller", "new_arrival"}:
            return [{"error": "Invalid product_type. Use featured, best_seller, or new_arrival."}]
        safe_limit = max(1, min(int(limit or 10), 10))
        with _session_scope() as db:
            stmt = (
                _published_product_stmt()
                .options(
                    selectinload(Product.category),
                    selectinload(Product.images),
                    defer(Product.full_description),
                    defer(Product.care_instructions),
                )
                .limit(safe_limit)
            )

            if kind == "featured":
                stmt = stmt.where(Product.is_featured.is_(True))
            elif kind == "best_seller":
                stmt = stmt.where(Product.best_seller.is_(True))
            else:
                stmt = stmt.where(Product.new_arrival.is_(True))
            stmt = stmt.order_by(Product.updated_at.desc())
            rows = db.execute(stmt).scalars().unique().all()
            return [
                {
                    "product_id": str(p.id),
                    "name": p.product_name,
                    "slug": p.slug,
                    "category": p.category.name if p.category else None,
                    "base_price_pkr": _money(p.base_price),
                    "sale_price_pkr": _money(p.sale_price),
                    "primary_image_url": _primary_image_url(list(p.images)),
                }
                for p in rows
            ]
    except SQLAlchemyError:
        logger.exception("chatbot_tool_error tool=get_featured_products type=%s", product_type)
        return [{"error": "Unable to fetch featured products right now."}]


catalog_tools = [
    get_categories,
    search_products,
    get_product_details,
    check_product_availability,
    get_featured_products,
]
