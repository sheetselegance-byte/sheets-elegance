def test_admin_orders_and_cancel_restores_stock_once(client, auth_admin, db_session):
    from uuid import UUID

    from tests.conftest import make_category, make_product, make_variant
    from database.models import InventoryTransaction, Order
    cat = make_category(db_session)
    p = make_product(db_session, cat)
    v = make_variant(db_session, p, stock=5)

    # place order
    payload = {"full_name": "John", "phone": "0771234567", "delivery_address": "Main Street", "city": "Colombo", "items": [{"product_id": str(p.id), "variant_id": str(v.id), "quantity": 2}]}
    r = client.post("/api/v1/checkout", json=payload)
    assert r.status_code == 201
    order_id = r.json()["id"]

    # cancel
    r2 = client.patch(f"/api/v1/admin/orders/{order_id}/status", json={"order_status": "cancelled", "note": "Customer asked"})
    assert r2.status_code == 200
    assert r2.json()["order_status"] == "cancelled"

    db_session.expire_all()
    v2 = db_session.get(type(v), v.id)
    assert v2.stock_quantity == 5
    cancel_txs = db_session.query(InventoryTransaction).filter_by(order_id=UUID(order_id), transaction_type="order_cancelled").all()

    assert len(cancel_txs) == 1
    assert cancel_txs[0].quantity_change == 2

    # cancel again should fail / not restore again
    r3 = client.patch(f"/api/v1/admin/orders/{order_id}/status", json={"order_status": "cancelled"})
    assert r3.status_code == 409
    db_session.expire_all()
    v3 = db_session.get(type(v), v.id)
    assert v3.stock_quantity == 5
    cancel_txs2 = db_session.query(InventoryTransaction).filter_by(order_id=UUID(order_id), transaction_type="order_cancelled").all()

    assert len(cancel_txs2) == 1


def test_order_status_history_recorded(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product, make_variant
    cat = make_category(db_session); p = make_product(db_session, cat); v = make_variant(db_session, p, stock=5)
    payload = {"full_name": "John", "phone": "0771234567", "delivery_address": "Main Street", "city": "Colombo", "items": [{"product_id": str(p.id), "variant_id": str(v.id), "quantity": 1}]}
    order_id = client.post("/api/v1/checkout", json=payload).json()["id"]
    r = client.patch(f"/api/v1/admin/orders/{order_id}/status", json={"order_status": "confirmed"})
    assert r.status_code == 200
    detail = client.get(f"/api/v1/admin/orders/{order_id}")
    assert detail.status_code == 200
    history = detail.json()["status_history"]
    assert len(history) >= 2
    assert history[-1]["new_status"] == "confirmed"
