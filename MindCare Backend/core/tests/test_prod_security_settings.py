"""Production security headers (docs/decisions.md, 2026-10-10: HSTS)."""

import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

BACKEND = Path(__file__).resolve().parents[2]


def _prod(expr):
    env = {**os.environ, "SECRET_KEY": os.environ.get("SECRET_KEY", "x")}
    out = subprocess.run(
        [sys.executable, "-c", f"import config.settings.prod as s; print({expr})"],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip()


class ProdSecuritySettingsTests(SimpleTestCase):
    def test_cookies_and_proxy_header(self):
        for name in (
            "SESSION_COOKIE_SECURE",
            "SESSION_COOKIE_HTTPONLY",
            "CSRF_COOKIE_SECURE",
            "CSRF_COOKIE_HTTPONLY",
        ):
            self.assertEqual(_prod(f"s.{name}"), "True", name)
        self.assertEqual(
            _prod("s.SECURE_PROXY_SSL_HEADER[0]"), "HTTP_X_FORWARDED_PROTO"
        )

    def test_static_files_are_compressed_and_served_after_security(self):
        self.assertIn("Compressed", _prod("s.STORAGES['staticfiles']['BACKEND']"))
        self.assertEqual(
            _prod(
                "s.MIDDLEWARE.index('whitenoise.middleware.WhiteNoiseMiddleware') - "
                "s.MIDDLEWARE.index('django.middleware.security.SecurityMiddleware')"
            ),
            "1",
        )

    def test_hsts_is_one_year_without_subdomains(self):
        self.assertEqual(_prod("s.SECURE_HSTS_SECONDS"), "31536000")
        self.assertEqual(
            _prod("getattr(s, 'SECURE_HSTS_INCLUDE_SUBDOMAINS', False)"), "False"
        )
