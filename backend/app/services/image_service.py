from __future__ import annotations

from uuid import UUID
from sqlalchemy import select, func, update
from sqlalchemy.orm import Session

from database.models import Category, Product, ProductImage, ProductVariant

from services.imagekit_service import imagekit_service
from utils.exception_handlers import NotFoundError, BadRequestError
from utils.image_processing import validate_and_process_image
from utils.logger import logger


class _Unset:
    pass

_UNSET = _Unset()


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



def _get_image(db: Session, image_id: UUID) -> ProductImage:
    image = db.get(ProductImage, image_id)
    if not image:
        raise NotFoundError("Image not found")
    return image


def list_product_images(db: Session, product_id: UUID, *, published_only: bool = False):
    _get_product(db, product_id, published_only=published_only)

    stmt = (
        select(ProductImage)
        .where(ProductImage.product_id == product_id)
        .order_by(ProductImage.is_primary.desc(), ProductImage.display_order.asc(), ProductImage.created_at.asc())
    )
    return db.execute(stmt).scalars().all()


def upload_product_image(
    db: Session,
    *,
    product_id: UUID,
    variant_id: UUID | None,
    alt_text: str | None,
    is_primary: bool,
    display_order: int | None,
    filename: str | None,
    content: bytes,
) -> ProductImage:
    product = _get_product(db, product_id)

    if alt_text and len(alt_text.strip()) > 255:
        raise BadRequestError("alt_text must be 255 characters or fewer")
    if display_order is not None and display_order < 0:
        raise BadRequestError("display_order must be non-negative")

    variant = None

    if variant_id:
        variant = db.get(ProductVariant, variant_id)
        if not variant or variant.product_id != product.id:
            raise BadRequestError("Variant not found for this product")

    processed = validate_and_process_image(content, filename)
    safe_name = (filename or "product-image").rsplit(".", 1)[0]
    file_name = f"{safe_name[:80]}.{processed.extension}"

    upload = imagekit_service.upload_image(
        file_bytes=processed.data,
        file_name=file_name,
        folder="/sheets-elegance/products",
        tags=["product", str(product.id)],
    )

    file_id = upload.get("file_id")
    file_path = upload.get("file_path") or upload.get("filePath")
    url = upload.get("url")
    if not file_id or not file_path or not url:
        if file_id:
            try:
                imagekit_service.delete_file(file_id)
            except Exception:
                logger.exception("imagekit_orphan_cleanup_failed file_id=%s", file_id)
        raise BadRequestError("Image upload provider returned incomplete metadata")

    if display_order is None:
        max_order = db.execute(
            select(func.coalesce(func.max(ProductImage.display_order), -1)).where(ProductImage.product_id == product.id)
        ).scalar_one()
        display_order = int(max_order) + 1

    if is_primary:
        db.execute(update(ProductImage).where(ProductImage.product_id == product.id).values(is_primary=False))

    image = ProductImage(
        product_id=product.id,
        variant_id=variant.id if variant else None,
        imagekit_file_id=file_id,
        imagekit_file_path=file_path,
        image_url=url,
        alt_text=alt_text.strip() if alt_text else None,
        is_primary=is_primary,
        display_order=display_order,
    )
    db.add(image)
    try:
        db.commit()
    except Exception:
        db.rollback()
        try:
            imagekit_service.delete_file(file_id)
            logger.warning("imagekit_orphan_cleaned_after_db_failure file_id=%s product_id=%s", file_id, product.id)
        except Exception:
            logger.exception("imagekit_orphan_cleanup_failed file_id=%s product_id=%s", file_id, product.id)
        raise
    db.refresh(image)
    logger.info("product_image_uploaded image_id=%s product_id=%s file_id=%s", image.id, product.id, file_id)
    return image


def update_image(db: Session, image_id: UUID, *, alt_text=None, display_order=None, variant_id=_UNSET, is_primary=None):
    image = _get_image(db, image_id)
    if alt_text is not None:
        image.alt_text = alt_text.strip() or None
    if display_order is not None:
        image.display_order = display_order
    if variant_id is not _UNSET:
        if variant_id is None:
            image.variant_id = None
        else:
            variant = db.get(ProductVariant, variant_id)
            if not variant or variant.product_id != image.product_id:
                raise BadRequestError("Variant not found for this product")
            image.variant_id = variant.id
    if is_primary is True:
        db.execute(update(ProductImage).where(ProductImage.product_id == image.product_id, ProductImage.id != image.id).values(is_primary=False))
        image.is_primary = True
    elif is_primary is False:
        image.is_primary = False
    db.commit()
    db.refresh(image)
    logger.info("product_image_updated image_id=%s product_id=%s", image.id, image.product_id)
    return image


def set_primary_image(db: Session, image_id: UUID) -> ProductImage:
    return update_image(db, image_id, is_primary=True)


def delete_image(db: Session, image_id: UUID) -> None:
    image = _get_image(db, image_id)
    file_id = image.imagekit_file_id
    product_id = image.product_id
    db.delete(image)
    db.commit()
    try:
        imagekit_service.delete_file(file_id)
    except Exception:
        logger.exception("imagekit_delete_cleanup_failed image_id=%s product_id=%s", image_id, product_id)
    logger.info("product_image_deleted image_id=%s product_id=%s file_id=%s", image_id, product_id, file_id)

