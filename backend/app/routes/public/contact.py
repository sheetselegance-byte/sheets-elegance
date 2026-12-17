from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from dependencies.db import get_db
from schemas.contact import ContactCreate, ContactResponse
from services import contact_service

router = APIRouter(tags=["Contact"])


@router.post("/contact", response_model=ContactResponse, status_code=201)
def create_contact_message(payload: ContactCreate, db: Session = Depends(get_db)):
    return contact_service.create_contact_message(db, payload)
