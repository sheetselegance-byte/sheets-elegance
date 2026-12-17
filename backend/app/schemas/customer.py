from datetime import datetime
from typing import Optional
from uuid import UUID
from decimal import Decimal
from pydantic import BaseModel, Field, EmailStr


class CustomerResponse(BaseModel):
    id: UUID
    full_name: str
    phone: str
    phone_normalized: str
    email: Optional[str] = None
    total_orders: int
    total_spent: Decimal
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    phone: Optional[str] = Field(None, min_length=5, max_length=40)
    email: Optional[EmailStr] = None
