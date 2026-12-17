import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Column, Table, create_engine, event
from sqlalchemy.sql.schema import CallableColumnDefault

from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.ext.compiler import compiles

@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"

@compiles(PGUUID, "sqlite")
def _compile_uuid_sqlite(type_, compiler, **kw):
    return "CHAR(36)"


os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret")
os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("IMAGEKIT_PUBLIC_KEY", "pub")
os.environ.setdefault("IMAGEKIT_PRIVATE_KEY", "priv")
os.environ.setdefault("IMAGEKIT_URL_ENDPOINT", "https://ik.imagekit.io/test")

from database.models import Base, Category, Product, ProductVariant, AdminUser  # noqa: E402
import database.connection as db_connection  # noqa: E402
from main import app  # noqa: E402
from dependencies.db import get_db  # noqa: E402
from dependencies.auth import get_current_user_payload  # noqa: E402

if "auth.users" not in Base.metadata.tables:
    AUTH_USERS = Table("users", Base.metadata, Column("id", PGUUID(as_uuid=True), primary_key=True), schema="auth")


def _patch_metadata_for_sqlite():

    from sqlalchemy import ForeignKeyConstraint
    for table in Base.metadata.tables.values():

        for c in list(table.constraints):
            if isinstance(c, ForeignKeyConstraint):
                refs = [str(getattr(el, "target_fullname", "") or "") for el in c.elements]
                if any(r.startswith("auth.") for r in refs):
                    table.constraints.discard(c)
        for col in table.columns:
            for fk in list(col.foreign_keys):
                if str(getattr(fk, "target_fullname", "")).startswith("auth."):
                    col.foreign_keys.discard(fk)

            if col.server_default is not None:
                arg = getattr(col.server_default, "arg", None)
                txt = str(getattr(arg, "text", arg))
                if "gen_random_uuid" in txt or "now()" in txt or "::jsonb" in txt or "true" in txt.lower() or "false" in txt.lower() or "'{}'" in txt:
                    col.server_default = None
            if col.name == "id" and col.default is None:
                col.default = CallableColumnDefault(uuid.uuid4)
            if col.name in ("created_at", "updated_at"):
                col.default = CallableColumnDefault(lambda: datetime.now(timezone.utc))
                col.onupdate = CallableColumnDefault(lambda: datetime.now(timezone.utc))
            if col.name == "attributes" and col.default is None:
                col.default = CallableColumnDefault(dict)

            defaults = {
                "is_active": lambda: True,
                "best_seller": lambda: False,
                "new_arrival": lambda: False,
                "is_featured": lambda: False,
                "is_primary": lambda: False,
                "is_verified_purchase": lambda: False,
                "total_orders": lambda: 0,
                "stock_quantity": lambda: 0,
                "display_order": lambda: 0,
                "low_stock_threshold": lambda: 5,
                "total_spent": lambda: Decimal("0"),
                "discount_amount": lambda: Decimal("0"),
                "shipping_amount": lambda: Decimal("0"),
                "payment_method": lambda: "cod",
                "payment_status": lambda: "pending",
                "order_status": lambda: "pending",
                "moderation_status": lambda: "pending",
                "role": lambda: "admin",
            }
            if col.name in defaults and col.default is None:
                col.default = CallableColumnDefault(defaults[col.name])
            if col.name == "status" and col.default is None and table.name == "contact_messages":
                col.default = CallableColumnDefault(lambda: "new")
            if col.name == "status" and col.default is None and table.name == "products":
                col.default = CallableColumnDefault(lambda: "draft")



_patch_metadata_for_sqlite()


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("ATTACH DATABASE ':memory:' AS auth")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)


    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        db_session.rollback()
        try:
            yield db_session
        finally:
            db_session.rollback()


    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[db_connection.get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_user(db_session):
    admin = AdminUser(id=uuid.uuid4(), name="Admin", email="admin@example.com", role="admin", is_active=True)
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


@pytest.fixture()
def auth_admin(client, admin_user):
    from dependencies.auth import get_current_admin as real_admin_dep

    app.dependency_overrides[get_current_user_payload] = lambda: {"sub": str(admin_user.id), "aud": "authenticated"}
    app.dependency_overrides[real_admin_dep] = lambda: admin_user
    yield admin_user


def make_category(db_session, name="Bed Sheets", slug="bed-sheets", is_active=True):
    cat = Category(id=uuid.uuid4(), name=name, slug=slug, is_active=is_active)
    db_session.add(cat)
    db_session.commit()
    db_session.refresh(cat)
    return cat


def make_product(db_session, category, name="Cotton Sheet", slug="cotton-sheet", status="published", price=Decimal("1990.00")):
    p = Product(
        id=uuid.uuid4(),
        category_id=category.id,
        product_name=name,
        slug=slug,
        short_description="Soft",
        base_price=price,
        sale_price=None,
        attributes={"thread_count": 300},
        status=status,
        best_seller=False,
        new_arrival=False,
        is_featured=False,
    )
    db_session.add(p)
    db_session.commit()
    db_session.refresh(p)
    return p


def make_variant(db_session, product, name="Queen", sku="SKU-Q", price=Decimal("1990.00"), stock=10):
    v = ProductVariant(
        id=uuid.uuid4(),
        product_id=product.id,
        variant_name=name,
        sku=sku,
        price=price,
        stock_quantity=stock,
        low_stock_threshold=2,
        is_active=True,
    )
    db_session.add(v)
    db_session.commit()
    db_session.refresh(v)
    return v
