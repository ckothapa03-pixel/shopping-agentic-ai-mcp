"""Recover existing product pictures and clearly labeled legacy type illustrations."""

from pathlib import Path
import argparse
import ast
import json
import re
import shutil
import sqlite3
from contextlib import closing
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
RASTER = {".jpg", ".jpeg", ".png", ".webp"}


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


def original_named_images(source: Path) -> dict[str, str]:
    """Read the original user's explicit name-to-filename mapping as data."""
    path = source / "app" / "ui" / "product_images.py"
    if not path.is_file():
        return {}
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for node in tree.body:
            if (
                isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.target.id == "PRODUCT_IMAGES_BY_NAME"
            ):
                mapping = ast.literal_eval(node.value)
                return {
                    str(key).strip().casefold(): value
                    for key, value in mapping.items()
                    if isinstance(value, str)
                }
    except (SyntaxError, ValueError, OSError, TypeError, AttributeError):
        return {}
    return {}


def recover(source: Path, root: Path = ROOT):
    pictures = source / "assets" / "images" / "products"
    db = root / "data" / "shopping.db"
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        rows = conn.execute("SELECT id,name FROM products").fetchall()
    media = root / "frontend" / "public" / "media"
    media.mkdir(parents=True, exist_ok=True)
    path = media / "manifest.json"
    try:
        previous = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(previous, dict):
            raise ValueError("Media manifest must be an object")
    except FileNotFoundError:
        previous = {}
    # Numeric files may depict an unrelated product. Retain category assets only;
    # rebuild ALL product entries from name-linked original assets, never ID alone.
    manifest = {
        key: value for key, value in previous.items() if key.startswith("category:")
    }

    def copy(src, dest, key):
        if (
            not src.is_file()
            or src.is_symlink()
            or not src.resolve().is_relative_to(pictures.resolve())
            or not 0 < src.stat().st_size <= 20 * 1024 * 1024
        ):
            return False
        if src.suffix.lower() == ".svg" and not safe_svg(src):
            return False
        shutil.copy2(src, media / dest)
        manifest[key] = "/media/" + dest
        return True

    named = original_named_images(source)
    # Exact full product-name filenames are acceptable; bare numerical filenames
    # and approximate keyword matches are not accepted as product photographs.
    raster_by_name = {}
    if pictures.is_dir():
        for item in pictures.rglob("*"):
            if (
                item.suffix.lower() in RASTER
                and "types" not in item.relative_to(pictures).parts
            ):
                normalized = " ".join(words(item.stem))
                if normalized and not normalized.isdecimal():
                    raster_by_name.setdefault(normalized, []).append(item)
    types = sorted(
        (pictures / "types").glob("*.svg"),
        key=lambda item: (-len(words(item.stem)), item.name),
    )
    accessories = {
        "table",
        "backpack",
        "stand",
        "sleeve",
        "bag",
        "case",
        "cover",
        "mount",
        "webcam",
    }
    actual = illustrations = 0
    for pid, name in rows:
        key = str(pid)
        label = str(name).strip()
        filename = named.get(label.casefold())
        candidates = []
        if (
            filename
            and Path(filename).name == filename
            and Path(filename).suffix.lower() in RASTER
        ):
            candidates.append(pictures / filename)
        exact = raster_by_name.get(" ".join(words(label)), [])
        if len(exact) == 1:
            candidates.extend(exact)
        for item in candidates:
            if copy(item, f"matched-product-{pid}{item.suffix.lower()}", key):
                actual += 1
                break
        if key in manifest:
            continue
        tokens = words(label)
        for item in types:
            phrase = words(item.stem)
            if not phrase or not has_phrase(tokens, phrase):
                continue
            # Avoid using a generic laptop picture for bags, stands or tables.
            if set(tokens) & accessories and not set(phrase) & accessories:
                continue
            if copy(item, f"type-{pid}.svg", "illustration:" + key):
                illustrations += 1
                break
    temp = path.with_suffix(".json.new")
    temp.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)
    print(
        f"Media: {actual} name-matched photos, {illustrations} labeled illustrations, {len(rows) - actual - illustrations} unavailable. Unverified numeric mappings removed."
    )
    return actual, illustrations


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    recover(args.source.resolve())
