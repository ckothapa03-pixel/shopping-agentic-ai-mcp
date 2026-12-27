"""Central HTTP error mapping; sensitive request fields are never echoed."""

import logging
import sqlite3
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.repositories.chat_repository import ConversationConflict
from app.services.email_delivery import EmailDeliveryError

log = logging.getLogger("shopwise.api")


async def invalid_request(request, exc):
    # Never echo raw request input (passwords, OTPs, or other private fields).
    return JSONResponse({"detail": "Invalid request parameters."}, status_code=422)


async def invalid_operation(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


async def denied(request, exc):
    return JSONResponse(
        {"detail": "Resource unavailable or access denied."}, status_code=403
    )


async def database_error(request, exc):
    log.warning("database operation failed: %s", type(exc).__name__)
    return JSONResponse(
        {"detail": "Database operation could not complete."}, status_code=503
    )


async def email_error(request, exc):
    return JSONResponse(
        {"detail": "Email delivery is not configured or unavailable."}, status_code=503
    )


async def stale_conversation(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


def register_error_handlers(app: FastAPI) -> None:
    for exc_type, handler in (
        (RequestValidationError, invalid_request),
        (ValueError, invalid_operation),
        (PermissionError, denied),
        (sqlite3.Error, database_error),
        (EmailDeliveryError, email_error),
        (ConversationConflict, stale_conversation),
    ):
        app.add_exception_handler(exc_type, handler)
