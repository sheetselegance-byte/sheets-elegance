import io
from PIL import Image


def _img_bytes(fmt="PNG", size=(100,100), color=(255,0,0)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format=fmt)
    return buf.getvalue()


def test_image_upload_validation_and_create(client, auth_admin, db_session, monkeypatch):
    from tests.conftest import make_category, make_product
    cat = make_category(db_session)
    p = make_product(db_session, cat)

    calls = {}

    def fake_upload(*, file_bytes, file_name, folder, tags=None):
        calls["upload"] = {"size": len(file_bytes), "file_name": file_name, "folder": folder}
        return {"file_id": "ik_1", "file_path": "/sheets-elegance/products/a.webp", "url": "https://ik.test/a.webp"}

    monkeypatch.setattr("services.image_service.imagekit_service.upload_image", fake_upload)

    files = {"file": ("photo.png", _img_bytes("PNG"), "image/png")}
    data = {"product_id": str(p.id), "alt_text": "front", "is_primary": "true"}
    r = client.post("/api/v1/admin/images/upload", data=data, files=files)
    assert r.status_code == 201
    body = r.json()
    assert body["imagekit_file_id"] == "ik_1"
    assert body["is_primary"] is True
    assert calls["upload"]["folder"] == "/sheets-elegance/products"


def test_image_upload_rejects_bad_format(client, auth_admin, db_session):
    from tests.conftest import make_category, make_product
    cat = make_category(db_session)
    p = make_product(db_session, cat)
    files = {"file": ("bad.txt", b"not an image", "text/plain")}
    data = {"product_id": str(p.id)}
    r = client.post("/api/v1/admin/images/upload", data=data, files=files)
    assert r.status_code == 400


def test_image_delete_calls_imagekit(client, auth_admin, db_session, monkeypatch):
    from tests.conftest import make_category, make_product
    from database.models import ProductImage
    cat = make_category(db_session)
    p = make_product(db_session, cat)
    img = ProductImage(id=__import__('uuid').uuid4(), product_id=p.id, imagekit_file_id="ik_del", imagekit_file_path="/p.webp", image_url="https://ik.test/p.webp", is_primary=False, display_order=0)
    db_session.add(img)
    db_session.commit()

    called = {}
    def fake_delete(file_id):
        called["file_id"] = file_id
    monkeypatch.setattr("services.image_service.imagekit_service.delete_file", fake_delete)

    r = client.delete(f"/api/v1/admin/images/{img.id}")
    assert r.status_code == 200
    assert called["file_id"] == "ik_del"
    assert db_session.get(ProductImage, img.id) is None
