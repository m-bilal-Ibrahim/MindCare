from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.db import connection
from django.test import TestCase, override_settings
from rest_framework.test import APITestCase

from apps.contact import services
from apps.contact.models import ContactMessage
from core.exceptions import DomainValidationError

URL = "/api/v1/contact/"
BODY = {
    "name": "Sara Khan",
    "email": "Sara@Example.com",
    "topic": "General question",
    "message": "How do I book a first session?",
}


class SubmitContactMessageTests(TestCase):
    def test_stores_encrypted_and_emails_support_with_reply_to(self):
        with self.captureOnCommitCallbacks(execute=True):
            entry = services.submit_contact_message(**BODY)
        self.assertEqual(entry.email, "sara@example.com")
        self.assertEqual(mail.outbox[0].to, ["support@mindcare.test"])
        self.assertEqual(mail.outbox[0].reply_to, ["sara@example.com"])
        self.assertIn(BODY["message"], mail.outbox[0].body)
        with connection.cursor() as cursor:
            cursor.execute("SELECT message FROM contact_contactmessage")
            self.assertNotIn("first session", cursor.fetchone()[0])

    @override_settings(SUPPORT_EMAIL="")
    def test_without_a_support_address_it_is_only_stored(self):
        with self.captureOnCommitCallbacks(execute=True):
            services.submit_contact_message(**BODY)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(mail.outbox, [])

    def test_the_model_refuses_bad_values(self):
        for field, value in (("name", "Sara 2"), ("message", "too short")):
            with self.subTest(field), self.assertRaises(DomainValidationError):
                services.submit_contact_message(**{**BODY, field: value})

    def test_failed_email_logs_nothing_personal(self):
        from integrations.email_client.client import EmailNotSent

        with mock.patch(
            "apps.notifications.services.send_email",
            side_effect=EmailNotSent("http_500"),
        ), self.assertLogs("mindcare.email", level="WARNING") as logs:
            with self.captureOnCommitCallbacks(execute=True):
                services.submit_contact_message(**BODY)
        for text in ("sara@", "Sara", "first session"):
            self.assertNotIn(text, logs.output[0])


class ContactAPITests(APITestCase):
    def setUp(self):
        cache.clear()

    def post(self, **changes):
        return self.client.post(URL, {**BODY, **changes}, format="json")

    def test_public_201_with_the_contract_message(self):
        r = self.post()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json(), {"detail": "Thanks, we got your message."})

    def test_field_errors(self):
        for field, value in (
            ("name", "A" * 61),
            ("name", "<script>"),
            ("email", "nope"),
            ("topic", "Sales"),
            ("message", "x" * 1001),
            ("message", "         "),
            ("role", "admin"),
        ):
            with self.subTest(field=field, value=value[:12]):
                cache.clear()
                r = self.post(**{field: value})
                self.assertEqual(r.status_code, 400)
                self.assertIn(field, r.json())

    def test_honeypot_is_accepted_and_discarded(self):
        self.assertEqual(self.post(website="http://spam.example").status_code, 201)
        self.assertFalse(ContactMessage.objects.exists())

    def test_sixth_message_in_an_hour_is_429(self):
        codes = [self.post().status_code for _ in range(6)]
        self.assertEqual(codes, [201] * 5 + [429])
