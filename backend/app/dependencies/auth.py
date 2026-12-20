from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from config.settings import settings
from database.models import AdminUser
from dependencies.db import get_db
from utils.exception_handlers import UnauthorizedError, ForbiddenError
from utils.logger import logger


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise UnauthorizedError("Missing Authorization header")
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise UnauthorizedError("Invalid Authorization header")
    return parts[1].strip()


def decode_supabase_token(token: str) -> dict[str, Any]:
    if not settings.SUPABASE_JWT_SECRET:
        logger.error("auth_config_error missing SUPABASE_JWT_SECRET")
        raise UnauthorizedError("Authentication is not configured")
    try:
        payload = jwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid token") from exc

    sub = payload.get("sub")
    if not sub:
        raise UnauthorizedError("Invalid token payload")
    aud = payload.get("aud")
    audiences = {aud} if isinstance(aud, str) else set(aud) if isinstance(aud, (list, tuple, set)) else set()
    if settings.SUPABASE_JWT_AUDIENCE not in audiences:
        logger.warning("admin_auth_denied reason=invalid_audience")
        raise UnauthorizedError("Invalid token audience")
    return payload



def get_current_user_payload(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    token = _extract_bearer_token(authorization)
    return decode_supabase_token(token)


def get_current_admin(
    payload: dict[str, Any] = Depends(get_current_user_payload),
    db: Session = Depends(get_db),
) -> AdminUser:
    user_id = payload.get("sub")
    try:
        admin_id = UUID(str(user_id))
    except Exception as exc:
        raise UnauthorizedError("Invalid user identity") from exc

    admin = db.get(AdminUser, admin_id)
    if not admin:
        logger.warning("admin_auth_denied reason=not_found user_id=%s", user_id)
        raise ForbiddenError("Admin access required")
    if not admin.is_active:
        logger.warning("admin_auth_denied reason=inactive user_id=%s", user_id)
        raise ForbiddenError("Admin account is inactive")
    return admin


def require_owner(admin: AdminUser = Depends(get_current_admin)) -> AdminUser:
    if admin.role != "owner":
        raise ForbiddenError("Owner role required")
    return admin
