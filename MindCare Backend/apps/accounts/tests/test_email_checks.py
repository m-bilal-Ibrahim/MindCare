"""Sign-up email code and email reality checks (docs/decisions.md, 2026-12-27)."""

import io
import json
import re
from datetime import timedelta
from unittest import mock
from urllib.error import URLError

from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import SignupEmailCode, User
from core.email_domains import CANT_RECEIVE, DISPOSABLE, check_email_domain
from core.testing import (
    make_patient,
    post_register,
    register_payload,
)

SEND = "/api/v1/accounts/register/email-code/"
VERIFY = SEND + "verify/"
REGISTER = "/api/v1/accounts/register/"


def answer(status=0, records=()):
    body = {"Status": status, "Answer": [{"type": t, "data": d} for t, d in records]}
    return io.BytesIO(json.dumps(body).encode())


def dns(**by_type):
    """Fake urlopen: dns(MX=answer(...), A=answer(...))."""

    def fake(url, timeout):
        return by_type[re.search(r"type=(\w+)", url).group(1)]

    return mock.patch("core.email_domains.urlopen", side_effect=fake)


@override_settings(EMAIL_DOMAIN_CHECK=True)
class DomainCheckTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def assert_refused(self, email, message):
        with self.assertRaises(ValidationError) as caught:
            check_email_domain(email)
        self.assertEqual(caught.exception.messages, [message])

    def test_disposable_domains_and_their_subdomains(self):
        with dns() as lookup:
            for email in ("a@mailinator.com", "a@x.mailinator.com", "a@MAILINATOR.com"):
                self.assert_refused(email, DISPOSABLE)
        lookup.assert_not_called()

    def test_a_domain_with_mx_passes_and_is_cached(self):
        with dns(MX=answer(records=[(15, "10 mx.real.org.")])) as lookup:
            check_email_domain("a@real.org")
            check_email_domain("b@real.org")
        self.assertEqual(lookup.call_count, 1)

    def test_no_mx_falls_back_to_the_a_record(self):
        with dns(MX=answer(), A=answer(records=[(1, "93.184.216.34")])):
            check_email_domain("a@a-only.org")

    def test_refused(self):
        with dns(MX=answer(status=3)):  # no such domain
            self.assert_refused("a@nope.invalid", CANT_RECEIVE)
        with dns(MX=answer(), A=answer()):
            self.assert_refused("a@nothing.org", CANT_RECEIVE)
        with dns(MX=answer(records=[(15, "0 .")])):  # null MX, RFC 7505
            self.assert_refused("a@nomail.org", CANT_RECEIVE)

    def test_our_own_lookup_failing_never_blocks(self):
        for failure in (URLError("down"), TimeoutError(), ValueError("bad json")):
            with mock.patch("core.email_domains.urlopen", side_effect=failure):
                check_email_domain("a@unreachable.org")
        with dns(MX=answer(status=2)):  # SERVFAIL
            check_email_domain("a@servfail.org")

    def test_a_cache_outage_never_blocks(self):
        broken = mock.Mock(get=mock.Mock(side_effect=ConnectionError))
        broken.set.side_effect = ConnectionError
        with mock.patch("core.email_domains.cache", broken):
            with dns(MX=answer(records=[(15, "10 mx.real.org.")])):
                check_email_domain("a@real.org")


def patient_body(**overrides):
    return {
        "email": "new@example.com",
        "password": "Very-long-passphrase-9",
        "full_name": "Sana Ali",
        "role": "patient",
        "is_adult_confirmed": True,
        "profile": {"timezone": "Asia/Karachi"},
        **overrides,
    }


@override_settings(REQUIRE_SIGNUP_EMAIL_CODE=True)
class SignupCodeTests(APITestCase):
    def setUp(self):
        cache.clear()

    def send(self, email="new@example.com", role="patient"):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(SEND, {"email": email, "role": role}, format="json")

    def code(self):
        return re.search(r"\b\d{6}\b", mail.outbox[-1].body).group()

    def wrong(self):
        return "000000" if self.code() != "000000" else "111111"

    def verify(self, code, email="new@example.com"):
        return self.client.post(VERIFY, {"email": email, "code": code}, format="json")

    def register(self, **overrides):
        return self.client.post(REGISTER, patient_body(**overrides), format="json")

    def test_send_verify_register(self):
        sent = self.send("New@Example.com")
        self.assertEqual(sent.status_code, 200, sent.data)
        self.assertEqual(sent.data["resend_in"], 60)
        code = self.code()
        self.assertNotIn(code, SignupEmailCode.objects.get().code_hash)
        self.assertEqual(self.verify(code).data, {"verified": True})
        self.assertEqual(self.verify(code).status_code, 200)  # not used up
        done = self.register(email_code=code)
        self.assertEqual(done.status_code, 201, done.data)
        self.assertEqual(self.verify(code).status_code, 400)  # used up now

    def test_the_address_alone_is_enough_to_send(self):
        with self.captureOnCommitCallbacks(execute=True):
            sent = self.client.post(SEND, {"email": "new@example.com"}, format="json")
        self.assertEqual(sent.status_code, 200, sent.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_every_role_needs_the_code_json_and_multipart(self):
        for role, multipart in (
            ("psychologist", False),
            ("psychologist", True),
            ("ngo", False),
        ):
            with self.subTest(role=role, multipart=multipart):
                cache.clear()
                email = f"{role}-{int(multipart)}@example.com"
                payload = register_payload(role=role, email=email)
                if role == "psychologist":
                    payload["profile"]["license_number"] = f"PMC-{int(multipart)}001"

                def post():
                    if multipart:
                        return post_register(self.client, payload)
                    return self.client.post(REGISTER, payload, format="json")

                refused = post()
                self.assertEqual(
                    refused.data.get("email_code"),
                    ["Verify your email again."],
                    refused.data,
                )
                self.send(email, role)
                payload["email_code"] = self.code()
                done = post()
                self.assertEqual(done.status_code, 201, done.data)

    def test_register_without_or_with_a_wrong_code(self):
        for overrides in ({}, {"email_code": "123456"}):
            response = self.register(**overrides)
            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.data["email_code"], ["Verify your email again."])
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

    def test_a_refused_registration_keeps_the_code(self):
        self.send()
        code = self.code()
        self.assertEqual(
            self.register(email_code=code, password="123").status_code, 400
        )
        done = self.register(email_code=code)
        self.assertEqual(done.status_code, 201, done.data)

    def test_five_wrong_tries_kill_the_code(self):
        self.send()
        code, wrong = self.code(), self.wrong()
        for _ in range(4):
            self.assertEqual(self.verify(wrong).status_code, 400)
        self.assertEqual(self.register(email_code=wrong).status_code, 400)  # 5th
        self.assertEqual(self.verify(code).status_code, 400)

    def test_expired_and_replaced_codes(self):
        self.send()
        first = self.code()
        self.send()
        if first != self.code():
            self.assertEqual(self.verify(first).status_code, 400)
        SignupEmailCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.verify(self.code()).status_code, 400)

    def test_a_registered_email_gets_the_same_answer_and_no_mail(self):
        make_patient(email="taken@example.com")
        mail.outbox.clear()
        for _ in range(3):
            self.assertEqual(self.send("taken@example.com").status_code, 200)
        self.assertEqual(mail.outbox, [])
        self.assertEqual(self.send("taken@example.com").status_code, 429)

    def test_three_codes_an_hour(self):
        for _ in range(3):
            self.assertEqual(self.send().status_code, 200)
        self.assertEqual(self.send().status_code, 429)
        self.assertEqual(len(mail.outbox), 3)

    def test_invalid_input(self):
        for body in (
            {"email": "nope", "role": "patient"},
            {"email": "a@mailinator.com", "role": "patient"},
            {"email": "a@example.com", "role": "admin"},
            {"email": "a@example.com", "role": "patient", "oops": 1},
        ):
            self.assertEqual(
                self.client.post(SEND, body, format="json").status_code, 400, body
            )
        for code in ("12345", "abcdef", ""):
            self.assertEqual(self.verify(code).status_code, 400)
        refused = self.register(email="a@mailinator.com")
        self.assertEqual(refused.data["email"], [DISPOSABLE])

    @override_settings(REQUIRE_SIGNUP_EMAIL_CODE=False)
    def test_switched_off_the_endpoints_are_404_and_register_needs_no_code(self):
        self.assertEqual(self.send().status_code, 404)
        self.assertEqual(self.verify("123456").status_code, 404)
        self.assertEqual(self.register().status_code, 201)


class AdminEmailChangeTests(APITestCase):
    def test_a_changed_email_gets_the_checks(self):
        from apps.accounts.admin import UserAdminForm

        from django.forms import modelform_factory

        form_class = modelform_factory(User, form=UserAdminForm, fields=["email"])
        form = form_class(data={"email": "a@mailinator.com"})
        form.is_valid()
        self.assertEqual(form.errors["email"], [DISPOSABLE])
