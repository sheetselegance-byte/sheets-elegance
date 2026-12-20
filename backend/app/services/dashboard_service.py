from __future__ import annotations

from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session

from database.models import Order, Product, Customer, ProductVariant, OrderItem
from schemas.dashboard import DashboardSummaryResponse
from decimal import Decimal


def summary(db: Session) -> DashboardSummaryResponse:
    total_orders = db.execute(select(func.count()).select_from(Order)).scalar_one()
    total_revenue = db.execute(
        select(func.coalesce(func.sum(Order.total_amount), 0)).where(
            Order.order_status != "cancelled",
            Order.payment_status == "paid",
        )
    ).scalar_one()

    pending_orders = db.execute(select(func.count()).select_from(Order).where(Order.order_status == "pending")).scalar_one()
    delivered_orders = db.execute(select(func.count()).select_from(Order).where(Order.order_status == "delivered")).scalar_one()
    total_products = db.execute(select(func.count()).select_from(Product)).scalar_one()
    total_customers = db.execute(select(func.count()).select_from(Customer)).scalar_one()
    low_stock_count = db.execute(select(func.count()).select_from(ProductVariant).where(ProductVariant.stock_quantity <= ProductVariant.low_stock_threshold)).scalar_one()
    return DashboardSummaryResponse(
        total_orders=total_orders,
        total_revenue=Decimal(str(total_revenue)),
        pending_orders=pending_orders,
        delivered_orders=delivered_orders,
        total_products=total_products,
        total_customers=total_customers,
        low_stock_count=low_stock_count,
    )


def recent_orders(db: Session, limit: int = 10):
    stmt = select(Order).order_by(desc(Order.created_at)).limit(limit)
    return db.execute(stmt).scalars().all()


def top_products(db: Session, limit: int = 10):
    stmt = (
        select(
            OrderItem.product_id,
            OrderItem.product_name,
            func.coalesce(func.sum(OrderItem.quantity), 0).label("total_quantity"),
            func.coalesce(func.sum(OrderItem.line_total), 0).label("total_revenue"),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.order_status != "cancelled", Order.payment_status == "paid")

        .group_by(OrderItem.product_id, OrderItem.product_name)
        .order_by(desc("total_quantity"), desc("total_revenue"))
        .limit(limit)
    )
    rows = db.execute(stmt).mappings().all()
    out = []
    for r in rows:
        out.append({
            "product_id": r["product_id"],
            "product_name": r["product_name"],
            "total_quantity": int(r["total_quantity"] or 0),
            "total_revenue": Decimal(str(r["total_revenue"] or 0)),
        })
    return out


def low_stock(db: Session, limit: int = 20):
    stmt = (
        select(
            ProductVariant.id.label("variant_id"),
            ProductVariant.product_id,
            Product.product_name,
            ProductVariant.variant_name,
            ProductVariant.sku,
            ProductVariant.stock_quantity,
            ProductVariant.low_stock_threshold,
        )
        .join(Product, Product.id == ProductVariant.product_id)
        .where(ProductVariant.stock_quantity <= ProductVariant.low_stock_threshold)
        .order_by(ProductVariant.stock_quantity.asc(), Product.product_name.asc())
        .limit(limit)
    )
    return [dict(r) for r in db.execute(stmt).mappings().all()]
