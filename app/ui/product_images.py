from pathlib import Path
import re

from app.ui.category_images import get_category_image_path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PRODUCT_IMAGE_DIRECTORY = PROJECT_ROOT / "assets" / "images" / "products"
PRODUCT_DEMO_IMAGE_DIRECTORY = PRODUCT_IMAGE_DIRECTORY / "demo"
PRODUCT_TYPE_IMAGE_DIRECTORY = PRODUCT_IMAGE_DIRECTORY / "types"


PRODUCT_IMAGES_BY_ID: dict[int, str] = {
    100: "logitech-g502.png",
    64: "kingston-nvme-ssd.jpg",
    81: "tp-wa855re.jpg",
    80: "tp-c1200.jpg",
    53: "samsung-buds.png",
    60: "samsung-t7.jpg",
}

PRODUCT_IMAGES_BY_NAME: dict[str, str] = {
    "Logitech RGB Gaming Mouse": "logitech-g502.png",
    "Kingston 500GB NVMe SSD": "kingston-nvme-ssd.jpg",
    "TP-Link N300 Wi-Fi Range Extender": "tp-wa855re.jpg",
    "TP-Link AC1200 Dual Band Wi-Fi Router": "tp-c1200.jpg",
    "Samsung Galaxy Buds True Wireless Earbuds": "samsung-buds.png",
    "Samsung 500GB Portable SSD": "samsung-t7.jpg",
}

PRODUCT_DEMO_IMAGES_BY_KEYWORD = (
    (("mouse",), ("keyboard",), "logitech-g502.png"),
    (("portable", "ssd"), (), "samsung-t7.jpg"),
    (("internal", "ssd"), (), "kingston-nvme-ssd.jpg"),
    (("router",), ("mesh",), "tp-c1200.jpg"),
)

PRODUCT_TYPE_IMAGES_BY_KEYWORD = (
    (("mouse and keyboard set", "keyboard and mouse set"), "mouse-keyboard-set.svg"),
    (("headset",), "headset.svg"),
    (("headphones", "headphone"), "headphones.svg"),
    (("power bank", "powerbank"), "power-bank.svg"),
    (("hard drive", "hard disk", "harddisk"), "hard-drive.svg"),
    (("sleeve",), "laptop-sleeve.svg"),
    (("mesh",), "mesh-wifi.svg"),
    (("camera",), "smart-camera.svg"),
    (("bulb",), "smart-bulb.svg"),
    (("plug",), "smart-plug.svg"),
    (("fitness band", "band"), "fitness-band.svg"),
    (("smartwatch", "smart watch"), "smartwatch.svg"),
    (("watch",), "smartwatch.svg"),
    (("hdmi",), "hdmi-cable.svg"),
    (("usb cable", "usb c cable", "cable"), "usb-cable.svg"),
    (("charger",), "charger.svg"),
    (("keyboard",), "keyboard.svg"),
    (("mouse",), "mouse.svg"),
    (("laptop", "ultrabook"), "laptop.svg"),
    (("monitor",), "monitor.svg"),
    (("router",), "router.svg"),
    (("ssd",), "ssd.svg"),
)


def _product_image_path_for_name(
    name: str,
    directory: Path,
    extension: str,
) -> Path | None:
    words = re.findall(r"[a-z0-9]+", name.casefold())
    for keywords, filename in PRODUCT_TYPE_IMAGES_BY_KEYWORD:
        for keyword in keywords:
            keyword_words = keyword.split()
            if any(
                words[index : index + len(keyword_words)] == keyword_words
                for index in range(len(words) - len(keyword_words) + 1)
            ):
                path = directory / f"{Path(filename).stem}.{extension}"
                if path.is_file():
                    return path
    return None


def _product_type_image_path(name: str) -> Path | None:
    return _product_image_path_for_name(
        name,
        PRODUCT_TYPE_IMAGE_DIRECTORY,
        "svg",
    )


def _product_photo_image_path(name: str) -> Path | None:
    words = set(re.findall(r"[a-z0-9]+", name.casefold()))
    for required_keywords, excluded_keywords, filename in (
        PRODUCT_DEMO_IMAGES_BY_KEYWORD
    ):
        if all(keyword in words for keyword in required_keywords) and not any(
            keyword in words for keyword in excluded_keywords
        ):
            path = PRODUCT_IMAGE_DIRECTORY / filename
            if path.is_file():
                return path
    return None


def _product_demo_image_path(name: str) -> Path | None:
    return _product_image_path_for_name(
        name,
        PRODUCT_DEMO_IMAGE_DIRECTORY,
        "jpg",
    )


def get_product_image_path(product: dict) -> Path | None:
    product_id = product.get("id")
    filename = PRODUCT_IMAGES_BY_ID.get(product_id)
    if filename is None:
        filename = PRODUCT_IMAGES_BY_NAME.get(str(product.get("name") or "").strip())
    if filename is not None:
        path = PRODUCT_IMAGE_DIRECTORY / filename
        if path.is_file():
            return path

    name = str(product.get("name") or "")
    product_photo = _product_photo_image_path(name)
    if product_photo is not None:
        return product_photo

    demo_image = _product_demo_image_path(name)
    if demo_image is not None:
        return demo_image

    type_image = _product_type_image_path(name)
    if type_image is not None:
        return type_image
    return get_category_image_path(product.get("category"))

