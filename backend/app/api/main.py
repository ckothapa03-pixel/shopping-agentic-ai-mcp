"""Shopwise API composition root."""

from contextlib import asynccontextmanager
import os
import sqlite3

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from app.api import chat
from app.api.errors import register_error_handlers
from app.api.routes import accounts, addresses, cart, catalog, orders
from app.core.observability import configure_logging
from app.migrations import schema

VERSION = "0.5.0"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    if os.getenv("SHOPWISE_ENV", "development") != "development":
        raise RuntimeError("Public production deployment has not been approved.")
    if not os.getenv("SHOPWISE_DB_PATH") or not os.getenv("SHOPPING_AUTH_DB"):
        raise RuntimeError("Explicit V2 database paths are required. Use tools/start_local.py.")
    schema.verify()
    yield


async def safety(request: Request, call_next):
    # No CORS enabled. The custom header forces preflight for cross-origin writes.
    if (
        request.method not in SAFE_METHODS
        and request.headers.get("X-Shopwise-Request") != "1"
    ):
        response = JSONResponse(
            {"detail": "Missing request verification header."}, status_code=403
        )
    else:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def health():
    return {"status": "ok", "version": VERSION}


def ready():
    try:
        schema.verify()
    except (RuntimeError, OSError, sqlite3.Error):
        raise HTTPException(503, "Database not ready.") from None
    return {"status": "ready"}


def create_app() -> FastAPI:
    app = FastAPI(title="Shopwise Commerce API", version=VERSION, lifespan=lifespan)
    app.middleware("http")(safety)
    register_error_handlers(app)
    app.add_api_route("/health", health, methods=["GET"], tags=["Health"])
    app.add_api_route("/ready", ready, methods=["GET"], tags=["Health"])
    for router, tag in (
        (accounts.router, "Accounts"),
        (addresses.router, "Addresses"),
        (catalog.router, "Catalog"),
        (cart.router, "Cart"),
        (orders.router, "Orders"),
        (chat.router, "Assistant"),
    ):
        app.include_router(router, tags=[tag])
    return app


app = create_app()
