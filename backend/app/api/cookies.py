"""Shared cookie policy for all authenticated and anonymous sessions."""

import os
from fastapi import Response

from app.core import sessions


def secure_cookies() -> bool:
    return os.getenv("SHOPWISE_COOKIE_SECURE", "false").casefold() == "true"


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        sessions.COOKIE,
        token,
        max_age=sessions.SESSION_SECONDS,
        httponly=True,
        secure=secure_cookies(),
        samesite="strict",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        sessions.COOKIE,
        path="/",
        httponly=True,
        secure=secure_cookies(),
        samesite="strict",
    )
