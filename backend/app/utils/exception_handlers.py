import sys
import logging
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from utils.logger import logger
from utils.exception import MyException, error_message_detail


class AppException(Exception):
    def __init__(self, message: str, status_code: int = 400, details: dict | None = None):
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class NotFoundError(AppException):
    def __init__(self, message: str = "Resource not found"):
        super().__init__(message, status_code=404)


class UnauthorizedError(AppException):
    def __init__(self, message: str = "Unauthorized"):
        super().__init__(message, status_code=401)


class ForbiddenError(AppException):
    def __init__(self, message: str = "Forbidden"):
        super().__init__(message, status_code=403)


class ConflictError(AppException):
    def __init__(self, message: str = "Conflict"):
        super().__init__(message, status_code=409)


class BadRequestError(AppException):
    def __init__(self, message: str = "Bad request", details: dict | None = None):
        super().__init__(message, status_code=400, details=details)


def _safe_detail(exc: Exception) -> str:
    # Avoid leaking internals; log full detail server-side.
    return "An internal error occurred."


async def app_exception_handler(request: Request, exc: AppException):
    logger.warning("app_error path=%s method=%s status=%s message=%s", request.url.path, request.method, exc.status_code, exc.message)
    payload = {"detail": exc.message}
    if exc.details:
        payload["errors"] = exc.details
    return JSONResponse(status_code=exc.status_code, content=payload)


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    logger.warning("http_error path=%s method=%s status=%s detail=%s", request.url.path, request.method, exc.status_code, exc.detail)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


def _sanitized_validation_errors(errors: list[dict]) -> list[dict]:
    sanitized = []
    for error in errors:
        sanitized.append({
            "loc": list(error.get("loc", [])),
            "type": error.get("type"),
            "msg": error.get("msg"),
        })
    return sanitized


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = _sanitized_validation_errors(exc.errors())
    logger.warning("validation_error path=%s method=%s fields=%s", request.url.path, request.method, [e["loc"] for e in errors])
    return JSONResponse(status_code=422, content={"detail": "Validation error", "errors": errors})



async def integrity_error_handler(request: Request, exc: IntegrityError):
    logger.exception("db_integrity_error path=%s method=%s", request.url.path, request.method)
    msg = "Database constraint violation."
    # safe common cases
    raw = str(getattr(exc, "orig", exc)).lower()
    if "unique" in raw or "duplicate" in raw:
        msg = "Resource already exists."
    elif "foreign key" in raw:
        msg = "Related resource constraint failed."
    return JSONResponse(status_code=409, content={"detail": msg})


async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError):
    logger.exception("db_error path=%s method=%s", request.url.path, request.method)
    return JSONResponse(status_code=500, content={"detail": "Database error."})


async def my_exception_handler(request: Request, exc: MyException):
    # MyException already logged formatted message
    logger.error("my_exception path=%s method=%s message=%s", request.url.path, request.method, str(exc))
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


async def unhandled_exception_handler(request: Request, exc: Exception):
    try:
        # Use existing utility for detailed server-side log
        error_message_detail(exc, sys)
    except Exception:
        logger.exception("unhandled_error path=%s method=%s", request.url.path, request.method)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


def register_exception_handlers(app):
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(IntegrityError, integrity_error_handler)
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_error_handler)
    app.add_exception_handler(MyException, my_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
