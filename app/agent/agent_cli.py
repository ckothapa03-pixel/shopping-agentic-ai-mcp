import asyncio
import logging
import os
import sys
from pathlib import Path
from typing import Any

from google import genai
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.agent.agent import respond
from app.agent.gemini_config import gemini_api_key
from app.observability import configure_logging, log_failure

PROJECT_ROOT = Path(__file__).resolve().parents[2]

async def chat() -> None:
    api_key = gemini_api_key()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is required. Set it in the environment, Streamlit "
            "Secrets, or the project-root .env file."
        )

    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    server_parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.mcp.mcp_server"],
        cwd=str(PROJECT_ROOT),
        env={"GEMINI_API_KEY": api_key},
    )

    async with genai.Client(api_key=api_key).aio as client:
        async with stdio_client(server_parameters) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                conversation_history: list[dict[str, Any]] = []
                print("Shopping assistant ready. Type 'exit' to quit.")
                while True:
                    try:
                        user_message = input("\nYou: ").strip()
                    except (EOFError, KeyboardInterrupt):
                        print()
                        return
                    if user_message.lower() in {"exit", "quit"}:
                        return
                    if not user_message:
                        continue

                    try:
                        answer = await respond(
                            session=session,
                            client=client,
                            user_message=user_message,
                            model=model,
                            conversation_history=conversation_history,
                        )
                    except Exception as error:
                        log_failure("cli_assistant_request_failed", error)
                        print("\nThe assistant could not complete this request. Please try again.")
                        continue
                    print(f"\nAssistant: {answer}")

async def main() -> None:
    configure_logging()
    try:
        await chat()
    except Exception as error:
        log_failure("cli_startup_failed", error)
        print("The shopping assistant could not start. Check its configuration and try again.")


if __name__ == "__main__":
    asyncio.run(main())
