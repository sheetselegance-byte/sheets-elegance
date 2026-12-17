def test_dashboard_summary(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product, make_variant
    cat = make_category(db_session); p = make_product(db_session, cat); v = make_variant(db_session, p, stock=5)
    payload = {"full_name": "Jane", "phone": "0771234567", "delivery_address": "Main Street", "city": "Colombo", "items": [{"product_id": str(p.id), "variant_id": str(v.id), "quantity": 1}]}
    client.post("/api/v1/checkout", json=payload)

    r = client.get("/api/v1/admin/dashboard/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["total_orders"] == 1
    assert body["total_products"] == 1
    assert body["total_customers"] == 1

    r2 = client.get("/api/v1/admin/dashboard/top-products")
    assert r2.status_code == 200
    assert len(r2.json()) == 1
