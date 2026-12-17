from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field


class ImageUpdate(BaseModel):
    alt_text: Optional[str] = Field(None, max_length=255)
    display_order: Optional[int] = Field(None, ge=0)
    variant_id: Optional[UUID] = None
    is_primary: Optional[bool] = None
