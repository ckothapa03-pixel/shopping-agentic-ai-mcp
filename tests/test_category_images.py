import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

from app.ui.catalog_home import CATEGORY_IMAGES, _category_image
from app.ui.product_images import (
    PRODUCT_IMAGES_BY_ID,
    PRODUCT_IMAGES_BY_NAME,
    PRODUCT_IMAGE_DIRECTORY,
    PRODUCT_TYPE_IMAGE_DIRECTORY,
    get_product_image_path,
)
from scripts.seed_demo_data import CATEGORIES, PRODUCTS


class CategoryImageTests(unittest.TestCase):
    def test_all_demo_categories_resolve_to_an_image_file(self) -> None:
        for category, _slug in CATEGORIES:
            with self.subTest(category=category):
                image_path = _category_image(category)
                self.assertIsNotNone(image_path)
                self.assertTrue(image_path.is_file())

    def test_real_catalog_category_names_still_resolve(self) -> None:
        for category in CATEGORY_IMAGES:
            with self.subTest(category=category):
                image_path = _category_image(category)
                self.assertIsNotNone(image_path)
                self.assertTrue(image_path.is_file())

    def test_normalized_names_and_keywords_resolve(self) -> None:
        expected_filenames = {
            "  CABLES and chargers  ": "cables.svg",
            "Audio equipment": "headphones.svg",
            "Mouse accessories": "mice-keyboard.svg",
            "Display": "monitor.svg",
            "Network devices": "networking.svg",
            "Mobile": "wearable.svg",
        }

        for category, filename in expected_filenames.items():
            with self.subTest(category=category):
                self.assertEqual(_category_image(category).name, filename)


class ProductImageFallbackTests(unittest.TestCase):
    def test_unmapped_product_uses_its_category_image(self) -> None:
        product = {
            "id": 999999,
            "name": "Unmapped Demo Product",
            "category": "Mice & Keyboard",
        }

        image_path = get_product_image_path(product)

        self.assertEqual(image_path.name, "mice-keyboard.svg")
        self.assertTrue(image_path.is_file())

    def test_existing_product_image_mapping_takes_precedence(self) -> None:
        for product_id, filename in PRODUCT_IMAGES_BY_ID.items():
            with self.subTest(product_id=product_id):
                image_path = get_product_image_path(
                    {
                        "id": product_id,
                        "name": "Unmapped Demo Product",
                        "category": "Gaming",
                    }
                )

                self.assertEqual(image_path, PRODUCT_IMAGE_DIRECTORY / filename)
                self.assertTrue(image_path.is_file())

    def test_existing_product_name_mapping_still_works(self) -> None:
        for product_name, filename in PRODUCT_IMAGES_BY_NAME.items():
            with self.subTest(product_name=product_name):
                image_path = get_product_image_path(
                    {"id": 999999, "name": product_name, "category": "Gaming"}
                )

                self.assertEqual(image_path, PRODUCT_IMAGE_DIRECTORY / filename)
                self.assertTrue(image_path.is_file())

    def test_demo_product_photo_precedes_type_svg_and_specific_match_wins(self) -> None:
        product = {
            "id": -1,
            "name": "Wireless Mouse and Keyboard Set",
            "category": "Mice & Keyboard",
        }

        with tempfile.TemporaryDirectory() as temp_directory:
            photo_directory = Path(temp_directory)
            for filename in (
                "mouse-keyboard-set.jpg",
                "mouse.jpg",
                "keyboard.jpg",
            ):
                (photo_directory / filename).write_bytes(b"demo image")

            with patch(
                "app.ui.product_images.PRODUCT_DEMO_IMAGE_DIRECTORY",
                photo_directory,
            ):
                image_path = get_product_image_path(product)

        self.assertEqual(image_path.name, "mouse-keyboard-set.jpg")

    def test_seeded_demo_products_use_only_the_requested_real_photos(self) -> None:
        expected_photos = {
            "Wireless Gaming Mouse": "logitech-g502.png",
            "Ergonomic Wireless Mouse": "logitech-g502.png",
            "Portable 1TB SSD": "samsung-t7.jpg",
            "Internal 1TB SSD": "kingston-nvme-ssd.jpg",
            "Wi-Fi 6 Router": "tp-c1200.jpg",
        }

        self.assertEqual(len(PRODUCTS), 28)
        for product_name, *_ in PRODUCTS:
            with self.subTest(product=product_name):
                image_path = get_product_image_path(
                    {
                        "id": -1,
                        "name": product_name,
                        "category": "Unmapped category",
                    }
                )
                if product_name in expected_photos:
                    self.assertEqual(
                        image_path,
                        PRODUCT_IMAGE_DIRECTORY / expected_photos[product_name],
                    )
                else:
                    self.assertEqual(image_path.parent, PRODUCT_TYPE_IMAGE_DIRECTORY)
                    self.assertEqual(image_path.suffix, ".svg")

    def test_every_seeded_product_name_resolves_to_an_image_file(self) -> None:
        for product_name, *_ in PRODUCTS:
            with self.subTest(product=product_name):
                image_path = get_product_image_path(
                    {
                        "id": -1,
                        "name": product_name,
                        "category": "Unmapped category",
                    }
                )
                self.assertIsNotNone(image_path)
                self.assertTrue(image_path.is_file())

    def test_keyboard_and_mouse_products_get_appropriate_images(self) -> None:
        keyboard_image = get_product_image_path(
            {
                "id": -1,
                "name": "Mechanical Gaming Keyboard",
                "category": "Gaming",
            }
        )
        mouse_image = get_product_image_path(
            {
                "id": -1,
                "name": "Wireless Gaming Mouse",
                "category": "Gaming",
            }
        )

        self.assertEqual(keyboard_image.name, "keyboard.svg")
        self.assertEqual(mouse_image.name, "logitech-g502.png")
