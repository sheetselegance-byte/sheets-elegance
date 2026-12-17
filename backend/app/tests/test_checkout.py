def test_checkout_creates_order_deducts_stock_and_upserts_customer(client, db_session):
    from tests.conftest import make_category, make_product, make_variant
    from database.models import Order, OrderItem, InventoryTransaction, Customer
    cat = make_category(db_session)
    p = make_product(db_session, cat, name="Sheet A", slug="sheet-a")
    v = make_variant(db_session, p, name="Queen", sku="Q1", stock=5)

    payload = {
        "full_name": "John Doe",
        "phone": "0771234567",
        "email": "john@example.com",
        "delivery_address": "No 1, Main St",
        "city": "Colombo",
        "payment_method": "cod",
        "items": [{"product_id": str(p.id), "variant_id": str(v.id), "quantity": 2}]
    }
    r = client.post("/api/v1/checkout", json=payload)
    assert r.status_code == 201
    body = r.json()
    assert body["order_number"].startswith("SE-")
    assert body["subtotal"] == "3980.00"
    assert len(body["items"]) == 1
    assert body["items"][0]["product_name"] == "Sheet A"
    assert body["items"][0]["variant_name"] == "Queen"

    db_session.expire_all()
    v2 = db_session.get(type(v), v.id)
    assert v2.stock_quantity == 3
    assert db_session.query(Order).count() == 1
    assert db_session.query(OrderItem).count() == 1
    txs = db_session.query(InventoryTransaction).all()
    assert len(txs) == 1
    assert txs[0].transaction_type == "order_placed"
    assert txs[0].quantity_change == -2
    cust = db_session.query(Customer).one()
    assert cust.total_orders == 1


def test_checkout_insufficient_stock(client, db_session):
    from tests.conftest import make_category, make_product, make_variant
    cat = make_category(db_session)
    p = make_product(db_session, cat)
    v = make_variant(db_session, p, stock=1)
    payload = {"full_name": "Ann", "phone": "0771234567", "delivery_address": "Main Street", "city": "Colombo", "items": [{"product_id": str(p.id), "variant_id": str(v.id), "quantity": 2}]}

    r = client.post("/api/v1/checkout", json=payload)
    assert r.status_code == 409


def test_checkout_rejects_client_price_manipulation_shape(client, db_session):
    # endpoint has no price fields; extra fields ignored by schema default; price comes from DB
    from tests.conftest import make_category, make_product, make_variant
    cat = make_category(db_session)
    p = make_product(db_session, cat)
    v = make_variant(db_session, p, stock=5)
    payload = {"full_name": "Ann", "phone": "0771234567", "delivery_address": "Main Street", "city": "Colombo", "items": [{"product_id": str(p.id), "variant_id": str(v.id), "quantity": 1, "unit_price": 1}]}

    r = client.post("/api/v1/checkout", json=payload)
    assert r.status_code == 201
    assert r.json()["items"][0]["unit_price"] == "1990.00"
