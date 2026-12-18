from io import BytesIO, StringIO
import os
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse
from unittest.mock import call, patch

from PIL import Image

from scripts import download_product_photos


class ProductPhotoDownloadTests(unittest.TestCase):
    def test_missing_api_key_exits_with_clear_message(self) -> None:
        with patch.dict(os.environ, {}, clear=True), patch(
            "sys.stderr", new_callable=StringIO
        ) as error_output:
            result = download_product_photos.main([])

        self.assertEqual(result, 1)
        self.assertIn("PIXABAY_API_KEY is required", error_output.getvalue())

    def test_photo_encoding_outputs_bounded_jpeg(self) -> None:
        source = BytesIO()
        Image.new("RGB", (1600, 1000), color=(40, 100, 160)).save(
            source,
            format="PNG",
        )

        encoded = download_product_photos.encode_photo(source.getvalue())
        with Image.open(BytesIO(encoded)) as image:
            self.assertEqual(image.format, "JPEG")
            self.assertLessEqual(max(image.size), 800)
        self.assertLess(len(encoded), 200 * 1024)

    def test_pixabay_search_uses_required_parameters(self) -> None:
        response_data = (
            b'{"hits":[{"webformatURL":"https://cdn.pixabay.com/photo/1.jpg",'
            b'"pageURL":"https://pixabay.com/photos/photo-123/",'
            b'"user":"photo-author"}]}'
        )

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return response_data

        with patch.object(
            download_product_photos,
            "urlopen",
            return_value=FakeResponse(),
        ) as open_url, patch.object(download_product_photos.time, "sleep"):
            client = download_product_photos.PixabayClient("private-test-key")
            result = client.find_first_photo("usb c cable")

        request = open_url.call_args.args[0]
        params = parse_qs(urlparse(request.full_url).query)
        self.assertEqual(params["key"], ["private-test-key"])
        self.assertEqual(params["q"], ["usb c cable"])
        self.assertEqual(params["image_type"], ["photo"])
        self.assertEqual(params["per_page"], ["5"])
        self.assertEqual(params["safesearch"], ["true"])
        self.assertEqual(params["order"], ["popular"])
        self.assertEqual(result["username"], "photo-author")
        self.assertIn("Mozilla/5.0", request.get_header("User-agent"))
        self.assertIn("Chrome/", request.get_header("User-agent"))

    def test_image_download_uses_browser_user_agent(self) -> None:
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return b"photo bytes"

        with patch.object(
            download_product_photos,
            "urlopen",
            return_value=FakeResponse(),
        ) as open_url:
            client = download_product_photos.PixabayClient("private-test-key")
            self.assertEqual(
                client.download("https://cdn.pixabay.com/photo/1.jpg"),
                b"photo bytes",
            )

        request = open_url.call_args.args[0]
        self.assertIn("Mozilla/5.0", request.get_header("User-agent"))
        self.assertIn("Chrome/", request.get_header("User-agent"))

    def test_api_http_error_has_status_and_reason_without_request_url(self) -> None:
        api_key = "private-test-key"
        error = HTTPError(
            f"https://pixabay.com/api/?key={api_key}&q=photo",
            429,
            "Too Many Requests",
            {},
            None,
        )
        with patch.object(download_product_photos, "urlopen", side_effect=error):
            client = download_product_photos.PixabayClient(api_key)
            with self.assertRaises(download_product_photos.PhotoRequestError) as caught:
                client.find_first_photo("photo")

        self.assertEqual(str(caught.exception), "HTTP 429: Too Many Requests")
        self.assertEqual(caught.exception.status_code, 429)
        self.assertTrue(caught.exception.api_rate_limited)
        self.assertNotIn(api_key, str(caught.exception))
        self.assertNotIn("https://", str(caught.exception))
        error.close()

    def test_request_exception_details_redact_key_and_url(self) -> None:
        api_key = "private-test-key"
        error = OSError(
            f"connection failed at https://pixabay.com/api/?key={api_key}&q=photo"
        )
        with patch.object(download_product_photos, "urlopen", side_effect=error):
            client = download_product_photos.PixabayClient(api_key)
            with self.assertRaises(download_product_photos.PhotoRequestError) as caught:
                client.find_first_photo("photo")

        self.assertIn("OSError:", str(caught.exception))
        self.assertIn("connection failed", str(caught.exception))
        self.assertNotIn(api_key, str(caught.exception))
        self.assertNotIn("https://", str(caught.exception))

    def test_failure_line_reports_reason_without_key_or_url(self) -> None:
        api_key = "private-test-key"
        failure = (
            1,
            "USB-C Braided Cable",
            "HTTP 403: Forbidden",
        )
        with patch.dict(os.environ, {"PIXABAY_API_KEY": api_key}), patch.object(
            download_product_photos,
            "download_product_photos",
            return_value=[failure],
        ), patch("sys.stdout", new_callable=StringIO) as output:
            result = download_product_photos.main([])

        self.assertEqual(result, 1)
        self.assertIn("HTTP 403: Forbidden", output.getvalue())
        self.assertNotIn(api_key, output.getvalue())
        self.assertNotIn("https://", output.getvalue())

    def test_successful_api_calls_wait_two_seconds_between_requests(self) -> None:
        response_data = b'{"hits":[{"webformatURL":"https://cdn.pixabay.com/photo/1.jpg", "pageURL":"https://pixabay.com/photos/photo-123/", "user":"author"}]}'

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self):
                return response_data

        with patch.object(
            download_product_photos,
            "urlopen",
            side_effect=(FakeResponse(), FakeResponse()),
        ), patch.object(download_product_photos.time, "sleep") as sleep:
            client = download_product_photos.PixabayClient("private-test-key")
            client.find_first_photo("first")
            client.find_first_photo("second")

        sleep.assert_called_once_with(2)

    def test_failed_search_retries_with_simpler_term_and_writes_credits(self) -> None:
        class FakeClient:
            terms = []

            def __init__(self, _api_key):
                pass

            def find_first_photo(self, term):
                self.terms.append(term)
                if term == "usb c cable":
                    raise download_product_photos.PhotoRequestError("No photos.")
                return {
                    "webformat_url": "https://cdn.pixabay.com/photo/1.jpg",
                    "page_url": "https://pixabay.com/photos/photo-123/",
                    "username": "photo-author",
                }

            def download(self, _photo_url):
                return b"photo bytes"

        with tempfile.TemporaryDirectory() as temp_directory:
            catalog_directory = Path(temp_directory)
            with (
                patch.object(
                    download_product_photos,
                    "CATALOG_IMAGE_DIRECTORY",
                    catalog_directory,
                ),
                patch.object(download_product_photos, "PRODUCT_SEARCHES", (
                    (1, "USB-C Braided Cable", "usb c cable", "cable"),
                )),
                patch.object(download_product_photos, "PixabayClient", FakeClient),
                patch.object(download_product_photos, "encode_photo", return_value=b"jpeg"),
            ):
                failures = download_product_photos.download_product_photos("test-key")

            self.assertEqual(failures, [])
            self.assertEqual(FakeClient.terms, ["usb c cable", "cable"])
            self.assertEqual((catalog_directory / "1.jpg").read_bytes(), b"jpeg")
            credits = (catalog_directory / "CREDITS.md").read_text(encoding="utf-8")
            self.assertIn("USB-C Braided Cable", credits)
            self.assertIn("photo-author", credits)
            self.assertIn("https://pixabay.com/photos/photo-123/", credits)

    def test_rate_limit_retries_product_three_times(self) -> None:
        class FakeClient:
            calls = []

            def __init__(self, _api_key):
                pass

            def find_first_photo(self, term):
                FakeClient.calls.append(term)
                if len(FakeClient.calls) <= 3:
                    raise download_product_photos.PhotoRequestError(
                        "HTTP 429: Too Many Requests",
                        status_code=429,
                        api_rate_limited=True,
                    )
                return {
                    "webformat_url": "https://cdn.pixabay.com/photo/1.jpg",
                    "page_url": "https://pixabay.com/photos/photo-123/",
                    "username": "photo-author",
                }

            def download(self, _photo_url):
                return b"photo bytes"

        with tempfile.TemporaryDirectory() as temp_directory:
            with (
                patch.object(
                    download_product_photos,
                    "CATALOG_IMAGE_DIRECTORY",
                    Path(temp_directory),
                ),
                patch.object(
                    download_product_photos,
                    "PRODUCT_SEARCHES",
                    ((1, "USB-C Braided Cable", "usb c cable", "cable"),),
                ),
                patch.object(download_product_photos, "PixabayClient", FakeClient),
                patch.object(download_product_photos, "encode_photo", return_value=b"jpeg"),
                patch.object(download_product_photos.time, "sleep") as sleep,
            ):
                failures = download_product_photos.download_product_photos("test-key")

            self.assertEqual(failures, [])
            self.assertEqual(len(FakeClient.calls), 4)
            self.assertEqual(sleep.call_args_list, [call(60)] * 3)
            self.assertEqual(
                (Path(temp_directory) / "1.jpg").read_bytes(),
                b"jpeg",
            )

    def test_failed_atomic_save_leaves_no_partial_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp_directory:
            output_path = Path(temp_directory) / "1.jpg"
            with patch.object(
                download_product_photos.os,
                "replace",
                side_effect=OSError("replace failed"),
            ):
                with self.assertRaises(OSError):
                    download_product_photos.save_photo(output_path, b"photo bytes")

            self.assertFalse(output_path.exists())
            self.assertEqual(list(Path(temp_directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
