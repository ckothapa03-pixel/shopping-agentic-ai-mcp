"""Recover existing product pictures and clearly labeled legacy type illustrations."""

from pathlib import Path
import argparse
import json
import re
import shutil
import sqlite3
from contextlib import closing
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
RASTER = {".jpg", ".jpeg", ".png", ".webp"}
# Existing exact product photo associations from the original Shopwise project.
EXACT = {
    100: "logitech-g502.png",
    64: "kingston-nvme-ssd.jpg",
    81: "tp-wa855re.jpg",
    80: "tp-c1200.jpg",
    53: "samsung-buds.png",
    60: "samsung-t7.jpg",
}


def safe_svg(path: Path) -> bool:
    try:
        tree = ET.parse(path)
        for item in tree.iter():
            name = item.tag.split("}")[-1].lower()
            if name in {"script", "foreignobject", "iframe", "style", "image", "use"}:
                return False
            for key, value in item.attrib.items():
                key = key.split("}")[-1].lower()
                if (
                    key.startswith("on")
                    or key in {"href", "src"}
                    or ("url(" in value and not re.fullmatch(r"url\(#[\w-]+\)", value))
                ):
                    return False
        return True
    except (ET.ParseError, OSError):
        return False


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def has_phrase(name, phrase):
    return any(
        name[i : i + len(phrase)] == phrase for i in range(len(name) - len(phrase) + 1)
    )


def recover(source: Path, root: Path = ROOT):
    # Resolve paths from the actual project; read the V2 database in read-only mode.
    pictures = source / "assets" / "images" / "products"
    if not pictures.is_dir():
        raise RuntimeError("Original assets/images/products folder not found.")
    db = root / "data" / "shopping.db"
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        rows = conn.execute("SELECT id,name FROM products").fetchall()
    media = root / "frontend" / "public" / "media"
    media.mkdir(parents=True, exist_ok=True)
    path = media / "manifest.json"
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(manifest, dict):
            raise ValueError("Media manifest must be an object")
    except FileNotFoundError:
        manifest = {}

    def valid_existing(key):
        current = manifest.get(key, "")
        return (
            isinstance(current, str)
            and bool(re.fullmatch(r"/media/[A-Za-z0-9_.-]+", current))
            and (media / Path(current).name).is_file()
        )

    def copy(src, dest, key):
        if (
            not src.is_file()
            or src.is_symlink()
            or not 0 < src.stat().st_size <= 20 * 1024 * 1024
        ):
            return False
        if src.suffix.lower() == ".svg" and not safe_svg(src):
            return False
        shutil.copy2(src, media / dest)
        manifest[key] = "/media/" + dest
        return True

    types = sorted(
        (pictures / "types").glob("*.svg"),
        key=lambda item: (-len(words(item.stem)), item.name),
    )
    actual = illustrations = 0
    for pid, name in rows:
        key = str(pid)
        if not valid_existing(key):
            candidates = [pictures / EXACT[pid]] if pid in EXACT else []
            candidates += [pictures / "catalog" / (key + ext) for ext in sorted(RASTER)]
            for item in candidates:
                if copy(item, f"product-{pid}{item.suffix.lower()}", key):
                    break
        if valid_existing(key):
            actual += 1
            continue
        illustration = "illustration:" + key
        if not valid_existing(illustration):
            for item in types:
                if words(item.stem) and has_phrase(words(name), words(item.stem)):
                    if copy(item, "illustration-" + key + ".svg", illustration):
                        break
        if valid_existing(illustration):
            illustrations += 1
    temp = path.with_suffix(".json.new")
    temp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)
    print(
        f"Catalog media: {actual} exact photos, {illustrations} labeled illustrations, {len(rows) - actual - illustrations} unavailable."
    )
    return actual, illustrations


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    recover(args.source.resolve())
