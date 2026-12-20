from pathlib import Path
import tempfile
import unittest

from PIL import Image

from scripts.import_product_photos import import_product_photos


class ImportProductPhotosTests(unittest.TestCase):
    def test_imports_png_as_jpeg_and_flattens_transparency(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            incoming_directory = root / "incoming"
            catalog_directory = root / "catalog"
            incoming_directory.mkdir()

            image = Image.new("RGBA", (900, 400), (0, 0, 0, 0))
            image.putpixel((0, 0), (20, 40, 60, 255))
            image.save(incoming_directory / "3.png")

            imported_paths = import_product_photos(
                incoming_directory,
                catalog_directory,
            )

            self.assertEqual(imported_paths, [catalog_directory / "3.jpg"])
            with Image.open(imported_paths[0]) as imported:
                self.assertEqual(imported.format, "JPEG")
                self.assertEqual(max(imported.size), 800)
                self.assertEqual(
                    imported.getpixel(
                        (imported.size[0] - 1, imported.size[1] - 1)
                    ),
                    (255, 255, 255),
                )

    def test_rejects_multiple_images_for_the_same_product(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            incoming_directory = root / "incoming"
            incoming_directory.mkdir()
            Image.new("RGB", (4, 4), "white").save(incoming_directory / "2.jpg")
            Image.new("RGB", (4, 4), "white").save(incoming_directory / "2.png")

            with self.assertRaisesRegex(ValueError, "More than one incoming image"):
                import_product_photos(incoming_directory, root / "catalog")

            self.assertFalse((root / "catalog").exists())

    def test_rejects_non_numeric_product_photo_names(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            incoming_directory = root / "incoming"
            incoming_directory.mkdir()
            Image.new("RGB", (4, 4), "white").save(incoming_directory / "charger.jpg")

            with self.assertRaisesRegex(ValueError, "Invalid product photo filename"):
                import_product_photos(incoming_directory, root / "catalog")


if __name__ == "__main__":
    unittest.main()
