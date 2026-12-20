import os
from pathlib import Path
import tempfile

from PIL import Image, ImageOps


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INCOMING_DIRECTORY = PROJECT_ROOT / "incoming"
CATALOG_IMAGE_DIRECTORY = PROJECT_ROOT / "assets" / "images" / "products" / "catalog"
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_SIZE = (800, 800)


def _find_product_photos(incoming_directory: Path) -> list[tuple[int, Path]]:
    product_photos = []
    seen_ids = set()

    for path in sorted(incoming_directory.iterdir()):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        if not path.stem.isdecimal() or int(path.stem) < 1:
            raise ValueError(f"Invalid product photo filename: {path.name}")

        product_id = int(path.stem)
        if product_id in seen_ids:
            raise ValueError(f"More than one incoming image for product {product_id}")
        seen_ids.add(product_id)
        product_photos.append((product_id, path))

    if not product_photos:
        raise FileNotFoundError(f"No product photos found in {incoming_directory}")

    return product_photos


def _prepare_image(source: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(source)
    if "A" in image.getbands() or "transparency" in image.info:
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        image = background
    else:
        image = image.convert("RGB")

    image.thumbnail(MAX_IMAGE_SIZE, Image.Resampling.LANCZOS)
    return image


def import_product_photos(
    incoming_directory: Path = INCOMING_DIRECTORY,
    catalog_directory: Path = CATALOG_IMAGE_DIRECTORY,
) -> list[Path]:
    product_photos = _find_product_photos(Path(incoming_directory))
    catalog_directory = Path(catalog_directory)
    catalog_directory.mkdir(parents=True, exist_ok=True)

    imported_paths = []
    for product_id, source_path in product_photos:
        target_path = catalog_directory / f"{product_id}.jpg"
        temporary_path = None
        try:
            with Image.open(source_path) as source:
                image = _prepare_image(source)
                descriptor, temporary_name = tempfile.mkstemp(
                    suffix=".jpg",
                    dir=catalog_directory,
                )
                os.close(descriptor)
                temporary_path = Path(temporary_name)
                image.save(temporary_path, format="JPEG", quality=90, optimize=True)
            os.replace(temporary_path, target_path)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()
        imported_paths.append(target_path)

    return imported_paths


def main() -> int:
    imported_paths = import_product_photos()
    for path in imported_paths:
        print(f"Imported product photo {path.stem}.jpg")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
