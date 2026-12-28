"""WebP photo storage and the AI circuit breaker."""

import io
from unittest import mock
from urllib.error import URLError

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from PIL import Image

from core.files import check_photo
from integrations.ai_service import client


def image_upload(mode, fmt, **save):
    out = io.BytesIO()
    Image.new(mode, (30, 20)).save(out, format=fmt, **save)
    return SimpleUploadedFile(f"me.{fmt.lower()}", out.getvalue())


class WebPPhotoTests(SimpleTestCase):
    def test_jpg_and_png_photos_are_stored_as_webp_without_exif(self):
        exif = Image.Exif()
        exif[0x010F] = "SecretCamera"
        for upload in (
            image_upload("RGB", "JPEG", exif=exif),
            image_upload("RGBA", "PNG"),
            image_upload("P", "PNG"),
            image_upload("CMYK", "JPEG"),
        ):
            checked = check_photo(upload)
            self.assertTrue(checked.storage_name.endswith(".webp"))
            data = checked.content.read()
            image = Image.open(io.BytesIO(data))
            self.assertEqual(image.format, "WEBP")
            self.assertEqual(dict(image.getexif()), {})
            self.assertNotIn(b"SecretCamera", data)


class CircuitBreakerTests(SimpleTestCase):
    def call(self):
        with self.assertRaises(client.AIServiceUnavailable):
            client.predict(base_url="http://ai.invalid", features={}, timeout=1)

    def test_opens_after_five_failures_and_retries_after_a_minute(self):
        with mock.patch.object(
            client, "urlopen", side_effect=URLError("down")
        ) as urlopen:
            for _ in range(5):
                self.call()
            self.call()  # open: no request made
            self.assertEqual(urlopen.call_count, 5)

            with mock.patch("time.time", return_value=__import__("time").time() + 61):
                self.call()  # one retry after 60 s, which fails
                self.call()  # and it is open again
            self.assertEqual(urlopen.call_count, 6)

    def test_a_success_closes_it(self):
        with mock.patch.object(client, "urlopen", side_effect=URLError("down")):
            for _ in range(4):
                self.call()
        ok = mock.MagicMock()
        ok.__enter__.return_value.read.return_value = b"{}"
        with mock.patch.object(client, "urlopen", return_value=ok):
            client.predict(base_url="http://ai.invalid", features={}, timeout=1)
        with mock.patch.object(
            client, "urlopen", side_effect=URLError("down")
        ) as urlopen:
            for _ in range(5):
                self.call()
            self.assertEqual(urlopen.call_count, 5)
