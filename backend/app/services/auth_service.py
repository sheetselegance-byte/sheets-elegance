from __future__ import annotations

from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import select

from database.models import AdminUser
from utils.exception_handlers import ForbiddenError, UnauthorizedError
from utils.logger import logger


# This module is intentionally small; dependencies/auth.py contains the real logic.
# Kept for clarity if extended later.
