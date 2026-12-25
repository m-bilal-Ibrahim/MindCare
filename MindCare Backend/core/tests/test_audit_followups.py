"""Small checks for the 2026-12-21 audit follow-ups."""

from django.http import QueryDict
from django.test import SimpleTestCase, override_settings

from apps.payments.api.serializers import AdminPaymentQuerySerializer
from core import checks


class AIServiceUrlCheckTests(SimpleTestCase):
    @override_settings(REQUIRE_HTTPS_AI_SERVICE=True, AI_SERVICE_URL="http://ai.test")
    def test_http_fails_in_production(self):
        self.assertEqual(
            [e.id for e in checks.check_ai_service_url(None)], ["mindcare.E005"]
        )

    @override_settings(REQUIRE_HTTPS_AI_SERVICE=True, AI_SERVICE_URL="https://ai.test")
    def test_https_passes(self):
        self.assertEqual(checks.check_ai_service_url(None), [])

    @override_settings(REQUIRE_HTTPS_AI_SERVICE=True, AI_SERVICE_URL="")
    def test_unset_passes(self):
        self.assertEqual(checks.check_ai_service_url(None), [])

    @override_settings(REQUIRE_HTTPS_AI_SERVICE=False, AI_SERVICE_URL="http://ai.test")
    def test_http_is_fine_outside_production(self):
        self.assertEqual(checks.check_ai_service_url(None), [])


class UnknownQueryKeyTests(SimpleTestCase):
    def test_typo_is_rejected(self):
        query = AdminPaymentQuerySerializer(data=QueryDict("staus=paid"))
        self.assertFalse(query.is_valid())
        self.assertIn("staus", query.errors)

    def test_pagination_keys_are_allowed(self):
        query = AdminPaymentQuerySerializer(data=QueryDict("status=paid&page=2"))
        self.assertTrue(query.is_valid(), query.errors)
