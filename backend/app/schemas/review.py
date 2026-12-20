from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field, EmailStr, field_validator


class ReviewCreate(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=150)
    rating: int = Field(..., ge=1, le=5)
    title: Optional[str] = Field(None, max_length=200)
    review_text: str = Field(..., min_length=2, max_length=5000)
    order_id: Optional[UUID] = None
    customer_email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, max_length=40)


    @field_validator("customer_name", "title", "review_text")
    @classmethod
    def clean(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = " ".join(v.split()) if "\n" not in v else v.strip()
        return v or None


class ReviewResponse(BaseModel):
    id: UUID
    product_id: UUID
    order_id: Optional[UUID] = None
    customer_name: str
    rating: int
    title: Optional[str] = None
    review_text: str
    is_verified_purchase: bool
    moderation_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class PublicReviewResponse(BaseModel):
    id: UUID
    product_id: UUID
    customer_name: str
    rating: int
    title: Optional[str] = None
    review_text: str
    is_verified_purchase: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ReviewStatusUpdate(BaseModel):

    moderation_status: str = Field(..., pattern="^(pending|approved|rejected)$")
