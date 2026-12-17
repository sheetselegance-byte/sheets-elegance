from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, EmailStr

class AdminMeResponse(BaseModel):
    id: UUID
    name: str
    email: EmailStr
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}
