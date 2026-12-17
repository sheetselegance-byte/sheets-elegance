from typing import Optional
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import select, func, asc, desc
from slugify import slugify

from database.models import Category, Product
from schemas.category import CategoryCreate, CategoryUpdate
from utils.exception_handlers import NotFoundError, ConflictError, BadRequestError
from utils.logger import logger


def _ensure_unique_slug(db: Session, slug: str, exclude_id: UUID | None = None) -> None:
    stmt = select(Category.id).where(Category.slug == slug)
    if exclude_id:
        stmt = stmt.where(Category.id != exclude_id)
    if db.execute(stmt).scalar_one_or_none():
        raise ConflictError("Category slug already exists")


def _ensure_unique_name(db: Session, name: str, exclude_id: UUID | None = None) -> None:
    stmt = select(Category.id).where(func.lower(Category.name) == name.lower())
    if exclude_id:
        stmt = stmt.where(Category.id != exclude_id)
    if db.execute(stmt).scalar_one_or_none():
        raise ConflictError("Category name already exists")


def list_categories(db: Session, *, active_only: bool, page: int, page_size: int):
    stmt = select(Category)
    count_stmt = select(func.count()).select_from(Category)
    if active_only:
        stmt = stmt.where(Category.is_active.is_(True))
        count_stmt = count_stmt.where(Category.is_active.is_(True))
    total = db.execute(count_stmt).scalar_one()
    stmt = stmt.order_by(Category.name.asc()).offset((page - 1) * page_size).limit(page_size)
    items = db.execute(stmt).scalars().all()
    return items, total


def get_category(db: Session, category_id: UUID, *, active_only: bool = False) -> Category:
    stmt = select(Category).where(Category.id == category_id)
    if active_only:
        stmt = stmt.where(Category.is_active.is_(True))
    category = db.execute(stmt).scalar_one_or_none()
    if not category:
        raise NotFoundError("Category not found")
    return category


def get_category_by_slug(db: Session, slug: str) -> Category:
    category = db.execute(select(Category).where(Category.slug == slug, Category.is_active.is_(True))).scalar_one_or_none()
    if not category:
        raise NotFoundError("Category not found")
    return category


def create_category(db: Session, payload: CategoryCreate) -> Category:
    name = payload.name.strip()
    slug = slugify(payload.slug or name)
    if not slug:
        raise BadRequestError("Invalid category slug")
    _ensure_unique_name(db, name)
    _ensure_unique_slug(db, slug)
    category = Category(name=name, slug=slug, is_active=payload.is_active)
    db.add(category)
    db.commit()
    db.refresh(category)
    logger.info("category_created category_id=%s slug=%s", category.id, category.slug)
    return category


def update_category(db: Session, category_id: UUID, payload: CategoryUpdate) -> Category:
    category = get_category(db, category_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        name = data["name"].strip()
        _ensure_unique_name(db, name, exclude_id=category.id)
        category.name = name
        if "slug" not in data or not data["slug"]:
            # keep slug stable unless explicitly changed
            pass
    if "slug" in data and data["slug"]:
        slug = slugify(data["slug"])
        _ensure_unique_slug(db, slug, exclude_id=category.id)
        category.slug = slug
    if "is_active" in data and data["is_active"] is not None:
        category.is_active = data["is_active"]
    db.commit()
    db.refresh(category)
    logger.info("category_updated category_id=%s", category.id)
    return category


def set_category_status(db: Session, category_id: UUID, is_active: bool) -> Category:
    category = get_category(db, category_id)
    category.is_active = is_active
    db.commit()
    db.refresh(category)
    logger.info("category_status_updated category_id=%s is_active=%s", category.id, is_active)
    return category


def delete_category(db: Session, category_id: UUID) -> None:
    category = get_category(db, category_id)
    product_count = db.execute(select(func.count()).select_from(Product).where(Product.category_id == category.id)).scalar_one()
    if product_count > 0:
        raise ConflictError("Cannot delete category with existing products. Reassign or archive products first.")
    db.delete(category)
    db.commit()
    logger.info("category_deleted category_id=%s", category_id)
