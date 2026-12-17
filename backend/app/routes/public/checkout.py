from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from dependencies.db import get_db
from schemas.order import CheckoutRequest, OrderResponse
from services import order_service

router = APIRouter(tags=["Orders"])


@router.post("/checkout", response_model=OrderResponse, status_code=201)
def checkout(payload: CheckoutRequest, db: Session = Depends(get_db)):
    return order_service.create_checkout_order(db, payload)
