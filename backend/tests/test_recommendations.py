import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from app.ai.agents.selection import budget_of, focus_of, select
from app.ai.agents.agent import respond
from app.api.chat import display

mouse = {
    "id": 10,
    "name": "Logitech Gaming Mouse",
    "description": "Precise RGB sensor",
    "category": "Gaming",
    "brand": "Logitech",
    "price": 1995,
    "stock": 3,
}
router = {
    "id": 20,
    "name": "Wi-Fi Router",
    "description": "Internet",
    "category": "Networking",
    "brand": "TP-Link",
    "price": 1199,
    "stock": 6,
}
premium = {**mouse, "id": 11, "price": 2500}
sold = {**mouse, "id": 12, "stock": 0}


def final(*ids):
    return json.dumps(
        {
            "message": "Here are my picks.",
            "recommendations": [
                {"product_id": i, "reason": "A catalog-grounded explanation."}
                for i in ids
            ],
        }
    )


class SelectionTests(unittest.TestCase):
    def test_no_kitchen_results_despite_broad_search(self):
        reply, rows = select(
            final(10, 20),
            {10: mouse, 20: router},
            focus_of("i want kitchen products under 2000"),
            2000,
            True,
        )
        self.assertEqual(rows, [])
        self.assertIn("couldn't find matching products", reply)

    def test_order_stock_budget_duplicate_unknown_ids(self):
        choices = {r["id"]: r for r in (mouse, router, premium, sold)}
        text, rows = select(
            final(20, 9999, 11, 10, 12, 10),
            choices,
            focus_of("gaming mouse under 2000"),
            2000,
            True,
        )
        self.assertEqual([r["id"] for r in rows], [10])
        self.assertEqual(rows[0]["reason"], "A catalog-grounded explanation.")
        self.assertNotIn("Catalog results", text)

    def test_followup_budget_and_context(self):
        history = [
            {
                "type": "user_input",
                "content": [{"type": "text", "text": "Gaming mouse under 2000"}],
            }
        ]
        self.assertEqual(budget_of("under ₹1,500", history), 1500)
        self.assertEqual(budget_of("1.5k", history), 1500)
        self.assertIn("mouse", focus_of("under 1500", history))
        self.assertEqual(budget_of("find mouse under 2k"), 2000)
        self.assertEqual(budget_of("show cheaper", history), 2000)

    def test_whitespace_budget_parser(self):
        for text, expected in (
            ("mouse under" + " " * 100_000, None),
            ("mouse under" + " " * 100_000 + "₹ 2,000", 2000),
            ("budget of:\t INR\n1.5 k", 1500),
            ("below Rs. 999.50", 999.5),
            ("  2k  ", 2000),
            ("₹ 2000", 2000),
            ("up to 2000", 2000),
        ):
            with self.subTest(expected=expected, length=len(text)):
                self.assertEqual(budget_of(text), expected)

    def test_malformed_does_not_emit_cards_or_raw_dump(self):
        text, rows = select(
            "Catalog results from shopping.db: ...", {10: mouse}, {"mouse"}, 2000, True
        )
        self.assertEqual(rows, [])
        self.assertNotIn("shopping.db", text)

    def test_legacy_chat_drops_raw_results_and_cards_without_erasing_storage(self):
        old = {
            "role": "assistant",
            "text": "No kitchen products.\nCatalog results from shopping.db: ...",
            "product_ids": [1, 2],
        }
        clean = display([old])[0]
        self.assertEqual(clean["text"], "No kitchen products.")
        self.assertEqual(clean["products"], [])
        self.assertIn("shopping.db", old["text"])

    def test_compare_explicit_product_types(self):
        _, rows = select(
            final(20, 10),
            {10: mouse, 20: router},
            focus_of("compare mouse and router"),
            2000,
            True,
        )
        self.assertEqual([r["id"] for r in rows], [20, 10])


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_match_then_broad_search_never_shows_irrelevant_results(self):
        class Step(SimpleNamespace):
            def model_dump(self, **kw):
                return vars(self)

        def turn(term, call_id):
            return SimpleNamespace(
                steps=[
                    Step(
                        type="function_call",
                        name="search_products",
                        arguments={
                            "search_term": term,
                            "max_price": 5000,
                            "in_stock": False,
                        },
                        id=call_id,
                    )
                ],
                output_text="",
            )

        interactions = AsyncMock(
            side_effect=[
                turn("kitchen", "a"),
                turn("", "b"),
                SimpleNamespace(steps=[], output_text=final(10, 20)),
            ]
        )
        call_tool = AsyncMock(
            side_effect=[
                SimpleNamespace(structuredContent={"result": []}, isError=False),
                SimpleNamespace(
                    structuredContent={"result": [mouse, router]}, isError=False
                ),
            ]
        )
        with (
            patch(
                "app.ai.agents.agent.list_available_tools", AsyncMock(return_value=[])
            ),
            patch("app.ai.agents.agent.request_gemini_interaction", interactions),
            patch("app.ai.agents.agent.call_mcp_tool", call_tool),
        ):
            collector = []
            text = await respond(
                None,
                None,
                "i want kitchen products under 2000",
                "mock",
                product_results=collector,
            )
        self.assertEqual(collector, [])
        self.assertIn("couldn't find", text)
        self.assertTrue(
            all(
                c.args[2]["max_price"] == 2000 and c.args[2]["in_stock"]
                for c in call_tool.call_args_list
            )
        )

    async def test_selected_cards_only_not_all_tool_rows(self):
        class Step(SimpleNamespace):
            def model_dump(self, **kw):
                return vars(self)

        steps = [
            Step(
                type="function_call",
                name="search_products",
                arguments={"search_term": "mouse"},
                id="a",
            )
        ]
        with (
            patch(
                "app.ai.agents.agent.list_available_tools", AsyncMock(return_value=[])
            ),
            patch(
                "app.ai.agents.agent.request_gemini_interaction",
                AsyncMock(
                    side_effect=[
                        SimpleNamespace(steps=steps, output_text=""),
                        SimpleNamespace(steps=[], output_text=final(10)),
                    ]
                ),
            ),
            patch(
                "app.ai.agents.agent.call_mcp_tool",
                AsyncMock(
                    return_value=SimpleNamespace(
                        structuredContent={"result": [mouse, premium, router]},
                        isError=False,
                    )
                ),
            ),
        ):
            collector = []
            text = await respond(
                None, None, "gaming mouse under 2000", "mock", product_results=collector
            )
        self.assertEqual([r["id"] for r in collector], [10])
        self.assertEqual(text, "Here are my picks.")


class CompoundSearchTests(unittest.IsolatedAsyncioTestCase):
    async def test_available_category_survives_unavailable_category(self):
        from app.ai.agents.compound_search import split_intents

        request = "I want gaming mice under 2000 and I want kitchen products under 2000"
        groups = split_intents(request)
        self.assertEqual(len(groups), 2)
        self.assertEqual([group.budget for group in groups], [2000, 2000])
        calls = AsyncMock(
            side_effect=[
                SimpleNamespace(
                    structuredContent={
                        "result": [
                            mouse,
                            premium,
                            router,
                            {**mouse, "id": 99, "name": "Gaming Mouse Pad"},
                        ]
                    },
                    isError=False,
                ),
                SimpleNamespace(structuredContent={"result": []}, isError=False),
                SimpleNamespace(structuredContent={"result": []}, isError=False),
                SimpleNamespace(structuredContent={"result": []}, isError=False),
            ]
        )
        collector = []
        with patch("app.ai.agents.compound_search.call_mcp_tool", calls):
            answer = await respond(
                None, None, request, "mock", product_results=collector
            )
        self.assertEqual([r["id"] for r in collector], [10])
        self.assertIn("Gaming mouse: matching products found", answer)
        self.assertIn("Kitchen: no matching", answer)
        self.assertTrue(
            all(c.args[2]["max_price"] == 2000 for c in calls.call_args_list)
        )
        self.assertNotIn("Wi-Fi Router", answer)

    async def test_different_budgets_are_independent(self):
        request = "gaming mouse under 2000 and router under 1200"
        calls = AsyncMock(
            side_effect=[
                SimpleNamespace(structuredContent={"result": [mouse]}, isError=False),
                SimpleNamespace(structuredContent={"result": [router]}, isError=False),
            ]
        )
        collector = []
        with patch("app.ai.agents.compound_search.call_mcp_tool", calls):
            await respond(None, None, request, "mock", product_results=collector)
        self.assertEqual([r["id"] for r in collector], [10, 20])
        self.assertEqual(
            [c.args[2]["max_price"] for c in calls.call_args_list], [2000, 1200]
        )


class IndependentBudgetRegressionTests(unittest.TestCase):
    def test_budget_does_not_leak_between_categories(self):
        from app.ai.agents.compound_search import split_intents

        groups = split_intents(
            "I want gaming mice under 2000 and I want kitchen products"
        )
        self.assertEqual([g.budget for g in groups], [2000, None])
