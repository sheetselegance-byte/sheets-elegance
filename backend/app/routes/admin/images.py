from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, UploadFile, File, Form
from sqlalchemy.orm import Session

from dependencies.auth import get_current_admin
from dependencies.db import get_db
from schemas.product import ProductImageResponse
from schemas.image import ImageUpdate
from schemas.common import MessageResponse
from services import image_service
from utils.exception_handlers import BadRequestError

router = APIRouter(prefix="/admin", tags=["Images"], dependencies=[Depends(get_current_admin)])

ALLOWED_IMAGE_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024



@router.post("/images/upload", response_model=ProductImageResponse, status_code=201)
async def upload_image(
    product_id: UUID = Form(...),
    variant_id: Optional[UUID] = Form(None),
    alt_text: Optional[str] = Form(None),
    is_primary: bool = Form(False),
    display_order: Optional[int] = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if file.content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise BadRequestError("Unsupported image type. Allowed: JPEG, PNG, WebP")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise BadRequestError("Empty file")
    if len(content) > MAX_UPLOAD_BYTES:
        raise BadRequestError("Image too large. Maximum upload size is 5 MB")

    return image_service.upload_product_image(
        db,
        product_id=product_id,
        variant_id=variant_id,
        alt_text=alt_text,
        is_primary=is_primary,
        display_order=display_order,
        filename=file.filename,
        content=content,
    )


@router.put("/images/{image_id}", response_model=ProductImageResponse)
def update_image(image_id: UUID, payload: ImageUpdate, db: Session = Depends(get_db)):
    from services.image_service import _UNSET
    variant_id = _UNSET if "variant_id" not in payload.model_fields_set else payload.variant_id
    return image_service.update_image(
        db,
        image_id,
        alt_text=payload.alt_text,
        display_order=payload.display_order,
        variant_id=variant_id,
        is_primary=payload.is_primary,
    )


@router.delete("/images/{image_id}", response_model=MessageResponse)
def delete_image(image_id: UUID, db: Session = Depends(get_db)):
    image_service.delete_image(db, image_id)
    return {"detail": "Image deleted"}


@router.patch("/images/{image_id}/primary", response_model=ProductImageResponse)
def set_primary(image_id: UUID, db: Session = Depends(get_db)):
    return image_service.set_primary_image(db, image_id)
