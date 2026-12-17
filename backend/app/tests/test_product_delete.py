def test_product_delete_blocked_when_order_history(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product, make_variant
    cat = make_category(db_session); p = make_product(db_session, cat); v = make_variant(db_session, p, stock=5)
    payload = {"full_name": "Jane", "phone": "0771234567", "delivery_address": "Main Street", "city": "Colombo", "items": [{"product_id": str(p.id), "variant_id": str(v.id), "quantity": 1}]}
    r = client.post("/api/v1/checkout", json=payload)
    assert r.status_code == 201
    d = client.delete(f"/api/v1/admin/products/{p.id}")
    assert d.status_code == 409


def test_product_delete_cleans_imagekit_when_no_history(client, auth_admin, db_session, monkeypatch):
    from tests.conftest import make_category, make_product
    from database.models import ProductImage
    cat = make_category(db_session); p = make_product(db_session, cat, status='draft')
    img = ProductImage(id=__import__('uuid').uuid4(), product_id=p.id, imagekit_file_id='ik1', imagekit_file_path='/p.webp', image_url='https://ik/p.webp', is_primary=True, display_order=0)
    db_session.add(img); db_session.commit()

    called = []
    def fake_delete(file_id):
        called.append(file_id)
    monkeypatch.setattr('services.product_service.imagekit_service.delete_file', fake_delete)

    r = client.delete(f"/api/v1/admin/products/{p.id}")
    assert r.status_code == 200
    assert called == ['ik1']
