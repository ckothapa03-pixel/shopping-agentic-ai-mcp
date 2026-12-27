"""Copy an existing Shopwise installation into isolated local development data."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("shopping.db", "accounts.sqlite3")


def check_database(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError(f"Integrity check failed: {path.name}")
        if connection.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError(f"Foreign key violations found: {path.name}")


def setup(source: Path, root: Path = ROOT):
    source = source.expanduser().resolve()
    target = root / "data"
    if target.exists() or target.is_symlink():
        raise RuntimeError("data already exists. Setup will not overwrite it.")
    for name in NAMES:
        path = source / name
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Missing or empty source database: {path}")
    staging = Path(tempfile.mkdtemp(prefix=".data-staging-", dir=root))
    try:
        for name in NAMES:
            src = (source / name).resolve()
            dest = staging / name
            with closing(sqlite3.connect(src.as_uri() + "?mode=ro", uri=True)) as original:
                with closing(sqlite3.connect(dest)) as copy:
                    original.backup(copy)
            check_database(dest)
        env = dict(os.environ, SHOPWISE_DB_PATH=str(staging / NAMES[0]),
                   SHOPPING_AUTH_DB=str(staging / NAMES[1]))
        subprocess.run([sys.executable, "-c",
                        "from app.migrations.schema import initialize,verify; initialize(); verify()"],
                       cwd=root / "backend", env=env, check=True)
        for name in NAMES:
            check_database(staging / name)
        (staging / ".shopwise-v2").write_text("local development data\n", encoding="utf-8")
        if target.exists() or target.is_symlink():
            raise RuntimeError("data appeared during setup. Refusing to overwrite.")
        staging.rename(target)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    print("V2 database copies are ready. Original databases were opened read-only.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="Original project directory containing both databases. Stop the old app first.")
    args = parser.parse_args()
    try:
        setup(args.source)
    except (OSError, RuntimeError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        sys.exit(f"Setup stopped: {exc}")
