def test_customer_list_and_orders(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product, make_variant
    cat = make_category(db_session); p = make_product(db_session, cat); v = make_variant(db_session, p, stock=5)
    payload = {"full_name": "Jane", "phone": "0771234567", "delivery_address": "Main Street", "city": "Colombo", "items": [{"product_id": str(p.id), "variant_id": str(v.id), "quantity": 1}]}
    client.post("/api/v1/checkout", json=payload)

    r = client.get("/api/v1/admin/customers")
    assert r.status_code == 200
    assert r.json()["meta"]["total"] == 1
    cust_id = r.json()["items"][0]["id"]

    r2 = client.get(f"/api/v1/admin/customers/{cust_id}/orders")
    assert r2.status_code == 200
    assert r2.json()["meta"]["total"] == 1
