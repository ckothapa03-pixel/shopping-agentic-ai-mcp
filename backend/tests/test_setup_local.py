"""Exercise setup against temporary fixture sources; no real customer data."""
import hashlib
from pathlib import Path
import shutil
import tempfile
import unittest
import sys
from tests.database_fixture import create_shopwise_databases

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT / "tools"))
from setup_local import setup

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

class SetupTest(unittest.TestCase):
    def test_setup_preserves_source_and_refuses_overwrite(self):
        shop,accounts=create_shopwise_databases(self)
        with tempfile.TemporaryDirectory() as directory:
            temp=Path(directory)
            origin=temp/"original"
            origin.mkdir()
            new=temp/"new"
            new.mkdir()
            shutil.copyfile(shop,origin/"shopping.db")
            shutil.copyfile(accounts,origin/"accounts.sqlite3")
            shutil.copytree(ROOT/"backend"/"app",new/"backend"/"app",ignore=shutil.ignore_patterns("__pycache__"))
            originals={p.name:digest(p) for p in origin.iterdir()}
            setup(origin,new)
            self.assertTrue((new/"data"/".shopwise-v2").is_file())
            self.assertEqual(originals,{p.name:digest(p) for p in origin.iterdir()})
            with self.assertRaisesRegex(RuntimeError,"will not overwrite"):
                setup(origin,new)
            self.assertEqual(originals,{p.name:digest(p) for p in origin.iterdir()})
