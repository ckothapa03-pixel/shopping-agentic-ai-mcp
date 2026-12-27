from typing import Annotated
from fastapi import Depends, Request
from app.core import sessions
from app.repositories import database

User = Annotated[dict, Depends(sessions.principal)]


def auth_limits(request: Request, email: str, kind: str, maximum: int = 5):
    peer = request.client.host if request.client else "unknown"
    sessions.rate_limit(kind + ":ip:" + peer, 30)
    sessions.rate_limit(kind + ":email:" + email.strip().lower(), maximum)


def accounts_path():
    return database.get_account_database_path()
