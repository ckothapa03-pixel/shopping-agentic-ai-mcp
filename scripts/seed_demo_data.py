"""Create disposable Shopwise demo databases with fictional data."""

import argparse
from contextlib import closing
import hashlib
import os
from pathlib import Path
import secrets
import sqlite3
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.shopping.authentication import PASSWORD_ITERATIONS

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo-password-123"

SHOPPING_SCHEMA = """
CREATE TABLE users (
    user_id TEXT PRIMARY KEY, full_name TEXT NOT NULL, email TEXT NOT NULL,
    phone TEXT, created_at TEXT NOT NULL, is_active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE categories (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, slug TEXT NOT NULL,
    description TEXT
);
CREATE TABLE brands (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE products (
    id INTEGER PRIMARY KEY, sku TEXT NOT NULL, name TEXT NOT NULL,
    description TEXT, category_id INTEGER NOT NULL, brand_id INTEGER NOT NULL,
    price REAL NOT NULL, mrp REAL NOT NULL, stock INTEGER NOT NULL,
    rating_avg REAL NOT NULL DEFAULT 0, rating_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE cart_items (
    user_id TEXT NOT NULL, product_id INTEGER NOT NULL, quantity INTEGER NOT NULL,
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, product_id)
);
CREATE TABLE addresses (
    id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, label TEXT NOT NULL,
    line1 TEXT NOT NULL, city TEXT NOT NULL, state TEXT NOT NULL,
    pincode TEXT NOT NULL, is_default INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY, user_id TEXT NOT NULL, address_id INTEGER,
    status TEXT NOT NULL, payment_method TEXT NOT NULL, coupon_code TEXT,
    subtotal REAL NOT NULL, discount REAL NOT NULL DEFAULT 0,
    shipping_fee REAL NOT NULL DEFAULT 0, total REAL NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE order_items (
    id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL, unit_price REAL NOT NULL
);
CREATE TABLE coupons (
    code TEXT PRIMARY KEY, description TEXT NOT NULL,
    discount_percent INTEGER NOT NULL, min_order_value REAL NOT NULL DEFAULT 0,
    max_discount REAL NOT NULL, valid_until TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE wishlists (
    user_id TEXT NOT NULL, product_id INTEGER NOT NULL,
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, product_id)
);
CREATE TABLE reviews (
    id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL, user_id TEXT,
    rating INTEGER, title TEXT, body TEXT, created_at TEXT
);
CREATE TABLE rag_documents (
    id INTEGER PRIMARY KEY, source_name TEXT UNIQUE NOT NULL,
    document_type TEXT NOT NULL, content TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE rag_chunks (
    id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL, chunk_text TEXT NOT NULL, embedding TEXT
);
"""

ACCOUNT_SCHEMA = """
CREATE TABLE accounts (
    email TEXT PRIMARY KEY, full_name TEXT NOT NULL, password_salt BLOB NOT NULL,
    password_hash BLOB NOT NULL, recovery_code_hash TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE identity_mappings (
    account_email TEXT PRIMARY KEY, user_id TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE password_reset_otps (
    id INTEGER PRIMARY KEY, email TEXT NOT NULL, otp_hash TEXT NOT NULL,
    expires_at TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
    used INTEGER NOT NULL DEFAULT 0 CHECK (used IN (0, 1))
);
CREATE INDEX idx_password_reset_otps_email
ON password_reset_otps (email, used, expires_at);
"""

CATEGORIES = (
    ("Cables", "cables"),
    ("Gaming", "gaming"),
    ("Headphones", "headphones"),
    ("Laptop", "laptop"),
    ("Mice & Keyboard", "mice-keyboard"),
    ("Monitor", "monitor"),
    ("Networking", "networking"),
    ("Smart Home", "smart-home"),
    ("Storage", "storage"),
    ("Wearable", "wearable"),
)

BRANDS = ("Aster", "ByteCraft", "NovaTech", "Orbit", "Zenith")

PRODUCTS = (
    ("USB-C Braided Cable", 1, 1, 299, 499, 42, 4.4),
    ("HDMI 2.1 Cable", 1, 2, 499, 699, 0, 4.2),
    ("100W USB-C Charger", 1, 3, 1299, 1799, 18, 4.5),
    ("Wireless Gaming Mouse", 2, 4, 1499, 1999, 22, 4.6),
    ("Mechanical Gaming Keyboard", 2, 5, 3999, 4999, 12, 4.7),
    ("Gaming Headset", 2, 1, 2499, 3299, 0, 4.4),
    ("Noise Cancelling Headphones", 3, 2, 8999, 10999, 6, 4.5),
    ("Studio Headphones", 3, 3, 5999, 7499, 10, 4.3),
    ("Everyday Ultrabook", 4, 4, 71999, 79999, 8, 4.6),
    ("Everyday Laptop", 4, 5, 42999, 49999, 5, 4.2),
    ("Laptop Sleeve", 4, 1, 899, 1199, 30, 4.0),
    ("Wireless Mouse and Keyboard Set", 5, 2, 1299, 1699, 28, 4.1),
    ("Ergonomic Wireless Mouse", 5, 3, 999, 1399, 16, 4.3),
    ("Compact Mechanical Keyboard", 5, 4, 3499, 4299, 9, 4.5),
    ("27-inch QHD Monitor", 6, 5, 16999, 19999, 11, 4.5),
    ("24-inch Full HD Monitor", 6, 1, 9999, 12999, 16, 4.3),
    ("4K USB-C Monitor", 6, 2, 34999, 39999, 0, 4.7),
    ("Wi-Fi 6 Router", 7, 3, 3999, 4999, 15, 4.4),
    ("Mesh Wi-Fi System", 7, 4, 10999, 13999, 7, 4.2),
    ("Smart Plug", 8, 5, 799, 999, 33, 4.1),
    ("Smart Bulb Starter Kit", 8, 1, 1499, 1999, 24, 3.8),
    ("Indoor Smart Camera", 8, 2, 2999, 3799, 9, 4.3),
    ("Portable 1TB SSD", 9, 3, 5499, 6999, 13, 4.6),
    ("Internal 1TB SSD", 9, 4, 6999, 8999, 14, 4.5),
    ("External 2TB Hard Drive", 9, 5, 4999, 5999, 0, 4.0),
    ("Fitness Band", 10, 1, 2999, 3999, 25, 4.2),
    ("Smartwatch", 10, 2, 12999, 15999, 8, 4.6),
    ("Portable Power Bank", 10, 3, 1599, 2199, 19, 4.3),
)

RAG_CONTENT = (
    "Shopwise demo shipping information. Orders are packed within two business "
    "days and delivery estimates are shown at checkout.",
    "Shopwise demo returns information. Unused products may be returned within "
    "seven days of delivery when kept in their original packaging.",
    "Shopwise demo payment information. Cash on delivery is available for "
    "eligible orders and is confirmed during checkout.",
)


def _create_shopping_database(path: Path) -> None:
    timestamp = "2026-01-01T00:00:00+00:00"
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executescript(SHOPPING_SCHEMA)
        connection.executemany(
            "INSERT INTO categories (id, name, slug, description) VALUES (?, ?, ?, ?)",
            [
                (index, name, slug, f"Demo {name.lower()} products.")
                for index, (name, slug) in enumerate(CATEGORIES, start=1)
            ],
        )
        connection.executemany(
            "INSERT INTO brands (id, name) VALUES (?, ?)",
            [(index, brand) for index, brand in enumerate(BRANDS, start=1)],
        )
        connection.execute(
            """
            INSERT INTO users (user_id, full_name, email, phone, created_at, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            ("USR-DEMO", "Demo Shopper", DEMO_EMAIL, None, timestamp),
        )
        connection.execute(
            """
            INSERT INTO addresses (user_id, label, line1, city, state, pincode, is_default)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            ("USR-DEMO", "Home", "123 Demo Road", "Pune", "Maharashtra", "411001"),
        )
        connection.executemany(
            """
            INSERT INTO products
                (id, sku, name, description, category_id, brand_id, price, mrp,
                 stock, rating_avg, rating_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    index,
                    f"DEMO-{index:03d}",
                    name,
                    f"Fictional demo catalog listing for {name}.",
                    category_id,
                    brand_id,
                    price,
                    mrp,
                    stock,
                    rating,
                    12 + index,
                    timestamp,
                )
                for index, (
                    name,
                    category_id,
                    brand_id,
                    price,
                    mrp,
                    stock,
                    rating,
                ) in enumerate(PRODUCTS, start=1)
            ],
        )
        connection.execute(
            """
            INSERT INTO coupons
                (code, description, discount_percent, min_order_value, max_discount,
                 valid_until, is_active)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            ("WELCOME10", "Demo welcome discount", 10, 1000, 500, "2099-12-31"),
        )
        connection.execute(
            """
            INSERT INTO reviews
                (product_id, user_id, rating, title, body, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (1, "USR-DEMO", 5, "Great cable", "A useful fictional demo review.", timestamp),
        )
        document = (
            " ".join(RAG_CONTENT)
        )
        cursor = connection.execute(
            """
            INSERT INTO rag_documents (source_name, document_type, content, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            ("shopwise-demo-policy", "faq", document, timestamp),
        )
        connection.executemany(
            """
            INSERT INTO rag_chunks (document_id, chunk_index, chunk_text)
            VALUES (?, ?, ?)
            """,
            [
                (cursor.lastrowid, index, content)
                for index, content in enumerate(RAG_CONTENT)
            ],
        )


def _create_account_database(path: Path) -> None:
    salt = secrets.token_bytes(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        DEMO_PASSWORD.encode("utf-8"),
        salt,
        PASSWORD_ITERATIONS,
    )
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.executescript(ACCOUNT_SCHEMA)
        connection.execute(
            """
            INSERT INTO accounts
                (email, full_name, password_salt, password_hash, recovery_code_hash)
            VALUES (?, ?, ?, ?, NULL)
            """,
            (DEMO_EMAIL, "Demo Shopper", salt, password_hash),
        )
        connection.execute(
            "INSERT INTO identity_mappings (account_email, user_id) VALUES (?, ?)",
            (DEMO_EMAIL, "USR-DEMO"),
        )


def seed_demo_data(
    shopping_db_path: Path | str,
    account_db_path: Path | str,
    *,
    force: bool = False,
) -> tuple[Path, Path]:
    """Create both demo databases at explicit paths."""
    shopping_path = Path(shopping_db_path).expanduser().resolve()
    account_path = Path(account_db_path).expanduser().resolve()
    if shopping_path == account_path:
        raise ValueError("Shopping and account databases must use different paths.")

    existing = [path for path in (shopping_path, account_path) if path.exists()]
    if existing and not force:
        raise FileExistsError(
            "Refusing to overwrite existing database file(s): "
            + ", ".join(str(path) for path in existing)
            + ". Rerun with --force to replace them."
        )

    for path in existing:
        path.unlink()
    shopping_path.parent.mkdir(parents=True, exist_ok=True)
    account_path.parent.mkdir(parents=True, exist_ok=True)
    _create_shopping_database(shopping_path)
    _create_account_database(account_path)
    return shopping_path, account_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace existing demo database files",
    )
    args = parser.parse_args(argv)
    shopping_path = Path(
        os.environ.get("SHOPWISE_DB_PATH", PROJECT_ROOT / "shopping.db")
    )
    account_path = Path(
        os.environ.get("SHOPPING_AUTH_DB", PROJECT_ROOT / "accounts.sqlite3")
    )
    try:
        seeded_paths = seed_demo_data(
            shopping_path,
            account_path,
            force=args.force,
        )
    except FileExistsError as error:
        print(str(error), file=sys.stderr)
        return 1

    print(f"Created demo databases: {seeded_paths[0]} and {seeded_paths[1]}")
    print(f"Demo login email: {DEMO_EMAIL}")
    print("Demo password is configured in the seeding script constants.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
