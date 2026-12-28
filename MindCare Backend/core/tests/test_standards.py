"""Argon2id, JSON compression and the request log (docs/decisions.md, 2026-12-28)."""

import gzip
import json

from django.conf import settings
from django.contrib.auth.hashers import identify_hasher, make_password
from django.http import HttpResponse, JsonResponse
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings

from apps.accounts.models import Role
from config.settings import base
from core.middleware import JSONGZipMiddleware
from core.testing import PASSWORD, make_user


@override_settings(PASSWORD_HASHERS=base.PASSWORD_HASHERS)
class Argon2Tests(TestCase):
    def test_new_passwords_are_argon2id(self):
        self.assertTrue(make_password("x").startswith("argon2$argon2id$"))

    def test_a_pbkdf2_password_is_rehashed_at_login(self):
        user = make_user(role=Role.PATIENT)
        user.password = make_password(PASSWORD, hasher="pbkdf2_sha256")
        user.save(update_fields=["password"])

        self.assertTrue(user.check_password(PASSWORD))

        user.refresh_from_db()
        self.assertEqual(identify_hasher(user.password).algorithm, "argon2")


class JSONGZipTests(SimpleTestCase):
    def _get(self, path, response):
        request = RequestFactory().get(path, HTTP_ACCEPT_ENCODING="gzip")
        return JSONGZipMiddleware(lambda _: response)(request)

    def test_large_json_is_gzipped(self):
        payload = {"items": ["calm"] * 200}
        response = self._get("/api/v1/wellness/items/", JsonResponse(payload))
        self.assertEqual(response["Content-Encoding"], "gzip")
        self.assertEqual(json.loads(gzip.decompress(response.content)), payload)

    def test_token_responses_and_non_json_are_left_alone(self):
        for path, response in (
            ("/api/v1/accounts/login/", JsonResponse({"access": "a" * 500})),
            ("/admin/", JsonResponse({"items": ["x"] * 200})),
            ("/api/v1/payments/return/", HttpResponse("<p>hi</p>" * 200)),
        ):
            self.assertFalse(self._get(path, response).has_header("Content-Encoding"))


class RequestLogTests(TestCase):
    def test_one_line_with_route_and_no_ids(self):
        with self.assertLogs("mindcare.request", "INFO") as logs:
            self.client.get("/api/v1/psychologists/directory/987654/?search=secret")

        line = json.loads(logs.records[0].getMessage())
        self.assertEqual(line["method"], "GET")
        self.assertEqual(line["status"], 401)
        self.assertEqual(line["route"], "api/v1/psychologists/directory/<int:pk>/")
        self.assertIsInstance(line["ms"], float)
        self.assertNotIn("987654", logs.output[0])
        self.assertNotIn("secret", logs.output[0])

    def test_logging_is_configured_for_production(self):
        self.assertEqual(settings.MIDDLEWARE[0], "core.middleware.RequestLogMiddleware")
