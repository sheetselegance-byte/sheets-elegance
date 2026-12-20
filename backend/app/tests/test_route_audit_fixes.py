import uuid


def _checkout_payload(product, variant, **overrides):
    payload = {
        "full_name": "Jane Doe",
        "phone": "0771234567",
        "email": "jane@example.com",
        "delivery_address": "Main Street",
        "city": "Colombo",
        "items": [{"product_id": str(product.id), "variant_id": str(variant.id), "quantity": 1}],
    }
    payload.update(overrides)
    return payload


def test_public_catalog_hides_unpublished_data_and_internal_image_ids(client, db_session):
    from database.models import ProductImage
    from tests.conftest import make_category, make_product, make_variant

    active_category = make_category(db_session, name="Active", slug="active")
    inactive_category = make_category(db_session, name="Inactive", slug="inactive", is_active=False)
    product = make_product(db_session, active_category, name="Visible", slug="visible")
    hidden_category_product = make_product(db_session, inactive_category, name="Hidden Category", slug="hidden-category")
    draft_product = make_product(db_session, active_category, name="Draft", slug="draft", status="draft")

    active_variant = make_variant(db_session, product, sku="ACTIVE-SKU")
    inactive_variant = make_variant(db_session, product, name="King", sku="INACTIVE-SKU")
    inactive_variant.is_active = False

    image = ProductImage(
        id=uuid.uuid4(),
        product_id=product.id,
        imagekit_file_id="internal-file-id",
        imagekit_file_path="/internal/path.webp",
        image_url="https://example.com/image.webp",
        is_primary=True,
        display_order=0,
    )
    db_session.add_all([inactive_variant, image])
    db_session.commit()

    listing = client.get("/api/v1/products")
    assert listing.status_code == 200
    slugs = [item["slug"] for item in listing.json()["items"]]
    assert slugs == ["visible"]

    variants = client.get(f"/api/v1/products/{product.id}/variants")
    assert variants.status_code == 200
    assert [item["sku"] for item in variants.json()] == ["ACTIVE-SKU"]

    hidden_images = client.get(f"/api/v1/products/{hidden_category_product.id}/images")
    assert hidden_images.status_code == 404
    draft_images = client.get(f"/api/v1/products/{draft_product.id}/images")
    assert draft_images.status_code == 404

    detail = client.get("/api/v1/products/visible")
    assert detail.status_code == 200
    assert "imagekit_file_id" not in detail.json()["images"][0]
    assert [item["sku"] for item in detail.json()["variants"]] == ["ACTIVE-SKU"]

    public_images = client.get(f"/api/v1/products/{product.id}/images")
    assert "imagekit_file_path" not in public_images.json()[0]


def test_checkout_rejects_merged_quantity_over_limit(client, db_session):
    from tests.conftest import make_category, make_product, make_variant

    category = make_category(db_session)
    product = make_product(db_session, category)
    variant = make_variant(db_session, product)
    payload = _checkout_payload(product, variant)
    payload["items"] = [
        {"product_id": str(product.id), "variant_id": str(variant.id), "quantity": 60},
        {"product_id": str(product.id), "variant_id": str(variant.id), "quantity": 60},
    ]

    response = client.post("/api/v1/checkout", json=payload)
    assert response.status_code == 400
    assert response.json()["detail"] == "Maximum quantity per product variant is 100"


def test_order_status_transition_rules(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product, make_variant

    category = make_category(db_session)
    product = make_product(db_session, category)
    variant = make_variant(db_session, product)
    order_id = client.post("/api/v1/checkout", json=_checkout_payload(product, variant)).json()["id"]

    delivered = client.patch(f"/api/v1/admin/orders/{order_id}/status", json={"order_status": "delivered"})
    assert delivered.status_code == 200

    backwards = client.patch(f"/api/v1/admin/orders/{order_id}/status", json={"order_status": "pending"})
    assert backwards.status_code == 409
    cancel = client.patch(f"/api/v1/admin/orders/{order_id}/status", json={"order_status": "cancelled"})
    assert cancel.status_code == 409


def test_payment_transition_rules_and_note_history(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product, make_variant

    category = make_category(db_session)
    product = make_product(db_session, category)
    variant = make_variant(db_session, product)
    order_id = client.post("/api/v1/checkout", json=_checkout_payload(product, variant)).json()["id"]

    paid = client.patch(f"/api/v1/admin/orders/{order_id}/payment", json={"payment_status": "paid", "note": "Bank transfer received"})
    assert paid.status_code == 200
    assert any(item["note"] == "Bank transfer received" for item in paid.json()["status_history"])

    backwards = client.patch(f"/api/v1/admin/orders/{order_id}/payment", json={"payment_status": "pending"})
    assert backwards.status_code == 409


def test_verified_review_requires_buyer_identity(client, auth_admin, db_session):
    from database.models import Order
    from tests.conftest import make_category, make_product, make_variant

    category = make_category(db_session)
    product = make_product(db_session, category)
    variant = make_variant(db_session, product)
    checkout = client.post("/api/v1/checkout", json=_checkout_payload(product, variant))
    assert checkout.status_code == 201

    db_session.expire_all()
    order = db_session.query(Order).one()
    order.order_status = "delivered"
    db_session.commit()

    unproven = client.post(
        f"/api/v1/products/{product.id}/reviews",
        json={"customer_name": "Jane Doe", "rating": 5, "review_text": "Great sheets", "order_id": str(order.id)},
    )
    assert unproven.json()["is_verified_purchase"] is False

    proven = client.post(
        f"/api/v1/products/{product.id}/reviews",
        json={
            "customer_name": "Jane Doe",
            "rating": 5,
            "review_text": "Great sheets",
            "order_id": str(order.id),
            "customer_email": "jane@example.com",
        },
    )
    assert proven.json()["is_verified_purchase"] is True

    review_id = proven.json()["id"]
    approved = client.patch(f"/api/v1/admin/reviews/{review_id}/status", json={"moderation_status": "approved"})
    assert approved.status_code == 200

    public_review = client.get(f"/api/v1/products/{product.id}/reviews").json()["items"][0]
    assert "order_id" not in public_review


def test_customer_search_escapes_like_wildcards(client, auth_admin, db_session):
    from database.models import Customer

    db_session.add_all([
        Customer(id=uuid.uuid4(), full_name="Alpha One", phone="1111111111", phone_normalized="1111111111"),
        Customer(id=uuid.uuid4(), full_name="Beta Two", phone="2222222222", phone_normalized="2222222222"),
    ])
    db_session.commit()

    wildcard = client.get("/api/v1/admin/customers", params={"search": "%"})
    assert wildcard.status_code == 200
    assert wildcard.json()["meta"]["total"] == 0

    literal = client.get("/api/v1/admin/customers", params={"search": "Alpha"})
    assert literal.json()["meta"]["total"] == 1


def test_checkout_preserves_admin_customer_edits(client, db_session):
    from database.models import Customer
    from tests.conftest import make_category, make_product, make_variant

    db_session.add(Customer(
        id=uuid.uuid4(),
        full_name="Admin Name",
        phone="0771234567",
        phone_normalized="0771234567",
        email="admin@example.com",
    ))
    db_session.commit()
    category = make_category(db_session)
    product = make_product(db_session, category)
    variant = make_variant(db_session, product)

    response = client.post("/api/v1/checkout", json=_checkout_payload(product, variant))
    assert response.status_code == 201
    db_session.expire_all()
    customer = db_session.query(Customer).one()
    assert customer.full_name == "Admin Name"
    assert customer.email == "admin@example.com"


def test_chatbot_route_does_not_leak_internal_errors(client, monkeypatch):
    import services.chatbot_services as chatbot_services

    def fail(message, conversation_id):
        raise RuntimeError("SUPER_SECRET_INTERNAL_ERROR")

    monkeypatch.setattr(chatbot_services, "chat", fail)
    response = client.post("/api/v1/chat", json={"message": "hello"})
    assert response.status_code == 503
    assert response.json()["detail"] == "Chat service unavailable"
    assert "SUPER_SECRET_INTERNAL_ERROR" not in response.text


def test_validation_errors_do_not_echo_input(client):
    response = client.post("/api/v1/checkout", json={
        "full_name": "Jane Doe",
        "phone": "0771234567",
        "delivery_address": "Main Street",
        "city": "Colombo",
        "payment_method": "SUPER_SECRET_PAYMENT_METHOD",
        "items": [{"product_id": str(uuid.uuid4()), "quantity": 1}],
    })
    assert response.status_code == 422
    assert "SUPER_SECRET_PAYMENT_METHOD" not in response.text
    assert all("input" not in item for item in response.json()["errors"])


def test_transaction_helper_does_not_commit_outer_scope(db_session):
    from utils.db import transaction

    with db_session.begin():
        with transaction(db_session):
            pass
        assert db_session.in_transaction()


def test_admin_image_upload_rejects_unsupported_content_type(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product

    category = make_category(db_session)
    product = make_product(db_session, category)
    response = client.post(
        "/api/v1/admin/images/upload",
        data={"product_id": str(product.id)},
        files={"file": ("image.png", b"not-an-image", "text/plain")},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported image type. Allowed: JPEG, PNG, WebP"


def test_update_null_required_fields_is_validation_error(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product, make_variant

    category = make_category(db_session)
    product = make_product(db_session, category)
    variant = make_variant(db_session, product)

    product_response = client.put(f"/api/v1/admin/products/{product.id}", json={"base_price": None})
    assert product_response.status_code == 422

    variant_response = client.put(f"/api/v1/admin/variants/{variant.id}", json={"stock_quantity": None})
    assert variant_response.status_code == 422
