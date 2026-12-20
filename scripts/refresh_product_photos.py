"""Pick better stock photos for the 28 products and make them easy to review.

Usage (PowerShell, project root, key set in the same terminal):
    $env:PIXABAY_API_KEY = "your-pixabay-key"
    python scripts\\refresh_product_photos.py               # all 28 products
    python scripts\\refresh_product_photos.py --ids 5,13    # only these ids
    python scripts\\refresh_product_photos.py --ids 5 --skip 1   # next-best photo for id 5
"""
import argparse
import io
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = PROJECT_ROOT / "assets" / "images" / "products" / "catalog"
PICKS_FILE = OUTPUT_DIR / "picks.json"
MAX_SIDE = 800
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

GENERIC_BAD = {
    "room", "interior", "setup", "workspace", "office", "desk", "home office",
    "typewriter", "vintage", "retro", "old", "antique", "illustration",
    "vector", "3d", "render", "icon", "logo", "cartoon", "drawing", "art",
    "apple", "iphone", "ipad", "macbook", "imac", "mac", "google", "microsoft",
    "samsung", "sony", "logitech", "windows", "gamer", "gaming room", "studio",
    "bedroom", "living room", "coffee", "plant", "flowers", "people", "woman",
    "man", "girl", "boy", "child", "baby",
}
ANIMALS = {"animal", "rodent", "rat", "hamster", "mickey", "nature", "field", "cute"}

PRODUCTS = {
    1: ("USB-C Braided Cable", "usb cable", [["cable"]], set()),
    2: ("HDMI 2.1 Cable", "hdmi cable", [["hdmi", "cable"]], set()),
    3: ("100W USB-C Charger", "usb charger", [["charger", "adapter", "plug"]], {"car", "solar"}),
    4: ("Wireless Gaming Mouse", "gaming mouse", [["mouse"]], ANIMALS),
    5: ("Mechanical Gaming Keyboard", "mechanical keyboard", [["keyboard"]], {"piano", "music", "synthesizer", "keys", "hand"}),
    6: ("Gaming Headset", "gaming headset", [["headset", "headphone"]], set()),
    7: ("Noise Cancelling Headphones", "headphones", [["headphone"]], {"music", "listening", "dj", "ear"}),
    8: ("Studio Headphones", "studio headphones", [["headphone"]], {"dj", "ear"}),
    9: ("Everyday Ultrabook", "laptop", [["laptop", "notebook"]], {"hand", "typing"}),
    10: ("Everyday Laptop", "notebook computer", [["laptop", "notebook"]], {"hand", "typing"}),
    11: ("Laptop Sleeve", "laptop sleeve", [["sleeve", "bag", "case", "cover"]], set()),
    12: ("Wireless Mouse and Keyboard Set", "wireless keyboard mouse", [["keyboard"], ["mouse"]], ANIMALS),
    13: ("Ergonomic Wireless Mouse", "computer mouse", [["mouse"]], ANIMALS),
    14: ("Compact Mechanical Keyboard", "keyboard", [["keyboard"]], {"piano", "music", "synthesizer", "hand"}),
    15: ("27-inch QHD Monitor", "computer monitor", [["monitor", "display", "screen"]], {"tv", "television"}),
    16: ("24-inch Full HD Monitor", "monitor screen", [["monitor", "display", "screen"]], {"tv", "television"}),
    17: ("4K USB-C Monitor", "4k monitor", [["monitor", "display", "screen"]], {"tv", "television"}),
    18: ("Wi-Fi 6 Router", "wifi router", [["router"]], set()),
    19: ("Mesh Wi-Fi System", "wifi router", [["router", "wifi", "wi-fi"]], set()),
    20: ("Smart Plug", "smart plug", [["plug", "socket", "outlet"]], {"tree", "hiking", "camping"}),
    21: ("Smart Bulb Starter Kit", "light bulb", [["bulb", "lamp", "led"]], {"idea", "creative", "think", "brain", "concept"}),
    22: ("Indoor Smart Camera", "security camera", [["camera", "cctv", "surveillance"]], {"photographer", "dslr", "lens", "photography"}),
    23: ("Portable 1TB SSD", "ssd", [["ssd", "drive", "storage"]], set()),
    24: ("Internal 1TB SSD", "ssd drive", [["ssd", "drive", "storage"]], set()),
    25: ("External 2TB Hard Drive", "external hard drive", [["hard drive", "hdd", "drive", "disk"]], set()),
    26: ("Fitness Band", "fitness tracker", [["tracker", "band", "fitness", "wristband"]], set()),
    27: ("Smartwatch", "smartwatch", [["smartwatch", "watch"]], {"clock", "analog"}),
    28: ("Portable Power Bank", "power bank", [["power bank", "powerbank", "battery", "charger"]], set()),
}


def tag_list(hit):
    return [tag.strip().lower() for tag in str(hit.get("tags", "")).split(",") if tag.strip()]


def matches_group(tags, group):
    return any(word in tag for word in group for tag in tags)


def select_candidates(hits, groups, extra_bad, used_ids):
    bad = GENERIC_BAD | set(extra_bad)
    good = []
    for hit in hits:
        if hit.get("id") in used_ids:
            continue
        tags = tag_list(hit)
        if any(bad_word == tag or bad_word in tag.split() for tag in tags for bad_word in bad):
            continue
        if not all(matches_group(tags, group) for group in groups):
            continue
        width, height = hit.get("imageWidth", 0), hit.get("imageHeight", 0)
        if width and height and not (0.6 <= width / height <= 2.2):
            continue
        good.append(hit)
    return good


def http_get(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 429 and attempt < 3:
                print("   rate limited, waiting 60 seconds...")
                time.sleep(60)
                continue
            raise RuntimeError(f"HTTP {error.code}: {error.reason}") from None
        except urllib.error.URLError as error:
            raise RuntimeError(f"network error: {error.reason}") from None
    raise RuntimeError("gave up after retries")


def search(api_key, query):
    params = urllib.parse.urlencode({
        "key": api_key, "q": query, "image_type": "photo", "per_page": 40,
        "safesearch": "true", "order": "popular", "min_width": 600,
    })
    data = json.loads(http_get(f"https://pixabay.com/api/?{params}"))
    return data.get("hits", [])


def save_jpeg(data, target):
    try:
        from PIL import Image
        image = Image.open(io.BytesIO(data)).convert("RGB")
        image.thumbnail((MAX_SIDE, MAX_SIDE))
        buffer = io.BytesIO()
        image.save(buffer, "JPEG", quality=82, optimize=True)
        data = buffer.getvalue()
    except ImportError:
        pass
    temp = target.with_suffix(".tmp")
    temp.write_bytes(data)
    os.replace(temp, target)


def load_picks():
    if PICKS_FILE.exists():
        return {int(k): v for k, v in json.loads(PICKS_FILE.read_text(encoding="utf-8")).items()}
    return {}


def write_outputs(picks):
    PICKS_FILE.write_text(json.dumps(picks, indent=2, sort_keys=True), encoding="utf-8")
    lines = ["# Image credits", "", "Product photos are stock photos from Pixabay (free to use).", ""]
    for product_id in sorted(picks):
        pick = picks[product_id]
        lines.append(f"- {product_id} {pick['name']}: {pick['user']} - {pick['pageURL']}")
    (OUTPUT_DIR / "CREDITS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_review_page(picks, report):
    rows = []
    for product_id in sorted(PRODUCTS):
        name = PRODUCTS[product_id][0]
        pick = picks.get(product_id)
        note = report.get(product_id, "")
        photo = OUTPUT_DIR / f"{product_id}.jpg"
        image = f'<img src="{photo.as_uri()}">' if photo.exists() else "<b>missing</b>"
        tags = pick["tags"] if pick else ""
        rows.append(
            f'<div class="card">{image}<h3>{product_id}. {name}</h3>'
            f'<p class="tags">{tags}</p><p class="note">{note}</p>'
            f'<code>python scripts\\refresh_product_photos.py --ids {product_id} --skip 1</code></div>'
        )
    html = (
        "<!doctype html><meta charset=utf-8><title>Product photo review</title>"
        "<style>body{font-family:sans-serif;background:#f4f7f8;margin:16px}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px}"
        ".card{background:#fff;border:1px solid #d9e2e1;border-radius:8px;padding:10px}"
        "img{width:100%;height:170px;object-fit:cover;border-radius:6px}"
        "h3{font-size:14px;margin:8px 0 4px}.tags{font-size:11px;color:#667}"
        ".note{font-size:12px;color:#b00020}code{font-size:10px;color:#555;word-break:break-all}</style>"
        "<h2>Check each photo matches its product name. If one is wrong, run the command under it "
        "(add 1 more to --skip each time, for example --skip 2, to try the next photo).</h2>"
        f'<div class="grid">{"".join(rows)}</div>'
    )
    path = Path(tempfile.gettempdir()) / "product_photo_review.html"
    path.write_text(html, encoding="utf-8")
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ids", help="comma-separated product ids (default: all)")
    parser.add_argument("--skip", type=int, default=0, help="use the Nth next-best match instead of the best")
    parser.add_argument("--no-open", action="store_true", help="do not open the review page")
    args = parser.parse_args()
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not api_key:
        print("Set PIXABAY_API_KEY in this terminal first.")
        return 1
    ids = [int(i) for i in args.ids.split(",")] if args.ids else sorted(PRODUCTS)
    unknown = [i for i in ids if i not in PRODUCTS]
    if unknown:
        print(f"Unknown product ids: {unknown}")
        return 1
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    picks = load_picks()
    used = {pick["pixabay_id"] for pid, pick in picks.items() if pid not in ids}
    report = {}
    for product_id in ids:
        name, query, groups, extra_bad = PRODUCTS[product_id]
        try:
            hits = search(api_key, query)
            candidates = select_candidates(hits, groups, extra_bad, used)
            if not candidates:
                report[product_id] = "No clean match found - download a photo yourself and save it as this id.jpg"
                print(f"MISS {product_id} {name}")
                time.sleep(2.5)
                continue
            hit = candidates[min(args.skip, len(candidates) - 1)]
            save_jpeg(http_get(hit["webformatURL"]), OUTPUT_DIR / f"{product_id}.jpg")
            used.add(hit["id"])
            picks[product_id] = {
                "name": name, "pixabay_id": hit["id"], "user": hit.get("user", "unknown"),
                "pageURL": hit.get("pageURL", ""), "tags": hit.get("tags", ""),
            }
            report[product_id] = f"{len(candidates)} clean matches found"
            print(f"ok   {product_id} {name}  [{hit.get('tags', '')}]")
        except Exception as error:
            report[product_id] = f"failed: {error}"
            print(f"FAIL {product_id} {name}: {error}")
        time.sleep(2.5)
    write_outputs(picks)
    page = write_review_page(picks, report)
    print(f"\nReview page: {page}")
    if not args.no_open:
        webbrowser.open(page.as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
