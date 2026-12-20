from __future__ import annotations

from uuid import UUID, uuid4
from decimal import Decimal
from datetime import datetime, timezone
from sqlalchemy import select, func, desc, and_
from sqlalchemy.orm import Session


def _supports_for_update(db: Session) -> bool:
    bind = db.get_bind()
    return bool(bind and bind.dialect.name != "sqlite")


def _maybe_for_update(stmt, db: Session):
    return stmt.with_for_update() if _supports_for_update(db) else stmt

from database.models import Order, OrderItem, Product, ProductVariant, Customer, InventoryTransaction, OrderStatusHistory
from schemas.order import CheckoutRequest, OrderStatusUpdate, PaymentStatusUpdate, ShippingUpdate
from utils.common import normalize_phone
from utils.exception_handlers import NotFoundError, BadRequestError, ConflictError
from utils.logger import logger
from utils.db import transaction


ALLOWED_ORDER_TRANSITIONS = {
    "pending": {"confirmed", "processing", "shipped", "delivered", "cancelled"},
    "confirmed": {"processing", "shipped", "delivered", "cancelled"},
    "processing": {"shipped", "delivered", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}

ALLOWED_PAYMENT_TRANSITIONS = {
    "pending": {"paid", "failed"},
    "failed": {"pending", "paid"},
    "paid": {"refunded"},
    "refunded": set(),
}


def _generate_order_number(db: Session) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"SE-{ts}-{uuid4().hex[:8]}"


def _attach_order_relations(db: Session, order: Order) -> Order:
    items = db.execute(select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.created_at.asc())).scalars().all()
    history = db.execute(select(OrderStatusHistory).where(OrderStatusHistory.order_id == order.id).order_by(OrderStatusHistory.created_at.asc())).scalars().all()
    # attach for response serialization
    setattr(order, "items", list(items))
    setattr(order, "status_history", list(history))
    return order


def create_checkout_order(db: Session, payload: CheckoutRequest) -> Order:
    phone_norm = normalize_phone(payload.phone)
    if not phone_norm:
        raise BadRequestError("Invalid phone number")

    merged: dict[tuple[UUID, UUID | None], int] = {}
    for item in payload.items:
        key = (item.product_id, item.variant_id)
        merged[key] = merged.get(key, 0) + item.quantity
    if any(qty > 100 for qty in merged.values()):
        raise BadRequestError("Maximum quantity per product variant is 100")

    try:
        with transaction(db):
            customer_stmt = select(Customer).where(Customer.phone_normalized == phone_norm)
            customer = db.execute(_maybe_for_update(customer_stmt, db)).scalar_one_or_none()
            if not customer:
                customer = Customer(
                    full_name=payload.full_name,
                    phone=payload.phone,
                    phone_normalized=phone_norm,
                    email=str(payload.email) if payload.email else None,
                )
                db.add(customer)
                db.flush()
            else:
                if not customer.full_name:
                    customer.full_name = payload.full_name
                if not customer.email and payload.email:
                    customer.email = str(payload.email)

            subtotal = Decimal("0.00")
            order_items: list[OrderItem] = []
            stock_updates: list[tuple[ProductVariant, int, int, int]] = []

            for (product_id, variant_id), qty in merged.items():
                product = db.execute(select(Product).where(Product.id == product_id)).scalar_one_or_none()
                if not product or product.status != "published":
                    raise BadRequestError(f"Product is not available for purchase")

                if variant_id:
                    variant_stmt = select(ProductVariant).where(ProductVariant.id == variant_id, ProductVariant.product_id == product.id)
                    variant = db.execute(_maybe_for_update(variant_stmt, db)).scalar_one_or_none()
                    if not variant or not variant.is_active:
                        raise BadRequestError("Selected variant is not available")
                else:
                    raise BadRequestError("Variant is required for this product")

                if variant.stock_quantity < qty:
                    raise ConflictError(f"Insufficient stock for {product.product_name} ({variant.variant_name})")
                before = variant.stock_quantity
                after = before - qty
                variant.stock_quantity = after
                stock_updates.append((variant, before, after, -qty))
                unit_price = Decimal(str(variant.sale_price if variant.sale_price is not None else (variant.price if variant.price is not None else (product.sale_price if product.sale_price is not None else product.base_price))))
                line_total = (unit_price * qty).quantize(Decimal("0.01"))
                subtotal += line_total
                order_items.append(OrderItem(
                    product_id=product.id,
                    variant_id=variant.id,
                    product_name=product.product_name,
                    variant_name=variant.variant_name,
                    sku=variant.sku,
                    unit_price=unit_price.quantize(Decimal("0.01")),
                    quantity=qty,
                    line_total=line_total,
                ))

            discount_amount = Decimal("0.00")
            shipping_amount = Decimal("0.00")
            total_amount = (subtotal - discount_amount + shipping_amount).quantize(Decimal("0.01"))

            order = Order(
                order_number=_generate_order_number(db),
                customer_id=customer.id,
                customer_name=payload.full_name,
                customer_phone=payload.phone,
                customer_email=str(payload.email) if payload.email else None,
                delivery_address=payload.delivery_address,
                area=payload.area,
                city=payload.city,
                province=payload.province,
                postal_code=payload.postal_code,
                customer_note=payload.customer_note,
                subtotal=subtotal.quantize(Decimal("0.01")),
                discount_amount=discount_amount,
                shipping_amount=shipping_amount,
                total_amount=total_amount,
                payment_method=payload.payment_method,
                payment_status="pending",
                order_status="pending",
            )
            db.add(order)
            db.flush()

            for oi in order_items:
                oi.order_id = order.id
                db.add(oi)

            for variant, before, after, change in stock_updates:
                db.add(InventoryTransaction(
                    variant_id=variant.id,
                    order_id=order.id,
                    transaction_type="order_placed",
                    quantity_change=change,
                    quantity_before=before,
                    quantity_after=after,
                    reason=f"Order {order.order_number} placed",
                    changed_by=None,
                ))

            db.add(OrderStatusHistory(order_id=order.id, old_status=None, new_status="pending", note="Order placed", changed_by=None))

            customer.total_orders = int(customer.total_orders or 0) + 1
            customer.total_spent = (Decimal(str(customer.total_spent or 0)) + total_amount).quantize(Decimal("0.01"))

        created = db.execute(select(Order).where(Order.id == order.id)).scalar_one()
        _attach_order_relations(db, created)
        logger.info("order_created order_id=%s order_number=%s customer_id=%s total=%s", created.id, created.order_number, created.customer_id, created.total_amount)
        return created
    except (BadRequestError, ConflictError, NotFoundError):
        raise
    except Exception:
        logger.exception("order_create_failed")
        raise


def get_order(db: Session, order_id: UUID) -> Order:
    order = db.execute(select(Order).where(Order.id == order_id)).scalar_one_or_none()
    if not order:
        raise NotFoundError("Order not found")
    return _attach_order_relations(db, order)


def list_orders(db: Session, *, page: int, page_size: int, status: str | None = None, payment_status: str | None = None, date_from=None, date_to=None):
    stmt = select(Order)
    count_stmt = select(func.count()).select_from(Order)
    filters = []
    if status:
        filters.append(Order.order_status == status)
    if payment_status:
        filters.append(Order.payment_status == payment_status)
    if date_from:
        filters.append(Order.created_at >= date_from)
    if date_to:
        filters.append(Order.created_at <= date_to)
    if filters:
        stmt = stmt.where(and_(*filters))
        count_stmt = count_stmt.where(and_(*filters))
    total = db.execute(count_stmt).scalar_one()
    items = db.execute(stmt.order_by(desc(Order.created_at)).offset((page-1)*page_size).limit(page_size)).scalars().all()
    return items, total


def update_order_status(db: Session, order_id: UUID, payload: OrderStatusUpdate, *, admin_id: UUID | None) -> Order:
    with transaction(db):
        order_stmt = select(Order).where(Order.id == order_id)
        order = db.execute(_maybe_for_update(order_stmt, db)).scalar_one_or_none()
        if not order:
            raise NotFoundError("Order not found")
        old = order.order_status
        new = payload.order_status
        if old == new:
            if old == "cancelled":
                raise ConflictError("Order is already cancelled")
            return get_order(db, order_id)
        if new not in ALLOWED_ORDER_TRANSITIONS.get(old, set()):
            raise ConflictError(f"Cannot change order status from {old} to {new}")
        if new == "cancelled":
            _restore_stock_for_cancelled_order(db, order, admin_id=admin_id, note=payload.note)
            if order.customer_id:
                customer_stmt = select(Customer).where(Customer.id == order.customer_id)
                customer = db.execute(_maybe_for_update(customer_stmt, db)).scalar_one_or_none()
                if customer:
                    customer.total_spent = (Decimal(str(customer.total_spent or 0)) - Decimal(str(order.total_amount or 0)))
                    if customer.total_spent < 0:
                        customer.total_spent = Decimal("0.00")

        order.order_status = new
        db.add(OrderStatusHistory(order_id=order.id, old_status=old, new_status=new, note=payload.note, changed_by=admin_id))
        logger.info("order_status_updated order_id=%s old=%s new=%s admin_id=%s", order.id, old, new, admin_id)
    return get_order(db, order_id)


def _restore_stock_for_cancelled_order(db: Session, order: Order, *, admin_id: UUID | None, note: str | None):
    existing = db.execute(
        select(InventoryTransaction.id).where(InventoryTransaction.order_id == order.id, InventoryTransaction.transaction_type == "order_cancelled").limit(1)
    ).scalar_one_or_none()
    if existing:
        logger.warning("order_cancel_restore_skipped_existing_tx order_id=%s", order.id)
        return

    items = db.execute(select(OrderItem).where(OrderItem.order_id == order.id)).scalars().all()
    for item in items:
        if not item.variant_id:
            continue
        variant_stmt = select(ProductVariant).where(ProductVariant.id == item.variant_id)
        variant = db.execute(_maybe_for_update(variant_stmt, db)).scalar_one_or_none()
        if not variant:
            logger.warning("order_cancel_variant_missing order_id=%s variant_id=%s", order.id, item.variant_id)
            continue
        before = variant.stock_quantity
        after = before + item.quantity
        variant.stock_quantity = after
        db.add(InventoryTransaction(
            variant_id=variant.id,
            order_id=order.id,
            transaction_type="order_cancelled",
            quantity_change=item.quantity,
            quantity_before=before,
            quantity_after=after,
            reason=note or f"Order {order.order_number} cancelled",
            changed_by=admin_id,
        ))
    logger.info("order_stock_restored order_id=%s", order.id)


def update_payment_status(db: Session, order_id: UUID, payload: PaymentStatusUpdate, *, admin_id: UUID | None) -> Order:
    with transaction(db):
        stmt = select(Order).where(Order.id == order_id)
        order = db.execute(_maybe_for_update(stmt, db)).scalar_one_or_none()
        if not order:
            raise NotFoundError("Order not found")
        old = order.payment_status
        new = payload.payment_status
        if old == new:
            return get_order(db, order_id)
        if new not in ALLOWED_PAYMENT_TRANSITIONS.get(old, set()):
            raise ConflictError(f"Cannot change payment status from {old} to {new}")
        order.payment_status = new
        db.add(OrderStatusHistory(
            order_id=order.id,
            old_status=f"payment:{old}",
            new_status=f"payment:{new}",
            note=payload.note,
            changed_by=admin_id,
        ))
        logger.info("order_payment_updated order_id=%s payment_status=%s admin_id=%s", order.id, new, admin_id)
    return get_order(db, order_id)


def update_shipping(db: Session, order_id: UUID, payload: ShippingUpdate, *, admin_id: UUID | None) -> Order:
    with transaction(db):
        stmt = select(Order).where(Order.id == order_id)
        order = db.execute(_maybe_for_update(stmt, db)).scalar_one_or_none()
        if not order:
            raise NotFoundError("Order not found")
        data = payload.model_dump(exclude_unset=True)
        if "courier_name" in data:
            order.courier_name = (data["courier_name"] or None)
        if "tracking_number" in data:
            order.tracking_number = (data["tracking_number"] or None)
        if data or payload.note:
            note_parts = []
            if "courier_name" in data:
                note_parts.append(f"Courier: {order.courier_name or 'cleared'}")
            if "tracking_number" in data:
                note_parts.append(f"Tracking: {order.tracking_number or 'cleared'}")
            if payload.note:
                note_parts.append(payload.note)
            db.add(OrderStatusHistory(
                order_id=order.id,
                old_status="shipping",
                new_status="shipping_updated",
                note="; ".join(note_parts),
                changed_by=admin_id,
            ))
        logger.info("order_shipping_updated order_id=%s courier=%s has_tracking=%s admin_id=%s", order.id, order.courier_name, bool(order.tracking_number), admin_id)
    return get_order(db, order_id)
