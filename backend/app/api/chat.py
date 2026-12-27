"""Owner-scoped conversational API. No private shopping tools or autonomous writes."""

import asyncio
import logging
import secrets
from fastapi import APIRouter, HTTPException, Request, Response
from app.schemas import models
from app.core import sessions
from app.api.cookies import secure_cookies
from app.ai.agents.gemini_config import gemini_api_key
from app.domains.catalog import products
from app.ai.conversations import GUEST_TTL, load, save
from app.ai.presentation import clean_legacy_message, display

router = APIRouter(prefix="/api/v1/chat")
logger = logging.getLogger("shopwise.chat")
COOKIE = "shopwise_guest_chat"
MAX_MESSAGES = 16
# Bound concurrent provider operations in this single-process local launcher.
capacity = asyncio.Semaphore(3)


def chat_status():
    if not gemini_api_key():
        return {
            "available": False,
            "message": "Configure GEMINI_API_KEY in deploy/.env and restart the backend.",
        }
    try:
        from app.ai.agents import chat_runtime

        if not callable(getattr(chat_runtime, "_respond_with_agent", None)):
            raise ImportError("Assistant runtime unavailable")
    except ImportError:
        return {
            "available": False,
            "message": "Install backend/requirements-ai.txt and restart the backend.",
        }
    return {
        "available": True,
        "message": "AI assistant is configured. Provider availability is checked on each message.",
    }


@router.get("/status")
def status():
    return chat_status()


def owner(request, response):
    if request.cookies.get(sessions.COOKIE):
        return "account:" + sessions.principal(request)["user_id"]
    token = request.cookies.get(COOKIE)
    if (
        not token
        or len(token) != 43
        or not all(c.isascii() and (c.isalnum() or c in "-_") for c in token)
    ):
        token = secrets.token_urlsafe(32)
        response.set_cookie(
            COOKIE,
            token,
            max_age=GUEST_TTL,
            httponly=True,
            samesite="strict",
            secure=secure_cookies(),
            path="/",
        )
    return "guest:" + sessions.digest(token)


@router.get("")
def history(request: Request, response: Response):
    key = owner(request, response)
    return {"messages": display(load(key)[0])}


@router.delete("")
def clear(request: Request, response: Response):
    key = owner(request, response)
    sessions.rate_limit("chat-clear:" + key, 30)
    save(key, [], load(key)[1])
    return {"messages": []}


async def answer(message, history, collector):
    from app.ai.agents.chat_runtime import _respond_with_agent

    return await _respond_with_agent(
        message, history, product_results=collector, user_id=None
    )


@router.post("/message")
async def message(data: models.ChatMessage, request: Request, response: Response):
    key = owner(request, response)
    if not chat_status()["available"]:
        raise HTTPException(503, chat_status()["message"])
    peer = request.client.host if request.client else "unknown"
    sessions.rate_limit("chat-ip:" + peer, 30)
    sessions.rate_limit("chat-owner:" + key, 12)
    previous, version = load(key)
    # Only plain conversation turns, never tool call remnants or account records.
    history = [
        {
            "type": "user_input" if m["role"] == "user" else "model_output",
            "content": [{"type": "text", "text": m["text"]}],
        }
        for m in map(clean_legacy_message, previous[-6:])
    ]
    collector = []
    try:
        if capacity.locked():
            raise HTTPException(503, "Assistant is busy. Please try again shortly.")
        async with capacity:
            result = await asyncio.wait_for(
                answer(data.message, history, collector), timeout=120
            )
        if not isinstance(result, str) or not result.strip():
            raise RuntimeError("Empty assistant answer")
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Assistant request failed: %s", type(exc).__name__)
        raise HTTPException(
            503,
            "The AI service is unavailable. Check Gemini configuration, model access or quota and retry.",
        ) from None
    selections = {}
    for p in collector:
        if (
            isinstance(p, dict)
            and type(p.get("id")) is int
            and p["id"] > 0
            and p["id"] not in selections
        ):
            selections[p["id"]] = str(
                p.get("reason") or p.get("description") or "Matches your request."
            )[:420]
        if len(selections) >= 5:
            break
    ids = (
        set(p["id"] for p in products.get_products_by_ids(list(selections)))
        if selections
        else set()
    )
    recommendations = [
        {"product_id": pid, "reason": reason}
        for pid, reason in selections.items()
        if pid in ids
    ]
    updated = (
        previous
        + [
            {"role": "user", "text": data.message, "product_ids": []},
            {
                "role": "assistant",
                "text": result[:1000],
                "product_ids": [r["product_id"] for r in recommendations],
                "recommendations": recommendations,
            },
        ]
    )[-MAX_MESSAGES:]
    save(key, updated, version)
    return {"messages": display(updated)}
