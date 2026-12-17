from decimal import Decimal


def test_public_products_only_published(client, db_session):
    from tests.conftest import make_category, make_product
    cat = make_category(db_session)
    make_product(db_session, cat, name="P1", slug="p1", status="published")
    make_product(db_session, cat, name="P2", slug="p2", status="draft")

    r = client.get("/api/v1/products")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 1
    assert items[0]["slug"] == "p1"


def test_admin_create_product_and_duplicate_slug(client, auth_admin, db_session):
    from tests.conftest import make_category
    cat = make_category(db_session)
    payload = {
        "category_id": str(cat.id),
        "product_name": "Cotton Sheet",
        "slug": "cotton-sheet",
        "base_price": "1990.00",
        "status": "draft",
        "attributes": {"size": "Queen"}
    }
    r = client.post("/api/v1/admin/products", json=payload)
    assert r.status_code == 201
    assert r.json()["slug"] == "cotton-sheet"

    r2 = client.post("/api/v1/admin/products", json=payload)
    assert r2.status_code == 409


def test_admin_product_invalid_category(client, auth_admin):
    payload = {
        "category_id": "00000000-0000-0000-0000-000000000000",
        "product_name": "Invalid Category Product",
        "slug": "invalid-category-product",

        "base_price": "100.00",
        "status": "draft",
        "attributes": {}
    }
    r = client.post("/api/v1/admin/products", json=payload)
    assert r.status_code == 400
