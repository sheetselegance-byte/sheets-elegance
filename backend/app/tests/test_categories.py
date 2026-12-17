def test_public_list_categories_only_active(client, db_session):
    from tests.conftest import make_category
    make_category(db_session, name="Active", slug="active", is_active=True)
    make_category(db_session, name="Hidden", slug="hidden", is_active=False)

    r = client.get("/api/v1/categories")
    assert r.status_code == 200
    body = r.json()
    assert body["meta"]["total"] == 1
    assert body["items"][0]["slug"] == "active"


def test_admin_create_and_duplicate_slug(client, auth_admin):
    payload = {"name": "Bed Sheets", "slug": "bed-sheets", "is_active": True}
    r = client.post("/api/v1/admin/categories", json=payload)
    assert r.status_code == 201
    r2 = client.post("/api/v1/admin/categories", json=payload)
    assert r2.status_code == 409


def test_admin_category_invalid_id(client, auth_admin):
    r = client.put("/api/v1/admin/categories/00000000-0000-0000-0000-000000000000", json={"name":"Missing"})

    assert r.status_code == 404
