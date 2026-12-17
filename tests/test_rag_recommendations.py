import os
import sqlite3
import unittest
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import patch

import app.db.database as database
from tests.database_fixture import isolated_database_path
from app.rag.retrieval import ingest_document, retrieve_chunks
from app.shopping.recommendations import recommend_products


class RAGRecommendationTests(unittest.TestCase):
    def setUp(self) -> None:
        original_db_path = database.DB_PATH
        self.addCleanup(setattr, database, "DB_PATH", original_db_path)
        self.api_key_patcher = patch.dict(os.environ, {"GEMINI_API_KEY": ""})
        self.api_key_patcher.start()
        self.addCleanup(self.api_key_patcher.stop)
        self.db = isolated_database_path(self, suffix=".db")
        connection = sqlite3.connect(self.db)
        connection.executescript(
            """
            CREATE TABLE rag_documents (
                id INTEGER PRIMARY KEY,
                source_name TEXT NOT NULL UNIQUE,
                document_type TEXT NOT NULL,
                content TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE rag_chunks (
                id INTEGER PRIMARY KEY,
                document_id INTEGER NOT NULL,
                chunk_index INTEGER NOT NULL,
                chunk_text TEXT NOT NULL,
                UNIQUE(document_id, chunk_index)
            );
            CREATE TABLE categories (id INTEGER PRIMARY KEY,name TEXT NOT NULL,slug TEXT NOT NULL);
            CREATE TABLE brands (id INTEGER PRIMARY KEY,name TEXT NOT NULL);
            CREATE TABLE products (
                id INTEGER PRIMARY KEY,sku TEXT NOT NULL,name TEXT NOT NULL,
                description TEXT,category_id INTEGER NOT NULL,brand_id INTEGER NOT NULL,
                price REAL NOT NULL,mrp REAL NOT NULL,stock INTEGER NOT NULL,
                rating_avg REAL NOT NULL,rating_count INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            INSERT INTO categories VALUES (1,'Test','test');
            INSERT INTO brands VALUES (1,'Test Brand');
            INSERT INTO products VALUES
                (1,'S1','Test Product','Description',1,1,100,120,5,4.5,20,'2026-01-01');
            """
        )
        connection.commit()
        connection.close()
        database.DB_PATH = self.db
        self.patcher = patch("app.db.database.DB_PATH", self.db)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_rag_ingestion_retrieval_and_recommendation_are_grounded(self) -> None:
        ingest_document(
            "Return Policy",
            "policy",
            "Products may be returned within 30 days in original condition.",
        )
        chunks = retrieve_chunks("return policy 30 days")
        self.assertTrue(chunks)
        self.assertEqual(chunks[0]["source_name"], "Return Policy")
        recommendations = recommend_products(limit=1)
        self.assertEqual(recommendations[0]["id"], 1)

    def test_empty_or_invalid_queries_are_rejected_safely(self) -> None:
        with self.assertRaises(ValueError):
            retrieve_chunks("")
        with self.assertRaises(ValueError):
            ingest_document("", "policy", "content")

    def test_semantic_search_ranks_by_cosine_similarity_and_migrates_legacy_table(self) -> None:
        embeddings = {
            "A compact espresso machine brews coffee.": [1.0, 0.0],
            "A vehicle engine requires oil.": [0.0, 1.0],
            "morning caffeine beverage": [0.99, 0.01],
        }

        def embed_content(*, model: str, contents: list[str]) -> SimpleNamespace:
            self.assertEqual(model, "gemini-embedding-001")
            return SimpleNamespace(
                embeddings=[
                    SimpleNamespace(values=embeddings[text])
                    for text in contents
                ]
            )

        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("app.rag.retrieval.genai.Client") as client_class,
        ):
            client_class.return_value.models.embed_content.side_effect = embed_content
            ingest_document(
                "Equipment Guide",
                "guide",
                "A compact espresso machine brews coffee.\n\n"
                "A vehicle engine requires oil.",
            )
            results = retrieve_chunks("morning caffeine beverage", limit=2)

        self.assertEqual(
            results[0]["chunk_text"],
            "A compact espresso machine brews coffee.",
        )
        self.assertGreater(results[0]["score"], results[1]["score"])
        self.assertEqual(
            results[0]["score"],
            0.99 / ((0.99**2 + 0.01**2) ** 0.5),
        )
        with closing(sqlite3.connect(self.db)) as connection:
            columns = {
                row[1]: row
                for row in connection.execute("PRAGMA table_info(rag_chunks)")
            }
            embeddings_stored = connection.execute(
                "SELECT COUNT(*) FROM rag_chunks WHERE embedding IS NOT NULL"
            ).fetchone()[0]
        self.assertIn("embedding", columns)
        self.assertEqual(columns["embedding"][3], 0)
        self.assertEqual(embeddings_stored, 2)

    def test_missing_api_key_falls_back_to_keyword_scoring(self) -> None:
        with patch("app.rag.retrieval.genai.Client") as client_class:
            ingest_document(
                "Return Policy",
                "policy",
                "Products may be returned within 30 days.\n\n"
                "Shipping takes two business days.",
            )
            results = retrieve_chunks("return policy 30 days")

        client_class.assert_not_called()
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["source_name"], "Return Policy")
        self.assertEqual(results[0]["score"], 2)

    def test_embedding_api_error_falls_back_to_keyword_scoring(self) -> None:
        embeddings = {
            "Router setup guide": [0.0, 1.0],
            "Ocean wave survey": [1.0, 0.0],
        }

        def embed_content(*, model: str, contents: list[str]) -> SimpleNamespace:
            self.assertEqual(model, "gemini-embedding-001")
            if contents == ["router"]:
                raise RuntimeError("simulated embedding API failure")
            return SimpleNamespace(
                embeddings=[
                    SimpleNamespace(values=embeddings[text])
                    for text in contents
                ]
            )

        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("app.rag.retrieval.genai.Client") as client_class,
        ):
            client_class.return_value.models.embed_content.side_effect = embed_content
            ingest_document(
                "Reference",
                "guide",
                "Router setup guide\n\nOcean wave survey",
            )
            results = retrieve_chunks("router")

        self.assertEqual(results[0]["chunk_text"], "Router setup guide")
        self.assertEqual(results[0]["score"], 1)
        self.assertEqual(
            client_class.return_value.models.embed_content.call_count,
            2,
        )


if __name__ == "__main__":
    unittest.main()
