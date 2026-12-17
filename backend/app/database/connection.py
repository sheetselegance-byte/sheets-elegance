import os
from urllib.parse import quote, unquote

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from .env")


def get_psycopg_url(url: str | None = None) -> str:
    """Return a libpq-compatible URI without the SQLAlchemy driver suffix."""

    normalized = normalize_database_url(url or DATABASE_URL)

    if normalized.startswith("postgresql+psycopg://"):
        return "postgresql://" + normalized[len("postgresql+psycopg://"):]

    return normalized


def normalize_database_url(url: str) -> str:
    """Normalize the scheme and URL-encode PostgreSQL credentials."""

    url = url.strip()

    if url.startswith("postgresql+psycopg://"):
        scheme, rest = url.split("://", 1)
    elif url.startswith("postgresql://"):
        scheme, rest = url.split("://", 1)
        scheme = "postgresql+psycopg"
    elif url.startswith("postgres://"):
        scheme, rest = url.split("://", 1)
        scheme = "postgresql+psycopg"
    else:
        return url

    userinfo, separator, host_and_database = rest.rpartition("@")
    if not separator:
        return url

    username, colon, password = userinfo.partition(":")
    if not colon:
        return url

    return (
        f"{scheme}://{quote(username, safe='')}:{quote(unquote(password), safe='')}"
        f"@{host_and_database}"
    )


def _engine_kwargs(url: str) -> dict:
    kwargs = {"pool_pre_ping": True, "echo": False}
    if url.startswith("sqlite"):
        # Needed for SQLite when used in tests/threads
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = 5
        kwargs["max_overflow"] = 5
    return kwargs


_normalized_url = normalize_database_url(DATABASE_URL)
engine = create_engine(_normalized_url, **_engine_kwargs(_normalized_url))

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    """Create and close a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
