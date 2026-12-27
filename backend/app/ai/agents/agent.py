from contextlib import nullcontext
from typing import Any, Callable, ContextManager

from app.ai.agents.gemini import (
    DEFAULT_GEMINI_TIMEOUT_SECONDS,
    gemini_timeout_seconds,
    request_gemini_interaction,
)
from app.ai.mcp.mcp_tools import (
    call_mcp_tool,
    _function_calls,
    _gemini_tools,
    list_available_tools,
    _serialize_step,
    _tool_result_text,
    _validate_tool_arguments,
)
from app.ai.agents.recommendations import (
    BUDGET_CLARIFICATION,
    needs_budget_clarification,
)
from app.ai.agents.selection import budget_of, focus_of, catalog_rows, relevant, select
from app.ai.agents.compound_search import split_intents, search_independent
from app.ai.agents.tool_permissions import (
    ToolPermissionDenied,
    require_autonomous_permission,
)
from app.ai.agents.injection_guard import (
    guard_and_neutralize,
    log_injection_event,
    wrap_untrusted_text,
)

__all__ = [
    "DEFAULT_GEMINI_TIMEOUT_SECONDS",
    "_needs_budget_clarification",
    "gemini_timeout_seconds",
    "respond",
]


def _needs_budget_clarification(message: str) -> bool:
    return needs_budget_clarification(message)


async def respond(
    session: Any,
    client: Any,
    user_message: str,
    model: str,
    max_tool_rounds: int = 8,
    conversation_history: list[dict[str, Any]] | None = None,
    product_results: list[dict[str, Any]] | None = None,
    product_search_performed: list[bool] | None = None,
    product_search_loader: Callable[[], ContextManager[Any]] | None = None,
    on_text_delta: Callable[[str], None] | None = None,
    on_stage: Callable[[str], None] | None = None,
) -> str:
    """Ask Gemini for a response, executing any MCP tools it requests."""
    if max_tool_rounds < 1:
        raise ValueError("max_tool_rounds must be at least 1")

    if not conversation_history and _needs_budget_clarification(user_message):
        if conversation_history is not None:
            conversation_history.extend(
                [
                    {
                        "type": "user_input",
                        "content": [{"type": "text", "text": user_message}],
                    },
                    {
                        "type": "model_output",
                        "content": [{"type": "text", "text": BUDGET_CLARIFICATION}],
                    },
                ]
            )
        return BUDGET_CLARIFICATION

    independent = split_intents(user_message, conversation_history)
    if independent:
        # Independent explicit requests are handled via the same public MCP
        # catalog tool, with independent constraints and deterministic summaries.
        answer, selected = await search_independent(
            session, independent, product_search_performed
        )
        if product_results is not None:
            product_results.extend(selected)
        if conversation_history is not None:
            conversation_history.extend(
                [
                    {
                        "type": "user_input",
                        "content": [{"type": "text", "text": user_message}],
                    },
                    {
                        "type": "model_output",
                        "content": [{"type": "text", "text": answer}],
                    },
                ]
            )
        return answer

    if on_stage is not None:
        on_stage("mcp_tool_discovery_started")
    mcp_tools = await list_available_tools(session)
    if on_stage is not None:
        on_stage("mcp_tool_discovery_completed")
    tools = _gemini_tools(mcp_tools)
    candidates = {}
    searched = False
    budget = budget_of(user_message, conversation_history)
    focus = focus_of(user_message, conversation_history)
    history = list(conversation_history or [])
    history.append(
        {
            "type": "user_input",
            "content": [{"type": "text", "text": user_message}],
        }
    )

    request_number = 0
    for round_number in range(max_tool_rounds + 1):
        stream_text = on_text_delta is not None
        request_number += 1
        interaction = await request_gemini_interaction(
            client,
            model=model,
            history=history,
            tools=tools,
            request_number=request_number,
            stream_text=stream_text,
            on_text_delta=on_text_delta,
            on_stage=on_stage,
        )
        function_calls = _function_calls(interaction)
        if not function_calls:
            answer, selected = select(
                getattr(interaction, "output_text", None),
                candidates,
                focus,
                budget,
                searched,
            )
            if product_results is not None:
                product_results.extend(selected)
            if conversation_history is not None:
                history.extend(
                    _serialize_step(step)
                    for step in (getattr(interaction, "steps", None) or [])
                )
                conversation_history[:] = history
            return answer
        try:
            for function_call in function_calls:
                require_autonomous_permission(function_call.name)
        except ToolPermissionDenied as error:
            if conversation_history is not None:
                conversation_history.extend(
                    [
                        {
                            "type": "user_input",
                            "content": [{"type": "text", "text": user_message}],
                        },
                        {
                            "type": "model_output",
                            "content": [{"type": "text", "text": str(error)}],
                        },
                    ]
                )
            return str(error)
        if round_number == max_tool_rounds:
            raise RuntimeError(
                f"Assistant exceeded the limit of {max_tool_rounds} tool-call rounds"
            )

        history.extend(_serialize_step(step) for step in interaction.steps)
        function_responses = []
        for function_call in function_calls:
            arguments = _validate_tool_arguments(
                function_call.name, function_call.arguments
            )
            if function_call.name == "search_products":
                searched = True
                arguments = dict(arguments)
                if budget is not None:
                    arguments["max_price"] = (
                        min(arguments["max_price"], budget)
                        if arguments.get("max_price") is not None
                        else budget
                    )
                arguments["in_stock"] = True
                arguments["limit"] = min(int(arguments.get("limit", 20)), 20)
            search_context = (
                product_search_loader()
                if function_call.name == "search_products"
                and product_search_loader is not None
                else nullcontext()
            )
            with search_context:
                try:
                    result = await call_mcp_tool(
                        session,
                        function_call.name,
                        arguments,
                    )
                    result_text = _tool_result_text(result)
                except ToolPermissionDenied as error:
                    result = None
                    result_text = str(error)
            guarded_text, guard_result = guard_and_neutralize(result_text)
            if guard_result.flagged:
                log_injection_event(function_call.name, guard_result.reasons)
            result_text = wrap_untrusted_text(
                guarded_text,
                function_call.name,
            )
            if (
                function_call.name
                in {
                    "search_products",
                    "get_product_details",
                    "compare_products",
                    "get_similar_products",
                }
                and result is not None
            ):
                searched = True
                if product_search_performed is not None:
                    product_search_performed.append(True)
                for row in catalog_rows(result):
                    if (
                        relevant(row, focus)
                        and (budget is None or row["price"] <= budget)
                        and row.get("stock", 0) > 0
                    ):
                        candidates[row["id"]] = row
            function_response = {
                "type": "function_result",
                "call_id": function_call.id,
                "name": function_call.name,
                "result": result_text,
            }
            function_responses.append(function_response)

        history.extend(function_responses)

    raise RuntimeError("Assistant stopped without producing a response")
