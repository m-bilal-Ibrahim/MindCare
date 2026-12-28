"""AHPC verification: registration fields, the manual approval check, the
audited CNIC reveal and its wipe (docs/decisions.md, 2026-12-28)."""

from datetime import timedelta

from django.core.cache import cache
from django.db import connection
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import ApprovalStatus, Role, User
from apps.audit.models import AccessLog, AuditResource
from apps.psychologists import services
from apps.psychologists.models import PsychologistCnic
from core.testing import make_psychologist, make_user, register_payload

REGISTER_URL = "/api/v1/accounts/register/"
ME_URL = "/api/v1/psychologists/me/"
PENDING_URL = "/api/v1/accounts/admin/pending/?role=psychologist"
CNIC = "35202-1234567-1"
NUMBER = "AHPC-CP-001"


@override_settings(REQUIRE_SIGNUP_EMAIL_CODE=False, REQUIRE_AHPC_VERIFICATION=True)
class AhpcVerificationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.admin = make_user(role=Role.ADMIN)
        self.count = 0

    def payload(self, **profile):
        self.count += 1
        payload = register_payload(
            role=Role.PSYCHOLOGIST, email=f"applicant{self.count}@mindcare.test"
        )
        payload["profile"].update(
            license_number=f"LIC-{self.count}00",
            ahpc_registration_number=NUMBER,
            cnic=CNIC,
        )
        payload["profile"].update(profile)
        return payload

    def register(self, **profile):
        payload = self.payload(**profile)
        r = self.client.post(REGISTER_URL, payload, format="json")
        self.assertEqual(r.status_code, 201, r.json())
        self.assertNotIn(CNIC, r.content.decode())
        return User.objects.get(email=payload["email"])

    def act(self, user, action, body=None):
        self.client.force_authenticate(self.admin)
        url = f"/api/v1/accounts/admin/{user.pk}/{action}/"
        return self.client.post(url, body or {}, format="json")

    def test_number_and_cnic_are_required_and_validated(self):
        payload = self.payload()
        del payload["profile"]["cnic"]
        del payload["profile"]["ahpc_registration_number"]
        r = self.client.post(REGISTER_URL, payload, format="json")
        self.assertEqual(set(r.json()["profile"]), {"cnic", "ahpc_registration_number"})
        for field, bad in (
            ("cnic", "3520212345671x"),
            ("cnic", "35202-123456-71"),
            ("cnic", "1234"),
            ("ahpc_registration_number", "ABC"),
            ("ahpc_registration_number", "<b>1</b>"),
        ):
            cache.clear()
            r = self.client.post(
                REGISTER_URL, self.payload(**{field: bad}), format="json"
            )
            self.assertEqual(r.status_code, 400, bad)
            self.assertIn(field, r.json()["profile"])

    @override_settings(REQUIRE_AHPC_VERIFICATION=False)
    def test_switch_off_keeps_the_old_signup_and_approval(self):
        payload = self.payload()
        del payload["profile"]["cnic"]
        del payload["profile"]["ahpc_registration_number"]
        r = self.client.post(REGISTER_URL, payload, format="json")
        self.assertEqual(r.status_code, 201, r.json())
        self.assertTrue(r.json()["profile"]["ahpc_number_missing"])
        user = User.objects.get(email=payload["email"])
        self.assertEqual(self.act(user, "approve").status_code, 200)
        profile = user.psychologist_profile
        profile.refresh_from_db()
        self.assertIsNone(profile.verified_at)  # nothing was checked

    def test_cnic_is_encrypted_and_only_revealed_to_admins_with_an_audit_row(self):
        user = self.register()
        with connection.cursor() as cursor:
            cursor.execute("SELECT number FROM psychologists_psychologistcnic")
            stored = cursor.fetchone()[0]
        self.assertNotIn("35202", stored)

        url = f"/api/v1/accounts/admin/{user.pk}/cnic/"
        self.client.force_authenticate(user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertNotIn(
            CNIC.replace("-", ""), self.client.get(ME_URL).content.decode()
        )

        self.client.force_authenticate(self.admin)
        pending = self.client.get(PENDING_URL)
        profile = pending.json()[0]["psychologist_profile"]
        self.assertNotIn(CNIC, pending.content.decode())
        self.assertEqual(profile["ahpc_registration_number"], NUMBER)
        self.assertTrue(profile["cnic_available"])
        self.assertIn("accounts.ahpc.org.pk", profile["ahpc_verification_url"])

        r = self.client.get(url)
        self.assertEqual(r.json(), {"cnic": CNIC})
        self.assertEqual(r["Cache-Control"], "no-store")
        row = AccessLog.objects.get(resource_type=AuditResource.PSYCHOLOGIST_CNIC)
        self.assertEqual(row.actor_id, self.admin.pk)

    def test_approval_needs_the_tick_then_records_and_wipes(self):
        user = self.register()
        r = self.act(user, "approve")
        self.assertIn("checked_on_ahpc_portal", r.json())
        yesterday = str(timezone.localdate() - timedelta(days=1))
        r = self.act(
            user,
            "approve",
            {
                "checked_on_ahpc_portal": True,
                "registration_expiry_date": yesterday,
            },
        )
        self.assertIn("registration_expiry_date", r.json())
        self.assertTrue(PsychologistCnic.objects.exists())  # refused: nothing wiped

        expiry = timezone.localdate() + timedelta(days=365)
        r = self.act(
            user,
            "approve",
            {
                "checked_on_ahpc_portal": True,
                "registration_expiry_date": str(expiry),
            },
        )
        self.assertEqual(r.status_code, 200, r.json())
        profile = user.psychologist_profile
        profile.refresh_from_db()
        self.assertEqual(profile.verification_method, "manual_admin")
        self.assertEqual(profile.verified_by_id, self.admin.pk)
        self.assertEqual(profile.registration_expiry_date, expiry)
        self.assertFalse(PsychologistCnic.objects.exists())
        self.assertEqual(
            AccessLog.objects.filter(
                resource_type=AuditResource.PSYCHOLOGIST_VERIFICATION
            ).count(),
            1,
        )
        with self.assertRaises(services.CnicNotFound):
            services.reveal_cnic(admin=self.admin, user_id=user.pk)

    def test_duplicate_number_is_flagged_and_can_be_verified_once(self):
        first = self.register()
        second = self.register()
        self.client.force_authenticate(self.admin)
        for item in self.client.get(PENDING_URL).json():
            self.assertTrue(item["psychologist_profile"]["ahpc_number_duplicate"])
        tick = {"checked_on_ahpc_portal": True}
        self.assertEqual(self.act(first, "approve", tick).status_code, 200)
        r = self.act(second, "approve", tick)
        self.assertIn("ahpc_registration_number", r.json())
        second.refresh_from_db()
        self.assertEqual(second.approval_status, ApprovalStatus.PENDING)

    def test_rejection_records_the_reason_and_wipes(self):
        user = self.register()
        r = self.act(user, "reject", {"reason": "license_unverified"})
        self.assertEqual(r.status_code, 200, r.json())
        profile = user.psychologist_profile
        profile.refresh_from_db()
        self.assertEqual(profile.verification_failure_reason, "license_unverified")
        self.assertIsNone(profile.verified_at)
        self.assertFalse(PsychologistCnic.objects.exists())

    def test_number_is_locked_and_existing_accounts_are_only_flagged(self):
        profile = make_psychologist()
        self.client.force_authenticate(profile.user)
        r = self.client.get(ME_URL)
        self.assertTrue(r.json()["ahpc_number_missing"])
        for body in ({"ahpc_registration_number": "NEW-1"}, {"cnic": CNIC}):
            self.assertEqual(
                self.client.patch(ME_URL, body, format="json").status_code, 400
            )
        r = self.client.patch(ME_URL, {"years_of_experience": 6}, format="json")
        self.assertEqual(r.status_code, 200, r.json())
