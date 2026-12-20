from __future__ import annotations

from contextlib import contextmanager
from sqlalchemy.orm import Session


@contextmanager
def transaction(db: Session):
    if db.in_transaction():
        with db.begin_nested():
            yield
    else:
        with db.begin():
            yield

