"""Make private, independent SQLite copies for local container rehearsal."""

from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import migrate_local_environment
from setup_local import check_database


def prepare(root: Path = ROOT) -> Path:
    source = root / "data"
    deploy = root / "deploy"
    target = deploy / "staging-data"
    if not (source / ".shopwise-v2").is_file():
        raise RuntimeError("Existing V2 data is required.")
    if target.exists() or target.is_symlink():
        raise RuntimeError("Staging already exists; refusing to overwrite.")
    deploy.mkdir(exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".staging-data-", dir=deploy))
    try:
        for name in ("shopping.db", "accounts.sqlite3"):
            original = source / name
            if original.is_symlink() or not original.is_file():
                raise RuntimeError(f"Missing valid source {name}.")
            dest = temporary / name
            with closing(
                sqlite3.connect(original.resolve().as_uri() + "?mode=ro", uri=True)
            ) as src:
                with closing(sqlite3.connect(dest)) as dst:
                    src.backup(dst)
            check_database(dest)
        (temporary / ".shopwise-v2").write_text("isolated staging copy\n")
        if target.exists():
            raise RuntimeError("Staging appeared during preparation.")
        temporary.rename(target)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return target


if __name__ == "__main__":
    migrate_local_environment()
    print(f"Staging data ready: {prepare()}")
