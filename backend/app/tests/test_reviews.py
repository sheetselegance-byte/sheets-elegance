def test_review_submit_and_moderation(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product
    cat = make_category(db_session); p = make_product(db_session, cat, status="published")

    r = client.post(f"/api/v1/products/{p.id}/reviews", json={"customer_name":"Ann","rating":5,"review_text":"Great"})
    assert r.status_code == 201
    review_id = r.json()["id"]
    assert r.json()["moderation_status"] == "pending"

    # public only sees approved
    r2 = client.get(f"/api/v1/products/{p.id}/reviews")
    assert r2.status_code == 200
    assert r2.json()["meta"]["total"] == 0

    r3 = client.patch(f"/api/v1/admin/reviews/{review_id}/status", json={"moderation_status":"approved"})
    assert r3.status_code == 200
    r4 = client.get(f"/api/v1/products/{p.id}/reviews")
    assert r4.json()["meta"]["total"] == 1
