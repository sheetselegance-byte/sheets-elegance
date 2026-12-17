from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field, EmailStr, field_validator


class ContactCreate(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=150)
    phone: Optional[str] = Field(None, max_length=40)
    email: Optional[EmailStr] = None
    subject: Optional[str] = Field(None, max_length=200)
    message: str = Field(..., min_length=2, max_length=5000)

    @field_validator("customer_name", "phone", "subject", "message")
    @classmethod
    def clean(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        return v or None


class ContactResponse(BaseModel):
    id: UUID
    customer_name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    subject: Optional[str] = None
    message: str
    status: str
    admin_notes: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ContactStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(new|in_progress|resolved)$")
    admin_notes: Optional[str] = Field(None, max_length=5000)
