import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CATEGORY_IMAGE_DIRECTORY = PROJECT_ROOT / "assets" / "images" / "categories"

CATEGORY_IMAGES = {
    "Audio": "headphones.svg",
    "Cables & Chargers": "cables.svg",
    "Gaming": "gaming.svg",
    "Laptop Accessories": "laptop.svg",
    "Mice & Keyboards": "mice-keyboard.svg",
    "Monitors & Displays": "monitor.svg",
    "Networking": "networking.svg",
    "Smart Home": "smart-home.svg",
    "Storage": "storage.svg",
    "Wearables & Mobile": "wearable.svg",
}

_TOKEN_ALIASES = {
    "mice": "mouse",
    "networking": "network",
}

_CATEGORY_KEYWORDS = (
    (("cable", "charger"), "cables.svg"),
    (("headphone", "audio"), "headphones.svg"),
    (("laptop",), "laptop.svg"),
    (("mouse", "keyboard"), "mice-keyboard.svg"),
    (("monitor", "display"), "monitor.svg"),
    (("network",), "networking.svg"),
    (("smart home",), "smart-home.svg"),
    (("storage",), "storage.svg"),
    (("wearable", "mobile"), "wearable.svg"),
    (("gaming",), "gaming.svg"),
)


def _normalize_category_name(category: str) -> str:
    words = re.findall(r"[a-z0-9]+", category.casefold().strip().replace("&", " and "))
    normalized_words = []
    for word in words:
        if word == "and":
            continue
        if word.endswith("ies") and len(word) > 3:
            word = f"{word[:-3]}y"
        elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
            word = word[:-1]
        normalized_words.append(_TOKEN_ALIASES.get(word, word))
    return " ".join(normalized_words)


_NORMALIZED_CATEGORY_IMAGES = {
    _normalize_category_name(label): filename
    for label, filename in CATEGORY_IMAGES.items()
}


def get_category_image_path(category: str | None) -> Path | None:
    if not isinstance(category, str) or not category.strip():
        return None

    normalized = _normalize_category_name(category)
    filename = _NORMALIZED_CATEGORY_IMAGES.get(normalized)
    if filename is None:
        normalized_words = normalized.split()
        words = set(normalized_words)
        for keywords, candidate in _CATEGORY_KEYWORDS:
            for keyword in keywords:
                keyword_words = keyword.split()
                if len(keyword_words) == 1 and keyword_words[0] in words:
                    filename = candidate
                    break
                if len(keyword_words) > 1 and any(
                    normalized_words[index : index + len(keyword_words)]
                    == keyword_words
                    for index in range(len(normalized_words) - len(keyword_words) + 1)
                ):
                    filename = candidate
                    break
            if filename is not None:
                break

    if filename is None:
        return None
    path = CATEGORY_IMAGE_DIRECTORY / filename
    return path if path.is_file() else None
