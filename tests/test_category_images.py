import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

from app.ui.catalog_home import CATEGORY_IMAGES, _category_image
from app.ui.product_images import (
    PRODUCT_IMAGES_BY_ID,
    PRODUCT_IMAGES_BY_NAME,
    PRODUCT_IMAGE_DIRECTORY,
    PRODUCT_CATALOG_IMAGE_DIRECTORY,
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

    def test_catalog_photos_resolve_for_each_seeded_product_id(self) -> None:
        with tempfile.TemporaryDirectory() as temp_directory:
            catalog_directory = Path(temp_directory)
            for product_id in range(1, len(PRODUCTS) + 1):
                (catalog_directory / f"{product_id}.jpg").write_bytes(b"photo")
            with patch(
                "app.ui.product_images.PRODUCT_CATALOG_IMAGE_DIRECTORY",
                catalog_directory,
            ):
                for product_id, (product_name, *_details) in enumerate(
                    PRODUCTS, start=1
                ):
                    with self.subTest(product_id=product_id):
                        image_path = get_product_image_path(
                            {
                                "id": product_id,
                                "name": product_name,
                                "category": "Unmapped category",
                            }
                        )
                        self.assertEqual(
                            image_path,
                            catalog_directory / f"{product_id}.jpg",
                        )

    def test_existing_mappings_precede_catalog_photos(self) -> None:
        with tempfile.TemporaryDirectory() as temp_directory:
            catalog_directory = Path(temp_directory)
            (catalog_directory / "100.jpg").write_bytes(b"photo")
            (catalog_directory / "1.jpg").write_bytes(b"photo")
            with patch(
                "app.ui.product_images.PRODUCT_CATALOG_IMAGE_DIRECTORY",
                catalog_directory,
            ):
                id_mapped_image = get_product_image_path(
                    {
                        "id": 100,
                        "name": "Unmapped Product",
                        "category": "Gaming",
                    }
                )
                name_mapped_image = get_product_image_path(
                    {
                        "id": 1,
                        "name": "Logitech RGB Gaming Mouse",
                        "category": "Gaming",
                    }
                )

        self.assertEqual(
            id_mapped_image,
            PRODUCT_IMAGE_DIRECTORY / PRODUCT_IMAGES_BY_ID[100],
        )
        self.assertEqual(
            name_mapped_image,
            PRODUCT_IMAGE_DIRECTORY
            / PRODUCT_IMAGES_BY_NAME["Logitech RGB Gaming Mouse"],
        )

    def test_missing_catalog_photo_uses_existing_illustration(self) -> None:
        with tempfile.TemporaryDirectory() as temp_directory, patch(
            "app.ui.product_images.PRODUCT_CATALOG_IMAGE_DIRECTORY",
            Path(temp_directory),
        ):
            image_path = get_product_image_path(
                {
                    "id": 4,
                    "name": "Wireless Gaming Mouse",
                    "category": "Gaming",
                }
            )

        self.assertEqual(image_path, PRODUCT_TYPE_IMAGE_DIRECTORY / "mouse.svg")

    def test_all_seeded_product_names_resolve_to_an_image_file(self) -> None:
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

    def test_keyboard_and_mouse_products_use_illustrations_without_catalog_ids(self) -> None:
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
        self.assertEqual(mouse_image.name, "mouse.svg")
