"""Release checks for the new domain boundaries and actual storefront workflows."""

from contextlib import ExitStack, closing
import asyncio
import os
import sqlite3
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.api.main import create_app
from app.migrations import schema
from app.core import database
from app.migrations import validation as legacy_schema
from app.ai.conversations import ConversationConflict, load, save
from tests.database_fixture import create_shopwise_databases
from tests.test_api import HEADER


class ReleaseQualityTests(unittest.TestCase):
    def setUp(self):
        self.shop, self.accounts = create_shopwise_databases(self)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(database, "DB_PATH", self.shop))
        stack.enter_context(patch.object(legacy_schema, "DB_PATH", self.shop))
        stack.enter_context(
            patch.dict(
                os.environ,
                {
                    "SHOPWISE_DB_PATH": str(self.shop),
                    "SHOPPING_AUTH_DB": str(self.accounts),
                    "SHOPWISE_ENV": "development",
                },
            )
        )
        schema.initialize()
        self.client = stack.enter_context(TestClient(create_app(), headers=HEADER))

    def test_reviews_filter_sort_pagination_and_privacy(self):
        with closing(sqlite3.connect(self.shop)) as conn:
            conn.executemany(
                "INSERT INTO reviews VALUES (?,?,?,?,?,?,?)",
                [
                    (1, 1, "USR-A", 5, "Great", "Nice product", "2026-01-01"),
                    (2, 1, "USR-B", 2, "Average", "Needs improvement", "2026-01-02"),
                    (3, 2, "USR-A", 5, "Other product", "Other text", "2026-01-03"),
                ],
            )
            conn.commit()
        path = "/api/v1/catalog/1/reviews"
        response = self.client.get(path, params={"sort": "lowest", "limit": 1})
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["total"], 2)
        self.assertEqual(body["items"][0]["id"], 2)
        self.assertNotIn("user_id", body["items"][0])
        self.assertEqual(
            self.client.get(path, params={"rating": 5}).json()["items"][0]["id"], 1
        )
        self.assertEqual(
            self.client.get(path, params={"sort": "highest"}).json()["items"][0]["id"],
            1,
        )
        self.assertEqual(
            self.client.get(path, params={"rating": 3}).json()["items"], []
        )
        self.assertEqual(self.client.get(path, params={"rating": 6}).status_code, 422)
        self.assertEqual(
            self.client.get("/api/v1/catalog/999999/reviews").status_code, 404
        )

    def test_coupon_discovery_and_checkout_validation(self):
        with closing(sqlite3.connect(self.shop)) as conn:
            conn.executemany(
                "INSERT INTO coupons VALUES (?,?,?,?,?,?,?)",
                [
                    ("VALID", "Valid", 10, 0, 100, "2099-01-01 00:00:00", 1),
                    ("EXPIRED", "Old", 10, 0, 100, "2000-01-01 00:00:00", 1),
                    ("INACTIVE", "Inactive", 10, 0, 100, "2099-01-01 00:00:00", 0),
                    ("INVALID", "Invalid", 110, 0, 100, "2099-01-01 00:00:00", 1),
                ],
            )
            conn.commit()
        response = self.client.get("/api/v1/coupons")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual([coupon["code"] for coupon in response.json()], ["VALID"])
        self.assertEqual(response.json()[0]["max_discount"], "100.00")

    def test_conversation_repository_rejects_stale_writes(self):
        key = "guest:quality-test"
        self.assertEqual(load(key), ([], 0))
        save(key, [{"role": "user", "text": "hello"}], 0)
        with self.assertRaises(ConversationConflict):
            save(key, [], 0)
        self.assertEqual(load(key)[1], 1)
        self.assertEqual(load(key)[0][0]["text"], "hello")

    def test_mcp_only_registers_public_read_tools(self):
        from app.ai.mcp.mcp_server import mcp, search_policies
        from app.ai.agents.tool_permissions import AUTONOMOUS_TOOL_NAMES

        self.assertEqual(
            {tool.name for tool in asyncio.run(mcp.list_tools())},
            AUTONOMOUS_TOOL_NAMES,
        )
        with closing(sqlite3.connect(self.shop)) as conn:
            conn.executescript("""
                INSERT INTO rag_documents(id,source_name,document_type,content)
                VALUES(11,'public','policy','Returns policy'),
                      (12,'private','internal','Returns internal');
                INSERT INTO rag_chunks(document_id,chunk_index,chunk_text)
                VALUES(11,0,'Returns policy'),(12,0,'Returns internal');
            """)
            conn.commit()
        with patch.dict(os.environ, {"SHOPWISE_PUBLIC_RAG_ONLY": ""}):
            self.assertEqual(
                [r["source_name"] for r in search_policies("returns")], ["public"]
            )
