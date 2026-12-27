"""Create isolated, explicitly synthetic catalog data for a fresh public clone.

No real customer records, API credentials, or network access are required.
Refuses to overwrite any existing data directory.
"""

from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from setup_local import setup
from tests.database_fixture import create_shopwise_databases

CATEGORIES = (
    "Audio",
    "Cables & Chargers",
    "Gaming",
    "Laptop Accessories",
    "Mice & Keyboards",
    "Monitors & Displays",
    "Networking",
    "Smart Home",
    "Storage",
    "Wearables & Mobile",
)
# Fictional brands, prices, ratings and stock for demonstration only.
PRODUCTS = [
    (
        1,
        "Acme Wireless Mouse",
        "Compact wireless mouse with adjustable sensitivity.",
        5,
        1,
        699,
        999,
        25,
        4.3,
    ),
    (
        2,
        "Northstar Mechanical Keyboard",
        "Compact keyboard with tactile switches.",
        5,
        2,
        1899,
        2499,
        12,
        4.6,
    ),
    (
        3,
        "Acme Gaming Mouse",
        "Wired RGB mouse with adjustable DPI.",
        3,
        1,
        1499,
        1999,
        18,
        4.7,
    ),
    (
        4,
        "Everyday Gaming Headset",
        "Wired headset with adjustable microphone.",
        3,
        3,
        1199,
        1799,
        8,
        4.4,
    ),
    (
        5,
        "Northstar Wireless Headphones",
        "Over-ear Bluetooth headphones.",
        1,
        2,
        1799,
        2499,
        16,
        4.5,
    ),
    (
        6,
        "Everyday Earbuds",
        "Compact wireless earbuds with charging case.",
        1,
        3,
        999,
        1499,
        0,
        4.1,
    ),
    (
        7,
        "Acme USB-C Charger 65W",
        "Compact USB-C wall charger.",
        2,
        1,
        1299,
        1999,
        25,
        4.4,
    ),
    (
        8,
        "Northstar USB-C Cable",
        "One-metre braided charging cable.",
        2,
        2,
        399,
        599,
        50,
        4.2,
    ),
    (9, "Everyday Laptop Stand", "Foldable aluminium stand.", 4, 3, 799, 1199, 19, 4.3),
    (
        10,
        "Acme 24-inch Monitor",
        "Full HD monitor with HDMI input.",
        6,
        1,
        7499,
        9999,
        6,
        4.5,
    ),
    (
        11,
        "Northstar Wi-Fi Router",
        "Dual-band wireless network router.",
        7,
        2,
        1799,
        2299,
        9,
        4.3,
    ),
    (
        12,
        "Everyday Wi-Fi Range Extender",
        "Compact wireless range extender.",
        7,
        3,
        999,
        1499,
        13,
        4.2,
    ),
    (13, "Acme Smart LED Bulb", "Wi-Fi RGB LED bulb.", 8, 1, 649, 899, 37, 4.4),
    (14, "Northstar 128GB Flash Drive", "USB storage drive.", 9, 2, 799, 1299, 30, 4.5),
    (
        15,
        "Everyday 500GB SSD",
        "Solid-state drive for storage upgrades.",
        9,
        3,
        2799,
        3499,
        11,
        4.5,
    ),
    (
        16,
        "Acme Fitness Watch",
        "Digital watch with step counter.",
        10,
        1,
        1599,
        2299,
        14,
        4.2,
    ),
]


def main():
    if (ROOT / "data").exists() or (ROOT / "data").is_symlink():
        sys.exit("Existing data directory detected. Demo setup will not overwrite it.")
    fixture = unittest.TestCase()
    try:
        shop, accounts = create_shopwise_databases(fixture)
        with closing(sqlite3.connect(shop)) as c:
            c.execute("DELETE FROM products")
            c.execute("DELETE FROM users")
            for index, name in enumerate(CATEGORIES, 1):
                c.execute(
                    "UPDATE categories SET name=?, slug=?, description=? WHERE id=?",
                    (
                        name,
                        name.lower().replace(" & ", "-").replace(" ", "-"),
                        "Synthetic demo category",
                        index,
                    ),
                )
            c.executemany(
                """INSERT INTO products
                (id,sku,name,description,category_id,brand_id,price,mrp,stock,rating_avg,rating_count,created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
                [
                    (
                        i,
                        f"DEMO-{i:03d}",
                        n,
                        desc,
                        cat,
                        brand,
                        price,
                        mrp,
                        stock,
                        rating,
                        0,
                    )
                    for i, n, desc, cat, brand, price, mrp, stock, rating in PRODUCTS
                ],
            )
            # Explicitly synthetic offers and reviews for browser regression checks.
            c.executemany(
                "INSERT INTO reviews(id,product_id,user_id,rating,title,body,created_at) VALUES(?,?,?,?,?,?,?)",
                [
                    (
                        1,
                        1,
                        None,
                        5,
                        "Great demo mouse",
                        "Synthetic review",
                        "2026-01-01",
                    ),
                    (
                        2,
                        1,
                        None,
                        2,
                        "Needs improvement",
                        "Synthetic review",
                        "2026-01-02",
                    ),
                ],
            )
            c.execute("UPDATE products SET rating_avg=3.5,rating_count=2 WHERE id=1")
            c.execute(
                """INSERT INTO coupons(code,description,discount_percent,min_order_value,max_discount,valid_until,is_active)
                   VALUES ('DEMO10','Synthetic coupon',10,0,100,'2099-01-01 00:00:00',1)"""
            )
            c.commit()
        with tempfile.TemporaryDirectory(prefix="shopwise-demo-source-") as directory:
            source = Path(directory)
            shutil.copyfile(shop, source / "shopping.db")
            shutil.copyfile(accounts, source / "accounts.sqlite3")
            setup(source, ROOT)
        print(
            "Synthetic demo catalog created. Register a new local account to test shopping."
        )
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    main()
