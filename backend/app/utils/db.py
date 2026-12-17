from __future__ import annotations

from contextlib import contextmanager
from sqlalchemy.orm import Session


@contextmanager
def transaction(db: Session):
    if db.in_transaction():
        try:
            with db.begin_nested():
                yield
        except Exception:
            db.rollback()
            raise
        db.commit()
    else:
        with db.begin():
            yield

