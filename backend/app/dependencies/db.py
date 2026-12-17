from typing import Generator
from sqlalchemy.orm import Session
from database.connection import SessionLocal, get_db as _get_db


def get_db() -> Generator[Session, None, None]:
    # Re-export canonical DB dependency
    yield from _get_db()
