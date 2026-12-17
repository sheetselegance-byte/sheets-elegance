def test_inventory_restock_and_adjust(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product, make_variant
    cat = make_category(db_session); p = make_product(db_session, cat); v = make_variant(db_session, p, stock=2)

    r = client.post("/api/v1/admin/inventory/restock", json={"variant_id": str(v.id), "quantity": 5, "reason": "supplier"})
    assert r.status_code == 200
    assert r.json()["stock_quantity"] == 7

    r2 = client.post("/api/v1/admin/inventory/adjust", json={"variant_id": str(v.id), "quantity_change": -3, "reason": "damaged"})
    assert r2.status_code == 200
    assert r2.json()["stock_quantity"] == 4

    r3 = client.post("/api/v1/admin/inventory/adjust", json={"variant_id": str(v.id), "quantity_change": -999, "reason": "oops"})
    assert r3.status_code == 400


def test_low_stock_listing(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product, make_variant
    cat = make_category(db_session); p = make_product(db_session, cat)
    make_variant(db_session, p, name="Low", sku="L1", stock=1)
    make_variant(db_session, p, name="Ok", sku="L2", stock=10)
    r = client.get("/api/v1/admin/inventory/low-stock")
    assert r.status_code == 200
    names = [i["variant_name"] for i in r.json()["items"]]
    assert "Low" in names
    assert "Ok" not in names
