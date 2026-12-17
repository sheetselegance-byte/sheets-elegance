import uuid
from decimal import Decimal

import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from database.models import Category, Product, ProductImage, ProductVariant
from services import chatbot_tools
from services.chatbot_tools import (
    catalog_tools,
    check_product_availability,
    get_categories,
    get_featured_products,
    get_product_details,
    search_products,
)


@pytest.fixture()
def tool_db(db_session, monkeypatch):
    bind = db_session.get_bind()

    def factory():
        return sessionmaker(bind=bind, autoflush=False, expire_on_commit=False)()

    monkeypatch.setattr(chatbot_tools, "SessionLocal", factory)
    return db_session


def add_image(db, product, *, primary=True, order=0, variant_id=None, name="sheet"):
    img = ProductImage(
        id=uuid.uuid4(),
        product_id=product.id,
        variant_id=variant_id,
        imagekit_file_id=f"ik-{uuid.uuid4()}",
        imagekit_file_path=f"/catalogue/{name}-{uuid.uuid4()}.webp",
        image_url=f"https://ik.imagekit.io/test/{name}-{uuid.uuid4()}.webp",
        alt_text=name,
        is_primary=primary,
        display_order=order,
    )
    db.add(img)
    db.commit()
    db.refresh(img)
    return img


def enrich_product(db, product, **updates):
    for key, value in updates.items():
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    return product


def add_variant(db, product, *, size=None, colour=None, stock=5, threshold=5, active=True, name=None, price=None):
    v = ProductVariant(
        id=uuid.uuid4(),
        product_id=product.id,
        variant_name=name or " / ".join(filter(None, [size, colour])) or "Standard",
        size_label=size,
        color_name=colour,
        sku=f"SKU-{uuid.uuid4()}",
        price=price or Decimal("1990.00"),
        sale_price=None,
        stock_quantity=stock,
        low_stock_threshold=threshold,
        is_active=active,
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return v


def test_catalog_tools_exports_all_five_tools():
    assert [t.name for t in catalog_tools] == [
        "get_categories",
        "search_products",
        "get_product_details",
        "check_product_availability",
        "get_featured_products",
    ]


def test_get_categories_returns_only_active_categories(tool_db):
    from tests.conftest import make_category

    active = make_category(tool_db, name="Bedsheets", slug="bedsheets", is_active=True)
    make_category(tool_db, name="Hidden", slug="hidden", is_active=False)

    result = get_categories.invoke({})

    assert result == [{"category_id": str(active.id), "name": "Bedsheets", "slug": "bedsheets"}]


def test_search_products_by_name(tool_db):
    from tests.conftest import make_category, make_product

    cat = make_category(tool_db)
    p = make_product(tool_db, cat, name="Floral Cotton Bed Sheet", slug="floral-cotton-sheet")
    enrich_product(tool_db, p, full_description="Soft cotton floral design", material="Cotton")
    make_product(tool_db, cat, name="Plain Pillow", slug="plain-pillow", status="draft")

    result = search_products.invoke({"keyword": "floral"})

    assert len(result) == 1
    assert result[0]["product_id"] == str(p.id)
    assert result[0]["name"] == "Floral Cotton Bed Sheet"
    assert result[0]["base_price_pkr"] == "1990.00"
    assert result[0]["primary_image_url"] is None


def test_search_products_by_category(tool_db):
    from tests.conftest import make_category, make_product

    bedsheets = make_category(tool_db, name="Bedsheets", slug="bedsheets")
    towels = make_category(tool_db, name="Towels", slug="towels")
    p = make_product(tool_db, bedsheets, name="Queen Sheet", slug="queen-sheet")
    make_product(tool_db, towels, name="Bath Towel", slug="bath-towel")

    result = search_products.invoke({"category_name": "Bedsheets"})

    assert [item["product_id"] for item in result] == [str(p.id)]
    assert result[0]["category_name"] == "Bedsheets"


def test_search_products_excludes_unpublished_and_inactive_categories(tool_db):
    from tests.conftest import make_category, make_product

    active = make_category(tool_db, name="Bedsheets", slug="bedsheets")
    inactive = make_category(tool_db, name="Archived", slug="archived", is_active=False)
    make_product(tool_db, active, name="Draft Sheet", slug="draft-sheet", status="draft")
    make_product(tool_db, active, name="Archived Sheet", slug="archived-sheet", status="archived")
    make_product(tool_db, inactive, name="Hidden Sheet", slug="hidden-sheet", status="published")

    assert search_products.invoke({"keyword": "sheet"}) == []


def test_product_details_include_active_variants_and_images(tool_db):
    from tests.conftest import make_category, make_product

    cat = make_category(tool_db, name="Bedsheets", slug="bedsheets")
    p = make_product(tool_db, cat, name="Floral Sheet", slug="floral-sheet")
    enrich_product(
        tool_db,
        p,
        full_description="A detailed floral sheet",
        care_instructions="Machine wash cold",
        material="Cotton",
        attributes={"thread_count": 400, "design": "floral"},
    )
    king = add_variant(tool_db, p, size="King", colour="Blue", stock=10, threshold=3)
    add_variant(tool_db, p, size="Queen", colour="Pink", stock=2, threshold=5)
    add_variant(tool_db, p, size="Disabled", colour="Red", stock=50, threshold=5, active=False)
    primary = add_image(tool_db, p, primary=True, order=0, name="primary")
    other = add_image(tool_db, p, primary=False, order=1, name="other")

    detail = get_product_details.invoke({"product_ref": p.slug})

    assert detail["found"] is True
    assert detail["name"] == "Floral Sheet"
    assert detail["category"] == "Bedsheets"
    assert detail["full_description"] == "A detailed floral sheet"
    assert detail["care_instructions"] == "Machine wash cold"
    assert detail["material"] == "Cotton"
    assert detail["attributes"] == {"thread_count": 400, "design": "floral"}
    assert detail["primary_image_url"] == primary.image_url
    assert [img["image_url"] for img in detail["images"]] == [primary.image_url, other.image_url]
    assert {v["variant_id"] for v in detail["variants"]} == {str(king.id), str(detail["variants"][1]["variant_id"])}
    assert len(detail["variants"]) == 2
    assert {v["size"] for v in detail["variants"]} == {"King", "Queen"}


def test_product_details_handle_no_image_and_unpublished_product(tool_db):
    from tests.conftest import make_category, make_product

    cat = make_category(tool_db)
    hidden = make_product(tool_db, cat, name="Hidden", slug="hidden", status="draft")
    visible = make_product(tool_db, cat, name="Visible", slug="visible")

    detail = get_product_details.invoke({"product_ref": str(visible.id)})
    assert detail["found"] is True
    assert detail["primary_image_url"] is None
    assert detail["images"] == []
    assert detail["variants"] == []

    hidden_detail = get_product_details.invoke({"product_ref": hidden.slug})
    assert hidden_detail == {"found": False, "message": "No published product found for that reference."}


def test_variants_and_stock_availability_cases(tool_db):
    from tests.conftest import make_category, make_product

    cat = make_category(tool_db)
    p = make_product(tool_db, cat, name="Size Sheet", slug="size-sheet")
    add_variant(tool_db, p, size="King", colour="Blue", stock=10, threshold=3)
    add_variant(tool_db, p, size="Super King", colour="Blue", stock=3, threshold=5)
    add_variant(tool_db, p, size="Twin", colour="Blue", stock=0, threshold=5)
    add_variant(tool_db, p, size="Inactive", colour="Blue", stock=50, threshold=5, active=False)

    available = check_product_availability.invoke({"product_ref": p.slug, "size": "King", "colour": "Blue"})
    assert available["found"] is True
    assert available["matches"][0]["availability"] == "available"
    assert available["matches"][0]["stock_quantity"] == 10

    low = check_product_availability.invoke({"product_ref": p.slug, "size": "Super King", "colour": "Blue"})
    assert low["matches"][0]["availability"] == "low_stock"
    assert low["matches"][0]["stock_quantity"] == 3

    out = check_product_availability.invoke({"product_ref": p.slug, "size": "Twin", "colour": "Blue"})
    assert out["matches"][0]["availability"] == "out_of_stock"
    assert out["matches"][0]["stock_quantity"] == 0

    inactive = check_product_availability.invoke({"product_ref": p.slug, "size": "Inactive", "colour": "Blue"})
    assert inactive["found"] is False
    assert "No matching active variant" in inactive["message"]

    no_match = check_product_availability.invoke({"product_ref": p.slug, "size": "Unknown", "colour": "Blue"})
    assert no_match["found"] is False


def test_search_returns_empty_results(tool_db):
    result = search_products.invoke({"keyword": "nothing-matches-this"})
    assert result == []


def test_featured_best_seller_and_new_arrival_tools(tool_db):
    from tests.conftest import make_category, make_product

    cat = make_category(tool_db)
    featured = make_product(tool_db, cat, name="Featured Sheet", slug="featured-sheet")
    enrich_product(tool_db, featured, is_featured=True)
    best = make_product(tool_db, cat, name="Best Sheet", slug="best-sheet")
    enrich_product(tool_db, best, best_seller=True)
    new = make_product(tool_db, cat, name="New Sheet", slug="new-sheet")
    enrich_product(tool_db, new, new_arrival=True)
    add_image(tool_db, featured, primary=True)

    featured_result = get_featured_products.invoke({"product_type": "featured", "limit": 10})
    best_result = get_featured_products.invoke({"product_type": "best_seller", "limit": 10})
    new_result = get_featured_products.invoke({"product_type": "new_arrival", "limit": 10})

    assert [item["name"] for item in featured_result] == ["Featured Sheet"]
    assert [item["name"] for item in best_result] == ["Best Sheet"]
    assert [item["name"] for item in new_result] == ["New Sheet"]
    assert featured_result[0]["primary_image_url"].startswith("https://ik.imagekit.io/test/")
    assert get_featured_products.invoke({"product_type": "invalid", "limit": 10})[0]["error"].startswith("Invalid product_type")


def test_database_errors_are_handled(monkeypatch):
    def broken_session():
        raise SQLAlchemyError("db unavailable")

    monkeypatch.setattr(chatbot_tools, "SessionLocal", broken_session)

    assert get_categories.invoke({}) == [{"error": "Unable to fetch categories right now."}]
    assert search_products.invoke({"keyword": "sheet"}) == [{"error": "Unable to search products right now."}]
    assert "error" in get_product_details.invoke({"product_ref": "x"})
    assert "error" in check_product_availability.invoke({"product_ref": "x"})
    assert get_featured_products.invoke({"product_type": "featured"}) == [{"error": "Unable to fetch featured products right now."}]
