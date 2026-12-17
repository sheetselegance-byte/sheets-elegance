import sys
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from database import connection


@pytest.mark.parametrize(
    ("raw_url", "expected_url"),
    [
        (
            "postgresql+psycopg://user:pass@localhost:5432/db",
            "postgresql+psycopg://user:pass@localhost:5432/db",
        ),
        (
            "postgresql://user:pass@localhost:5432/db",
            "postgresql+psycopg://user:pass@localhost:5432/db",
        ),
        (
            "postgres://user:pass@localhost:5432/db",
            "postgresql+psycopg://user:pass@localhost:5432/db",
        ),
        (
            "postgresql://user:hE&TA2GAN49LWu&@host:6543/postgres",
            "postgresql+psycopg://user:hE%26TA2GAN49LWu%26@host:6543/postgres",
        ),
        (
            "postgresql://user:p%40ss@host:5432/db",
            "postgresql+psycopg://user:p%40ss@host:5432/db",
        ),
        (
            "postgresql://user:p@ss@host:5432/db",
            "postgresql+psycopg://user:p%40ss@host:5432/db",
        ),
        (
            "postgresql://user+tag:pass@host:5432/db",
            "postgresql+psycopg://user%2Btag:pass@host:5432/db",
        ),
        (
            "  postgres://user:pass@host/db  ",
            "postgresql+psycopg://user:pass@host/db",
        ),
        ("postgresql://user@host/db", "postgresql://user@host/db"),
        ("postgresql://host/db", "postgresql://host/db"),
        ("sqlite:///local.db", "sqlite:///local.db"),
    ],
)
def test_normalize_database_url(raw_url, expected_url):
    assert connection.normalize_database_url(raw_url) == expected_url


@pytest.mark.parametrize(
    ("url", "expected_url"),
    [
        ("postgresql+psycopg://user:pass@host/db", "postgresql://user:pass@host/db"),
        ("postgresql://user:pass@host/db", "postgresql://user:pass@host/db"),
        ("postgres://user:pass@host/db", "postgresql://user:pass@host/db"),
        ("sqlite:///local.db", "sqlite:///local.db"),
    ],
)
def test_get_psycopg_url(url, expected_url):
    assert connection.get_psycopg_url(url) == expected_url


def test_get_psycopg_url_defaults_to_configured_database_url():
    assert connection.get_psycopg_url() == connection.get_psycopg_url(connection.DATABASE_URL)
    assert connection.get_psycopg_url().startswith("postgresql://")


def test_engine_uses_normalized_database_url():
    normalized_url = connection.normalize_database_url(connection.DATABASE_URL)

    assert connection.engine.url.drivername == "postgresql+psycopg"
    assert connection.engine.url.render_as_string(
        hide_password=True
    ) == make_url(normalized_url).render_as_string(hide_password=True)


def test_engine_pool_settings():
    pool = connection.engine.pool

    assert connection.engine.echo is False
    assert pool.__class__.__name__ == "QueuePool"
    assert pool._pool.maxsize == 5
    assert pool._max_overflow == 5
    assert pool._pre_ping is True


def test_session_factory_configuration():
    with connection.SessionLocal() as session:
        assert session.bind is connection.engine
        assert session.autoflush is False
        assert session.expire_on_commit is False


@pytest.fixture
def tracked_sessions(monkeypatch):
    sessions = []

    class TrackedSession:
        def __init__(self):
            self.closed = False
            sessions.append(self)

        def close(self):
            self.closed = True

    monkeypatch.setattr(connection, "SessionLocal", TrackedSession)
    return sessions


def test_get_db_yields_session_and_closes_it(tracked_sessions):
    generator = connection.get_db()

    session = next(generator)

    assert session is tracked_sessions[0]
    assert session.closed is False

    with pytest.raises(StopIteration):
        next(generator)

    assert session.closed is True


def test_get_db_closes_session_when_generator_is_closed(tracked_sessions):
    generator = connection.get_db()

    session = next(generator)
    generator.close()

    assert session is tracked_sessions[0]
    assert session.closed is True


def test_live_engine_connects_through_transaction_pooler():
    with connection.engine.connect() as db_connection:
        assert db_connection.execute(text("SELECT 1")).scalar() == 1


def test_live_configured_uri_is_supabase_transaction_pooler():
    assert connection.engine.url.host.endswith(".pooler.supabase.com")
    assert connection.engine.url.port == 6543


def test_live_session_executes_query():
    with connection.SessionLocal() as session:
        assert session.execute(text("SELECT 1")).scalar() == 1


def test_live_get_db_session_executes_query():
    generator = connection.get_db()
    session = next(generator)

    try:
        assert isinstance(session, Session)
        assert session.execute(text("SELECT 1")).scalar() == 1
    finally:
        generator.close()
