import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, quote_plus, urlencode, urlparse
from urllib.request import Request, urlopen

from PIL import Image, ImageOps


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PRODUCT_IMAGE_DIRECTORY = PROJECT_ROOT / "assets" / "images" / "products"
CATALOG_IMAGE_DIRECTORY = PRODUCT_IMAGE_DIRECTORY / "catalog"
PIXABAY_API_URL = "https://pixabay.com/api/"
MAX_IMAGE_DIMENSION = 800
MAX_IMAGE_SIZE = 200 * 1024
MAX_RATE_LIMIT_RETRIES = 3
RATE_LIMIT_RETRY_DELAY_SECONDS = 60
API_REQUEST_DELAY_SECONDS = 2
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)

PRODUCT_SEARCHES = (
    (1, "USB-C Braided Cable", "usb c cable", "cable"),
    (2, "HDMI 2.1 Cable", "hdmi cable", "hdmi"),
    (3, "100W USB-C Charger", "usb c charger", "charger"),
    (4, "Wireless Gaming Mouse", "gaming mouse", "mouse"),
    (5, "Mechanical Gaming Keyboard", "mechanical keyboard", "keyboard"),
    (6, "Gaming Headset", "gaming headset", "headset"),
    (7, "Noise Cancelling Headphones", "headphones", "headphone"),
    (8, "Studio Headphones", "studio headphones", "headphones"),
    (9, "Everyday Ultrabook", "laptop", "computer"),
    (10, "Everyday Laptop", "laptop computer", "laptop"),
    (11, "Laptop Sleeve", "laptop bag", "laptop"),
    (12, "Wireless Mouse and Keyboard Set", "wireless keyboard mouse", "keyboard mouse"),
    (13, "Ergonomic Wireless Mouse", "computer mouse", "mouse"),
    (14, "Compact Mechanical Keyboard", "keyboard", "computer keyboard"),
    (15, "27-inch QHD Monitor", "computer monitor", "monitor"),
    (16, "24-inch Full HD Monitor", "monitor desk", "monitor"),
    (17, "4K USB-C Monitor", "4k monitor", "monitor"),
    (18, "Wi-Fi 6 Router", "wifi router", "router"),
    (19, "Mesh Wi-Fi System", "wifi router modem", "wifi router"),
    (20, "Smart Plug", "smart plug", "plug"),
    (21, "Smart Bulb Starter Kit", "light bulb", "bulb"),
    (22, "Indoor Smart Camera", "security camera", "camera"),
    (23, "Portable 1TB SSD", "portable ssd", "ssd"),
    (24, "Internal 1TB SSD", "ssd", "solid state drive"),
    (25, "External 2TB Hard Drive", "external hard drive", "hard drive"),
    (26, "Fitness Band", "fitness tracker", "fitness"),
    (27, "Smartwatch", "smartwatch", "smart watch"),
    (28, "Portable Power Bank", "power bank", "powerbank"),
)


class PhotoRequestError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        api_rate_limited: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.api_rate_limited = api_rate_limited


def _sanitize_error_message(message: str, api_key: str) -> str:
    safe_message = URL_PATTERN.sub("[request URL redacted]", message)
    for secret in {
        api_key,
        quote(api_key, safe=""),
        quote_plus(api_key),
    }:
        if secret:
            safe_message = safe_message.replace(secret, "[redacted]")
    return safe_message or "No additional details."


def _request_error_details(error: Exception, api_key: str) -> str:
    if isinstance(error, HTTPError):
        reason = _sanitize_error_message(str(error.reason), api_key)
        return f"HTTP {error.code}: {reason}"
    message = _sanitize_error_message(str(error), api_key)
    return f"{type(error).__name__}: {message}"


class PixabayClient:
    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        self._last_search_succeeded = False

    def find_first_photo(self, search_term: str) -> dict[str, str]:
        if self._last_search_succeeded:
            time.sleep(API_REQUEST_DELAY_SECONDS)
        self._last_search_succeeded = False
        query = urlencode(
            {
                "key": self._api_key,
                "q": search_term,
                "image_type": "photo",
                "per_page": 5,
                "safesearch": "true",
                "order": "popular",
            }
        )
        request = Request(
            f"{PIXABAY_API_URL}?{query}",
            headers={"User-Agent": BROWSER_USER_AGENT},
        )
        try:
            with urlopen(request, timeout=30) as response:
                response_body = response.read()
            self._last_search_succeeded = True
        except HTTPError as error:
            raise PhotoRequestError(
                _request_error_details(error, self._api_key),
                status_code=error.code,
                api_rate_limited=error.code == 429,
            ) from None
        except (URLError, TimeoutError, OSError) as error:
            raise PhotoRequestError(
                _request_error_details(error, self._api_key)
            ) from None

        try:
            payload = json.loads(response_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise PhotoRequestError(
                _request_error_details(error, self._api_key)
            ) from None

        if not isinstance(payload, dict) or not isinstance(payload.get("hits"), list):
            raise PhotoRequestError("Pixabay returned an invalid search response.")
        if not payload["hits"] or not isinstance(payload["hits"][0], dict):
            raise PhotoRequestError("Pixabay returned no usable photos.")

        hit = payload["hits"][0]
        web_url = hit.get("webformatURL")
        page_url = hit.get("pageURL")
        username = hit.get("user")
        if not all(isinstance(value, str) and value for value in (web_url, page_url, username)):
            raise PhotoRequestError("Pixabay returned incomplete photo details.")
        if not _is_pixabay_url(web_url) or not _is_pixabay_url(page_url):
            raise PhotoRequestError("Pixabay returned an invalid photo URL.")

        return {
            "webformat_url": web_url,
            "page_url": page_url,
            "username": username,
        }

    def download(self, photo_url: str) -> bytes:
        request = Request(
            photo_url,
            headers={"User-Agent": BROWSER_USER_AGENT},
        )
        try:
            with urlopen(request, timeout=30) as response:
                return response.read()
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            raise PhotoRequestError(
                _request_error_details(error, self._api_key),
                status_code=error.code if isinstance(error, HTTPError) else None,
            ) from None


def _is_pixabay_url(value: str) -> bool:
    parsed = urlparse(value)
    hostname = parsed.hostname or ""
    return parsed.scheme == "https" and (
        hostname == "pixabay.com" or hostname.endswith(".pixabay.com")
    )


def encode_photo(data: bytes) -> bytes:
    try:
        with Image.open(BytesIO(data)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    except (OSError, ValueError):
        raise PhotoRequestError("Downloaded photo is not a valid image.") from None

    image.thumbnail(
        (MAX_IMAGE_DIMENSION, MAX_IMAGE_DIMENSION),
        Image.Resampling.LANCZOS,
    )
    while True:
        for quality in (82, 78, 74, 70, 66, 62, 58, 54, 50, 46, 42):
            output = BytesIO()
            image.save(output, format="JPEG", quality=quality, optimize=True)
            encoded = output.getvalue()
            if len(encoded) < MAX_IMAGE_SIZE:
                return encoded

        if max(image.size) <= 320:
            raise PhotoRequestError("Photo could not be reduced below 200 KB.")
        next_dimension = max(320, int(max(image.size) * 0.85))
        image.thumbnail(
            (next_dimension, next_dimension),
            Image.Resampling.LANCZOS,
        )


def load_credits(path: Path) -> dict[int, tuple[str, str, str]]:
    if not path.is_file():
        return {}

    credits: dict[int, tuple[str, str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        columns = [column.strip() for column in line.strip("|").split("|")]
        if len(columns) == 4 and columns[0].isdigit():
            credits[int(columns[0])] = (columns[1], columns[2], columns[3])
    return credits


def _escape_table_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def write_credits(
    path: Path,
    credits: dict[int, tuple[str, str, str]],
) -> None:
    lines = [
        "# Product photo credits",
        "",
        "| ID | Product name | Pixabay user | Pixabay page |",
        "| --- | --- | --- | --- |",
    ]
    for product_id, product_name, _search_term, _fallback_term in PRODUCT_SEARCHES:
        record = credits.get(product_id)
        if record is None:
            continue
        username, page_url = record[1], record[2]
        values = (
            str(product_id),
            product_name,
            username,
            page_url,
        )
        lines.append("| " + " | ".join(_escape_table_cell(value) for value in values) + " |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def save_photo(path: Path, data: bytes) -> None:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.stem}-",
        suffix=".tmp",
        dir=path.parent,
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(data)
        os.replace(temporary_path, path)
    finally:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass


def download_product_photos(api_key: str, *, force: bool = False) -> list[tuple[int, str, str]]:
    CATALOG_IMAGE_DIRECTORY.mkdir(parents=True, exist_ok=True)
    credits_path = CATALOG_IMAGE_DIRECTORY / "CREDITS.md"
    try:
        credits = load_credits(credits_path)
    except (OSError, UnicodeDecodeError):
        raise PhotoRequestError("Could not read the existing credits file.") from None

    credits = {
        product_id: record
        for product_id, record in credits.items()
        if (CATALOG_IMAGE_DIRECTORY / f"{product_id}.jpg").is_file()
    }
    client = PixabayClient(api_key)
    failures: list[tuple[int, str, str]] = []

    for product_id, product_name, search_term, fallback_term in PRODUCT_SEARCHES:
        output_path = CATALOG_IMAGE_DIRECTORY / f"{product_id}.jpg"
        if output_path.is_file() and not force:
            if product_id not in credits:
                failures.append(
                    (product_id, product_name, "No existing Pixabay attribution was found.")
                )
            continue

        last_error = "No usable photo was returned."
        saved = False
        rate_limit_retries = 0
        while not saved:
            rate_limited = False
            for term in (search_term, fallback_term):
                try:
                    photo = client.find_first_photo(term)
                    jpeg = encode_photo(client.download(photo["webformat_url"]))
                    save_photo(output_path, jpeg)
                    credits[product_id] = (
                        product_name,
                        photo["username"],
                        photo["page_url"],
                    )
                    saved = True
                    break
                except PhotoRequestError as error:
                    last_error = str(error)
                    if error.api_rate_limited:
                        rate_limited = True
                        break
                except OSError as error:
                    last_error = _request_error_details(error, api_key)

            if saved:
                break
            if rate_limited and rate_limit_retries < MAX_RATE_LIMIT_RETRIES:
                rate_limit_retries += 1
                time.sleep(RATE_LIMIT_RETRY_DELAY_SECONDS)
                continue
            failures.append((product_id, product_name, last_error))
            break

    try:
        write_credits(credits_path, credits)
    except OSError:
        raise PhotoRequestError("Could not write the product photo credits file.") from None
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download and optimize catalog photos.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace photos that already exist",
    )
    args = parser.parse_args(argv)

    api_key = os.environ.get("PIXABAY_API_KEY")
    if not api_key or not api_key.strip():
        print(
            "PIXABAY_API_KEY is required. Set it in this terminal's environment and run again.",
            file=sys.stderr,
        )
        return 1

    try:
        failures = download_product_photos(api_key, force=args.force)
    except PhotoRequestError as error:
        print(str(error), file=sys.stderr)
        return 1
    except OSError:
        print("Could not access the product photo directory.", file=sys.stderr)
        return 1

    if failures:
        print("Photo download failures:")
        for product_id, product_name, reason in failures:
            print(f"  {product_id}: {product_name} ({reason})")
        return 1

    print("All requested product photos are available.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
