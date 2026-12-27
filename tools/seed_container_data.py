"""Initialize a new container volume from the read-only staging snapshot."""
import os
from pathlib import Path
import shutil
import sqlite3
from contextlib import closing

NAMES = ("shopping.db", "accounts.sqlite3")


def seed(source: Path, target: Path, uid: int, gid: int) -> None:
    marker = target / ".shopwise-v2"
    if marker.is_file() and all((target / name).is_file() for name in NAMES):
        return
    if any(target.iterdir()):
        raise RuntimeError("Container data volume is not empty; refusing to overwrite.")
    if not (source / ".shopwise-v2").is_file():
        raise RuntimeError("Run tools/prepare_staging.py first.")
    for name in NAMES:
        src = source / name
        if not src.is_file() or src.is_symlink():
            raise RuntimeError(f"Missing source {name}")
        with closing(sqlite3.connect(src.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
            if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError(f"Invalid source {name}")
    for name in NAMES:
        dst = target / name
        shutil.copyfile(source / name, dst)
        os.chmod(dst, 0o600)
        os.chown(dst, uid, gid)
    marker.write_text("initialized container staging data\n", encoding="utf-8")
    os.chown(marker, uid, gid)
    os.chown(target, uid, gid)
    os.chmod(target, 0o700)


if __name__ == "__main__":
    seed(Path("/seed"), Path("/data"), 10001, 10001)
