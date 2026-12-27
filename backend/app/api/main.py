"""Shopwise V2 commerce API (local development milestone)."""
from contextlib import asynccontextmanager
import logging
import os
import sqlite3
from typing import Annotated
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.migrations import schema
from app.services.email_delivery import EmailDeliveryError

log=logging.getLogger("shopwise.api")
@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("SHOPWISE_ENV","development")!="development":
        raise RuntimeError("This milestone supports local development only; production release is not approved.")
    if not os.getenv("SHOPWISE_DB_PATH") or not os.getenv("SHOPPING_AUTH_DB"):
        raise RuntimeError("Explicit V2 database paths are required. Use run_local.py.")
    schema.verify()
    yield

def mutation_header(request: Request, x_shopwise_request: Annotated[str | None, Header()] = None):
    if request.method not in {"GET", "HEAD", "OPTIONS"} and x_shopwise_request != "1":
        raise HTTPException(403, "Missing request verification header.")

app=FastAPI(title="Shopwise V2 Commerce API",version="0.4.0",lifespan=lifespan,
            dependencies=[Depends(mutation_header)])

@app.middleware("http")
async def safety(request:Request,call_next):
    # No CORS enabled. Custom header forces preflight for cross-origin mutations.
    if request.method not in {"GET","HEAD","OPTIONS"} and request.headers.get("X-Shopwise-Request")!="1":
        return JSONResponse({"detail":"Missing request verification header."},status_code=403)
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    response.headers["X-Content-Type-Options"]="nosniff"
    return response

@app.exception_handler(RequestValidationError)
async def invalid_request(request,exc):
    # Never echo raw request input (passwords, OTPs, or other private fields).
    return JSONResponse({"detail":"Invalid request parameters."},status_code=422)
@app.exception_handler(ValueError)
async def invalid_operation(request,exc):
    return JSONResponse({"detail":str(exc)},status_code=400)
@app.exception_handler(PermissionError)
async def denied(request,exc):
    return JSONResponse({"detail":"Resource unavailable or access denied."},status_code=403)
@app.exception_handler(sqlite3.Error)
async def database_error(request,exc):
    log.warning("database operation failed: %s",type(exc).__name__)
    return JSONResponse({"detail":"Database operation could not complete."},status_code=503)
@app.exception_handler(EmailDeliveryError)
async def email_error(request,exc):
    return JSONResponse({"detail":"Email delivery is not configured or unavailable."},status_code=503)

@app.get("/health")
def health():
    return {"status":"ok","version":"0.4.0"}
@app.get("/ready")
def ready():
    try:
        schema.verify()
    except (RuntimeError,OSError,sqlite3.Error):
        raise HTTPException(503,"Database not ready.")
    return {"status":"ready"}


from app.api.chat import router as chat_router
app.include_router(chat_router)

from app.api.routes.catalog import router as catalog_router
app.include_router(catalog_router)

from app.api.routes.accounts import router as accounts_router
app.include_router(accounts_router)

from app.api.routes.cart import router as cart_router
app.include_router(cart_router)

from app.api.routes.orders import router as orders_router
app.include_router(orders_router)
