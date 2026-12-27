"""Owner-scoped conversation persistence with optimistic concurrency."""

import json
import time
from contextlib import closing

from app.repositories import database

GUEST_TTL = 86400


class ConversationConflict(RuntimeError):
    """A concurrent write changed this conversation."""


def load(key: str) -> tuple[list[dict], int]:
    with closing(
        database.connect_readonly(database.get_account_database_path())
    ) as conn:
        row = conn.execute(
            "SELECT messages_json,updated_at,version FROM v3_chats WHERE owner=?",
            (key,),
        ).fetchone()
    if not row:
        return [], 0
    if key.startswith("guest:") and row["updated_at"] < int(time.time()) - GUEST_TTL:
        return [], row["version"]
    return json.loads(row["messages_json"]), row["version"]


def save(key: str, messages: list[dict], version: int) -> None:
    with closing(
        database.connect_writable(database.get_account_database_path())
    ) as conn:
        conn.execute("BEGIN IMMEDIATE")
        prev = conn.execute(
            "SELECT version FROM v3_chats WHERE owner=?", (key,)
        ).fetchone()
        if (prev["version"] if prev else 0) != version:
            raise ConversationConflict(
                "Conversation changed. Reopen the chat and try again."
            )
        conn.execute(
            """INSERT INTO v3_chats(owner,messages_json,updated_at,version) VALUES(?,?,?,?)
               ON CONFLICT(owner) DO UPDATE SET messages_json=excluded.messages_json,
               updated_at=excluded.updated_at,version=excluded.version""",
            (
                key,
                json.dumps(messages, ensure_ascii=False),
                int(time.time()),
                version + 1,
            ),
        )
        # Keep clear markers for ongoing guest requests until their cookie expires.
        conn.execute(
            "DELETE FROM v3_chats WHERE owner LIKE 'guest:%' AND updated_at<? AND owner!=?",
            (int(time.time()) - 2 * GUEST_TTL, key),
        )
        conn.commit()
