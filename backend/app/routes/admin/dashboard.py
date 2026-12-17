from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from dependencies.auth import get_current_admin
from dependencies.db import get_db
from schemas.dashboard import DashboardSummaryResponse, RecentOrderItem, TopProductItem, LowStockItem
from services import dashboard_service

router = APIRouter(prefix="/admin/dashboard", tags=["Dashboard"], dependencies=[Depends(get_current_admin)])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_summary(db: Session = Depends(get_db)):
    return dashboard_service.summary(db)


@router.get("/recent-orders", response_model=list[RecentOrderItem])
def get_recent_orders(limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db)):
    return dashboard_service.recent_orders(db, limit=limit)


@router.get("/top-products", response_model=list[TopProductItem])
def get_top_products(limit: int = Query(10, ge=1, le=50), db: Session = Depends(get_db)):
    return dashboard_service.top_products(db, limit=limit)


@router.get("/low-stock", response_model=list[LowStockItem])
def get_low_stock(limit: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return dashboard_service.low_stock(db, limit=limit)
