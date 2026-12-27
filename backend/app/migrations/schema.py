"""Explicit additive migrations for V2 development copies only."""
from contextlib import closing
from app.core import database
from app.migrations import validation as schema

def initialize() -> None:
    # Legacy account migration is performed only during explicit setup.
    schema.validate_shopping_schema()
    schema.validate_account_schema()
    with closing(database.connect_writable(database.get_account_database_path())) as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS v3_verified_emails (
            email TEXT PRIMARY KEY, verified_at INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS v3_email_codes (
            email TEXT NOT NULL, purpose TEXT NOT NULL, otp_hash TEXT NOT NULL,
            credential_version TEXT NOT NULL, expires_at INTEGER NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0, used INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(email,purpose)
        );
        CREATE TABLE IF NOT EXISTS v3_chats (
            owner TEXT PRIMARY KEY, messages_json TEXT NOT NULL, updated_at INTEGER NOT NULL,
            version INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS v2_sessions (
            token_hash TEXT PRIMARY KEY, email TEXT NOT NULL,
            credential_version TEXT NOT NULL, expires_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS v2_session_expiry ON v2_sessions(expires_at);
        CREATE TABLE IF NOT EXISTS v2_rate_limits (
            scope TEXT PRIMARY KEY, window_start INTEGER NOT NULL, attempts INTEGER NOT NULL
        );
        """)
        conn.commit()
    with closing(database.get_writable_connection()) as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS v3_guest_merges (
            merge_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, adjustments INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS v3_order_snapshots (
            order_id INTEGER PRIMARY KEY, address_json TEXT NOT NULL, items_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS v2_checkout_quotes (
            token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL,
            address_id INTEGER NOT NULL, address_json TEXT NOT NULL, coupon_code TEXT,
            cart_json TEXT NOT NULL, total TEXT NOT NULL,
            expires_at INTEGER NOT NULL, order_id INTEGER
        );
        CREATE INDEX IF NOT EXISTS v2_checkout_expiry ON v2_checkout_quotes(expires_at);
        """)
        conn.commit()

def verify() -> None:
    schema.validate_shopping_schema()
    schema._validate_database(database.get_account_database_path(),schema.REQUIRED_ACCOUNT_COLUMNS)
    schema._validate_database(database.get_account_database_path(),{
        "v2_sessions":{"token_hash","email","credential_version","expires_at"},
        "v2_rate_limits":{"scope","window_start","attempts"},
        "v3_verified_emails":{"email","verified_at"},
        "v3_email_codes":{"email","purpose","otp_hash","credential_version","expires_at","attempts","used"},
        "v3_chats":{"owner","messages_json","updated_at","version"}
    })
    schema._validate_database(database.DB_PATH,{"v3_guest_merges":{"merge_id","user_id","adjustments"},"v3_order_snapshots":{"order_id","address_json","items_json"},"v2_checkout_quotes":{"token_hash","user_id","address_id","address_json","coupon_code","cart_json","total","expires_at","order_id"}})
