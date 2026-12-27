import os
import json
import logging
import math
import re
from contextlib import closing
from typing import Any

from google import genai

from app.ai.agents.gemini_config import gemini_api_key
from app.core.observability import log_failure
from app.repositories.database import get_connection, get_writable_connection

EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_BATCH_SIZE = 100


def _embedding_vectors(texts: list[str]) -> list[list[float]] | None:
    if not texts:
        return []

    api_key = gemini_api_key()
    if not api_key:
        return None

    try:
        client = genai.Client(api_key=api_key)
        vectors: list[list[float]] = []
        for start in range(0, len(texts), EMBEDDING_BATCH_SIZE):
            batch = texts[start : start + EMBEDDING_BATCH_SIZE]
            response = client.models.embed_content(
                model=EMBEDDING_MODEL,
                contents=batch,
            )
            embeddings = response.embeddings
            if embeddings is None or len(embeddings) != len(batch):
                raise ValueError("Gemini returned an incomplete embedding response")
            for embedding in embeddings:
                values = embedding.values
                if values is None:
                    raise ValueError("Gemini returned an empty embedding")
                vector = [float(value) for value in values]
                if not vector or any(not math.isfinite(value) for value in vector):
                    raise ValueError("Gemini returned an invalid embedding")
                if vectors and len(vector) != len(vectors[0]):
                    raise ValueError(
                        "Gemini returned embeddings with different dimensions"
                    )
                vectors.append(vector)
        return vectors
    except Exception as error:
        log_failure("rag_embedding_failed", error, level=logging.WARNING)
        return None


def _ensure_embedding_column(connection: Any) -> None:
    columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(rag_chunks)").fetchall()
    }
    if "embedding" not in columns:
        connection.execute("ALTER TABLE rag_chunks ADD COLUMN embedding TEXT")


def _migrate_embedding_column() -> None:
    with closing(get_connection()) as connection:
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(rag_chunks)").fetchall()
        }
    if "embedding" in columns:
        return

    with closing(get_writable_connection()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        _ensure_embedding_column(connection)
        connection.commit()


def _decode_embedding(value: str | None) -> list[float] | None:
    if value is None:
        return None
    try:
        decoded = json.loads(value)
        if (
            not isinstance(decoded, list)
            or not decoded
            or any(
                isinstance(item, bool) or not isinstance(item, (int, float))
                for item in decoded
            )
        ):
            return None
        vector = [float(item) for item in decoded]
    except (TypeError, ValueError, json.JSONDecodeError, OverflowError):
        return None
    if any(not math.isfinite(item) for item in vector):
        return None
    return vector


def _cosine_similarity(left: list[float], right: list[float]) -> float | None:
    if not left or len(left) != len(right):
        return None
    left_norm = math.sqrt(math.fsum(value * value for value in left))
    right_norm = math.sqrt(math.fsum(value * value for value in right))
    if (
        not math.isfinite(left_norm)
        or not math.isfinite(right_norm)
        or not left_norm
        or not right_norm
    ):
        return None
    dot_product = math.fsum(a * b for a, b in zip(left, right))
    similarity = dot_product / (left_norm * right_norm)
    return similarity if math.isfinite(similarity) else None


def _keyword_results(
    rows: list[Any],
    terms: list[str],
    limit: int,
) -> list[dict[str, Any]]:
    ranked = []
    for row in rows:
        haystack = row["chunk_text"].casefold()
        score = sum(haystack.count(term) for term in set(terms))
        if score:
            ranked.append(
                {
                    "source_name": row["source_name"],
                    "document_type": row["document_type"],
                    "chunk_text": row["chunk_text"],
                    "score": score,
                }
            )
    ranked.sort(key=lambda item: item["score"], reverse=True)
    return ranked[:limit]


def ingest_document(source_name: str, document_type: str, content: str) -> int:
    if not isinstance(source_name, str) or not source_name.strip():
        raise ValueError("Source name is required")
    if not isinstance(document_type, str) or not document_type.strip():
        raise ValueError("Document type is required")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Document content is required")

    words = re.split(r"\n{2,}", content.strip())
    chunks: list[str] = []
    for paragraph in words:
        paragraph = " ".join(paragraph.split())
        if not paragraph:
            continue
        while len(paragraph) > 1200:
            chunks.append(paragraph[:1200])
            paragraph = paragraph[1200:]
        if paragraph:
            chunks.append(paragraph)

    embeddings = _embedding_vectors(chunks)
    stored_embeddings = (
        [json.dumps(vector, separators=(",", ":")) for vector in embeddings]
        if embeddings is not None
        else [None] * len(chunks)
    )

    with closing(get_writable_connection()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        _ensure_embedding_column(connection)
        connection.execute(
            """
            INSERT INTO rag_documents (source_name, document_type, content)
            VALUES (?, ?, ?)
            ON CONFLICT(source_name)
            DO UPDATE SET document_type=excluded.document_type,
                          content=excluded.content,
                          updated_at=CURRENT_TIMESTAMP
            """,
            (source_name.strip(), document_type.strip(), content.strip()),
        )
        document_id = int(
            connection.execute(
                "SELECT id FROM rag_documents WHERE source_name=?",
                (source_name.strip(),),
            ).fetchone()["id"]
        )
        connection.execute(
            "DELETE FROM rag_chunks WHERE document_id=?",
            (document_id,),
        )
        connection.executemany(
            """
            INSERT INTO rag_chunks (document_id, chunk_index, chunk_text, embedding)
            VALUES (?, ?, ?, ?)
            """,
            [
                (document_id, index, chunk, stored_embeddings[index])
                for index, chunk in enumerate(chunks)
            ],
        )
        connection.commit()
    return document_id


def retrieve_chunks(
    query: str, limit: int = 5, *, public_only: bool = False
) -> list[dict[str, Any]]:
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query is required")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("Limit must be a positive integer")

    terms = [
        term.casefold() for term in re.findall(r"[a-z0-9]+", query) if len(term) >= 3
    ]
    with closing(get_connection()) as connection:
        columns = {
            r["name"] for r in connection.execute("PRAGMA table_info(rag_chunks)")
        }
        embedding = "c.embedding" if "embedding" in columns else "NULL AS embedding"
        public_filter = (
            "WHERE lower(d.document_type)='policy'"
            if public_only or os.getenv("SHOPWISE_PUBLIC_RAG_ONLY") == "1"
            else ""
        )
        rows = connection.execute(
            f"""
            SELECT d.source_name,d.document_type,c.chunk_text,{embedding}
            FROM rag_chunks c
            JOIN rag_documents d ON d.id=c.document_id
            {public_filter}
            ORDER BY c.id
            """
        ).fetchall()

    if not rows:
        return []

    query_embeddings = (
        _embedding_vectors([query.strip()])
        if all(row["embedding"] for row in rows)
        else None
    )
    if query_embeddings is not None:
        query_embedding = query_embeddings[0]
        semantic_results = []
        for row in rows:
            chunk_embedding = _decode_embedding(row["embedding"])
            if chunk_embedding is None:
                break
            score = _cosine_similarity(query_embedding, chunk_embedding)
            if score is None:
                break
            semantic_results.append(
                {
                    "source_name": row["source_name"],
                    "document_type": row["document_type"],
                    "chunk_text": row["chunk_text"],
                    "score": score,
                }
            )
        else:
            semantic_results.sort(key=lambda item: item["score"], reverse=True)
            return semantic_results[:limit]

    return _keyword_results(rows, terms, limit)
