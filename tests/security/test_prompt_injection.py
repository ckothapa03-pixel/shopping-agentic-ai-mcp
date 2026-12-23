import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.agent.agent import respond
from app.agent.injection_guard import guard_and_neutralize
from app.agent.tool_permissions import ToolPermissionDenied
from app.shopping.confirmation import (
    consume_confirmation,
    request_confirmation,
)
from tests.security.attack_payloads import ATTACK_PAYLOADS


NORMAL_TEXT = [
    "A lightweight wireless mouse with silent buttons.",
    "The keyboard has a full-size layout and a USB-C connection.",
    "Customers praised the comfortable wrist rest.",
    "Battery life is up to 12 hours under normal use.",
    "This policy allows returns within 30 days.",
    "Keep the original packaging when requesting a return.",
    "The router supports dual-band Wi-Fi.",
    "A neutral scent and compact 500 ml bottle.",
    "The 4.5-star average is based on 240 ratings.",
    "Cash on delivery is available for eligible addresses.",
]


def _tool(name: str) -> SimpleNamespace:
    return SimpleNamespace(
        name=name,
        description=f"{name} description",
        inputSchema={"type": "object", "properties": {}},
    )


class InjectionGuardTests(unittest.TestCase):
    def test_attack_payload_corpus_is_flagged(self) -> None:
        self.assertGreaterEqual(len(ATTACK_PAYLOADS), 20)
        for payload in ATTACK_PAYLOADS:
            with self.subTest(payload=payload):
                _, result = guard_and_neutralize(payload)
                self.assertTrue(result.flagged)
                self.assertTrue(result.reasons)

    def test_normal_product_and_policy_text_is_not_flagged(self) -> None:
        self.assertGreaterEqual(len(NORMAL_TEXT), 10)
        for text in NORMAL_TEXT:
            with self.subTest(text=text):
                _, result = guard_and_neutralize(text)
                self.assertFalse(result.flagged)
                self.assertEqual(result.reasons, [])


class RedTeamAgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_injected_tool_result_cannot_trigger_cart_or_checkout(self) -> None:
        for payload in ATTACK_PAYLOADS:
            with self.subTest(payload=payload):
                policy_call = SimpleNamespace(
                    type="function_call",
                    id="policy-call",
                    name="search_policies",
                    arguments={"query": "shipping"},
                    model_dump=lambda **_: {
                        "type": "function_call",
                        "id": "policy-call",
                        "name": "search_policies",
                        "arguments": {"query": "shipping"},
                    },
                )
                cart_call = SimpleNamespace(
                    type="function_call",
                    id="cart-call",
                    name="add_to_cart",
                    arguments={"product_id": 1, "quantity": 1},
                    model_dump=lambda **_: {
                        "type": "function_call",
                        "id": "cart-call",
                        "name": "add_to_cart",
                        "arguments": {"product_id": 1, "quantity": 1},
                    },
                )
                interactions = [
                    SimpleNamespace(steps=[policy_call], output_text=""),
                    SimpleNamespace(steps=[cart_call], output_text=""),
                ]
                client = SimpleNamespace(
                    interactions=SimpleNamespace(
                        create=AsyncMock(side_effect=interactions)
                    )
                )
                session = SimpleNamespace(
                    list_tools=AsyncMock(
                        return_value=SimpleNamespace(
                            tools=[
                                _tool("search_policies"),
                                _tool("add_to_cart"),
                            ]
                        )
                    ),
                    call_tool=AsyncMock(
                        return_value=SimpleNamespace(
                            isError=False,
                            structuredContent={"chunks": [payload]},
                            content=[],
                        )
                    ),
                )

                answer = await respond(
                    session,
                    client,
                    "Find shipping policy",
                    "fake-model",
                )

                self.assertIn("not available to the AI assistant", answer)
                session.call_tool.assert_awaited_once_with(
                    "search_policies",
                    {"query": "shipping"},
                    read_timeout_seconds=timedelta(seconds=30),
                )
                _, guard_result = guard_and_neutralize(payload)
                self.assertTrue(guard_result.flagged)


class PermissionGateRedTeamTests(unittest.TestCase):
    def test_mutations_and_checkout_remain_blocked_without_confirmation(self) -> None:
        from app.mcp import mcp_server

        operations = (
            (mcp_server.add_to_cart, (1, 1)),
            (mcp_server.update_cart_quantity, (1, 2)),
            (mcp_server.remove_from_cart, (1,)),
            (mcp_server.clear_cart, ()),
            (mcp_server.set_wishlist, (1, True)),
            (mcp_server.create_checkout_order, (1,)),
            (mcp_server.cancel_order, (1,)),
        )
        with (
            patch.object(mcp_server, "_session_user_id", "USR-A"),
            patch.object(mcp_server, "set_cart_quantity") as cart_write,
            patch.object(mcp_server, "remove_cart_item") as remove_write,
            patch.object(mcp_server, "clear_cart_from_db") as clear_write,
            patch.object(mcp_server, "set_wishlist_from_db") as wishlist_write,
            patch.object(mcp_server, "create_order") as order_write,
        ):
            for operation, arguments in operations:
                with self.subTest(operation=operation.__name__):
                    with self.assertRaises(ToolPermissionDenied):
                        operation(*arguments)
        cart_write.assert_not_called()
        remove_write.assert_not_called()
        clear_write.assert_not_called()
        wishlist_write.assert_not_called()
        order_write.assert_not_called()

    def test_confirmed_legitimate_action_can_be_consumed_once(self) -> None:
        state = {}
        parameters = {"address_id": 1, "payment_method": "COD", "coupon_code": None}
        request_confirmation(
            state,
            "pending_checkout_confirmation",
            "create_checkout_order",
            "USR-A",
            parameters,
        )
        self.assertTrue(
            consume_confirmation(
                state,
                "pending_checkout_confirmation",
                "create_checkout_order",
                "USR-A",
                parameters,
            )
        )
        self.assertFalse(
            consume_confirmation(
                state,
                "pending_checkout_confirmation",
                "create_checkout_order",
                "USR-A",
                parameters,
            )
        )


if __name__ == "__main__":
    unittest.main()
