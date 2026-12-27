import os
import sys
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, ContextManager

from google import genai
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.ai.agents.agent import respond
from app.core import database
from app.ai.agents.gemini_config import gemini_api_key

PROJECT_ROOT = Path(__file__).resolve().parents[3]

__all__ = ["_record_chat_stage", "_respond_with_agent"]


def _record_chat_stage(
    started_at: float,
    stage: str,
    stage_elapsed_seconds: float | None = None,
) -> None:
    """Log timing-only diagnostics when explicitly enabled for debugging."""
    if os.getenv("SHOPWISE_CHAT_TIMING", "").strip().casefold() not in {
        "1",
        "true",
        "yes",
        "on",
    }:
        return
    elapsed = time.perf_counter() - started_at
    details = f"stage={stage} elapsed_seconds={elapsed:.3f}"
    if stage_elapsed_seconds is not None:
        details += f" stage_elapsed_seconds={stage_elapsed_seconds:.3f}"
    logging.getLogger("app.ai.agents").debug("Shopwise chat timing %s", details)


async def _respond_with_agent(
    user_message: str,
    conversation_history: list[dict[str, Any]],
    product_results: list[dict[str, Any]] | None = None,
    product_search_performed: list[bool] | None = None,
    product_search_loader: Callable[[], ContextManager[Any]] | None = None,
    on_text_delta: Callable[[str], None] | None = None,
    on_stage: Callable[[str], None] | None = None,
    user_id: str | None = None,
) -> str:
    api_key = gemini_api_key()
    if not api_key:
        raise RuntimeError(
            "The AI assistant is not configured. Add GEMINI_API_KEY to "
            "your deploy/.env file."
        )

    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    if on_stage is not None:
        on_stage("gemini_client_initializing")

    async with genai.Client(api_key=api_key).aio as client:
        return await _respond_with_client(
            client=client,
            user_message=user_message,
            model=model,
            conversation_history=conversation_history,
            product_results=product_results,
            product_search_performed=product_search_performed,
            product_search_loader=product_search_loader,
            on_text_delta=on_text_delta,
            on_stage=on_stage,
            user_id=user_id,
            api_key=api_key,
        )


async def _respond_with_client(
    client: Any,
    user_message: str,
    model: str,
    conversation_history: list[dict[str, Any]],
    product_results: list[dict[str, Any]] | None,
    product_search_performed: list[bool] | None,
    product_search_loader: Callable[[], ContextManager[Any]] | None,
    on_text_delta: Callable[[str], None] | None,
    on_stage: Callable[[str], None] | None,
    user_id: str | None = None,
    api_key: str | None = None,
) -> str:
    if on_stage is not None:
        on_stage("gemini_client_initialized")

    return await _respond_with_mcp(
        client=client,
        user_message=user_message,
        model=model,
        conversation_history=conversation_history,
        product_results=product_results,
        product_search_performed=product_search_performed,
        product_search_loader=product_search_loader,
        on_text_delta=on_text_delta,
        on_stage=on_stage,
        user_id=user_id,
        api_key=api_key,
    )


async def _respond_with_session(
    session: ClientSession | None,
    client: Any,
    user_message: str,
    model: str,
    conversation_history: list[dict[str, Any]],
    product_results: list[dict[str, Any]] | None,
    product_search_performed: list[bool] | None,
    product_search_loader: Callable[[], ContextManager[Any]] | None,
    on_text_delta: Callable[[str], None] | None,
    on_stage: Callable[[str], None] | None,
    user_id: str | None = None,
) -> str:
    return await respond(
        session=session,
        client=client,
        user_message=user_message,
        model=model,
        conversation_history=conversation_history,
        product_results=product_results,
        product_search_performed=product_search_performed,
        product_search_loader=product_search_loader,
        on_text_delta=on_text_delta,
        on_stage=on_stage,
    )


async def _respond_with_mcp(
    client: Any,
    user_message: str,
    model: str,
    conversation_history: list[dict[str, Any]],
    product_results: list[dict[str, Any]] | None,
    product_search_performed: list[bool] | None,
    product_search_loader: Callable[[], ContextManager[Any]] | None,
    on_text_delta: Callable[[str], None] | None,
    on_stage: Callable[[str], None] | None,
    user_id: str | None = None,
    api_key: str | None = None,
) -> str:
    server_environment = {
        "SHOPWISE_DB_PATH": str(database.DB_PATH),
        "SHOPWISE_PUBLIC_RAG_ONLY": "1",
        "SHOPWISE_CHAT_TIMING": os.getenv(
            "SHOPWISE_CHAT_TIMING",
            "",
        ),
    }
    if api_key is not None:
        server_environment["GEMINI_API_KEY"] = api_key

    server_parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.ai.mcp.mcp_server"],
        cwd=str(PROJECT_ROOT),
        env=server_environment,
    )
    if on_stage is not None:
        on_stage("mcp_process_starting")

    async with stdio_client(server_parameters) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            if on_stage is not None:
                on_stage("mcp_session_initializing")
            await session.initialize()
            if on_stage is not None:
                on_stage("mcp_session_initialized")
            return await _respond_with_session(
                session=session,
                client=client,
                user_message=user_message,
                model=model,
                conversation_history=conversation_history,
                product_results=product_results,
                product_search_performed=product_search_performed,
                product_search_loader=product_search_loader,
                on_text_delta=on_text_delta,
                on_stage=on_stage,
            )
