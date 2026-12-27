"""A numeric image filename is not proof of product identity."""

import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "import_media", ROOT / "tools/import_media.py"
)
media_import = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(media_import)


class MediaImportTests(unittest.TestCase):
    def test_stale_numeric_mapping_rejected_and_named_image_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").mkdir()
            with closing(sqlite3.connect(root / "data/shopping.db")) as conn:
                conn.execute("CREATE TABLE products(id INTEGER PRIMARY KEY,name TEXT)")
                conn.executemany(
                    "INSERT INTO products VALUES(?,?)",
                    [(1, "Laptop Backpack"), (2, "Gaming Mouse")],
                )
                conn.commit()
            source = root / "legacy"
            photos = source / "assets/images/products"
            (photos / "catalog").mkdir(parents=True)
            (photos / "catalog/1.jpg").write_bytes(b"unverified")
            (photos / "gaming-mouse.jpg").write_bytes(b"named")
            target = root / "frontend/public/media"
            target.mkdir(parents=True)
            (target / "product-1.jpg").write_bytes(b"wrong")
            (target / "manifest.json").write_text(
                json.dumps({"1": "/media/product-1.jpg"})
            )
            self.assertEqual(media_import.recover(source, root), (1, 0))
            manifest = json.loads((target / "manifest.json").read_text())
            self.assertNotIn("1", manifest)
            self.assertEqual(manifest["2"], "/media/matched-product-2.jpg")
