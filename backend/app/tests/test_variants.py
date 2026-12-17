def test_admin_create_variant_and_duplicate_sku(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product
    cat = make_category(db_session)
    p = make_product(db_session, cat)
    payload = {"variant_name": "Queen", "sku": "SKU-1", "price": "1990.00", "stock_quantity": 5, "low_stock_threshold": 2, "is_active": True}
    r = client.post(f"/api/v1/admin/products/{p.id}/variants", json=payload)
    assert r.status_code == 201
    r2 = client.post(f"/api/v1/admin/products/{p.id}/variants", json=payload)
    assert r2.status_code == 409


def test_variant_stock_update_creates_transaction(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product, make_variant
    from database.models import InventoryTransaction
    cat = make_category(db_session)
    p = make_product(db_session, cat)
    v = make_variant(db_session, p, stock=3)
    r = client.patch(f"/api/v1/admin/variants/{v.id}/stock", json={"stock_quantity": 10, "reason": "count"})
    assert r.status_code == 200
    assert r.json()["stock_quantity"] == 10
    txs = db_session.query(InventoryTransaction).filter_by(variant_id=v.id).all()
    assert len(txs) == 1
    assert txs[0].quantity_before == 3
    assert txs[0].quantity_after == 10
