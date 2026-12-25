"""API-layer tests for rewards (6.13): patients only, nothing for anyone else."""

from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.appointments.tests.test_services import in_care, open_bookings
from apps.journals import services as journals
from apps.rewards import services
from apps.wellness.models import WellnessItem
from core.testing import make_admin, make_patient, make_psychologist

BASE = "/api/v1/rewards/me/"


class RewardsApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.psych = make_psychologist()
        open_bookings(self.psych)
        self.patient = in_care(self.psych)
        self.client.force_authenticate(self.patient.user)

    def test_summary_before_anything(self):
        res = self.client.get(BASE)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            (res.data["enabled"], res.data["level"], res.data["xp"]), (True, 1, 0)
        )
        self.assertEqual(res.data["current_streak"], 0)

    def test_check_in_shows_up_everywhere(self):
        journals.create_check_in(patient_profile=self.patient, mood=4)
        summary = self.client.get(BASE).data
        self.assertEqual((summary["xp"], summary["current_streak"]), (10, 1))
        history = self.client.get(BASE + "history/").data
        self.assertEqual(history["count"], 1)
        self.assertEqual(history["results"][0]["event"], "check_in")
        badges = {b["code"]: b for b in self.client.get(BASE + "badges/").data}
        self.assertEqual(len(badges), 12)
        self.assertIsNotNone(badges["first_check_in"]["earned_at"])
        self.assertIsNone(badges["streak_7"]["earned_at"])

    def test_levels_ladder(self):
        res = self.client.get(BASE + "levels/")
        self.assertEqual(len(res.data), 10)
        self.assertEqual(res.data[1], {"level": 2, "xp_needed": 50})

    def test_vouchers_list_and_payments_flag(self):
        services.add_correction(
            admin=make_admin(),
            patient_profile=self.patient,
            points=150,
            reason="Seeding a voucher for the test.",
        )
        res = self.client.get(BASE + "vouchers/")
        self.assertFalse(res.data["payments_available"])
        self.assertEqual(
            [(v["percent"], v["state"]) for v in res.data["vouchers"]],
            [(5, "available")],
        )

    def test_switch_off_and_on(self):
        res = self.client.patch(BASE + "settings/", {"enabled": False}, format="json")
        self.assertEqual(res.data, {"enabled": False})
        self.assertEqual(self.client.get(BASE).data, {"enabled": False})
        self.client.patch(BASE + "settings/", {"enabled": True}, format="json")
        self.assertTrue(self.client.get(BASE).data["enabled"])

    def test_settings_reject_bad_input(self):
        for body in ({}, {"enabled": "maybe"}, {"enabled": True, "level": 9}):
            res = self.client.patch(BASE + "settings/", body, format="json")
            self.assertEqual(res.status_code, 400, body)

    def test_wellness_done(self):
        item = WellnessItem.objects.create(
            kind="practice",
            category="mindfulness",
            title="Box breathing",
            summary="A short breathing practice.",
            steps=["Breathe in slowly"],
            duration_minutes=5,
            is_published=True,
        )
        url = f"{BASE}wellness/{item.pk}/done/"
        self.assertEqual(self.client.post(url).data, {"points_awarded": 5})
        self.assertEqual(self.client.post(url).data, {"points_awarded": 0})
        self.assertEqual(
            self.client.post(f"{BASE}wellness/99999/done/").status_code, 404
        )

    def test_only_patients_get_in(self):
        urls = ["", "levels/", "history/", "badges/", "vouchers/"]
        stranger = [self.psych.user, make_admin()]
        for user in stranger:
            self.client.force_authenticate(user)
            for url in urls:
                self.assertEqual(self.client.get(BASE + url).status_code, 403, url)
            self.assertEqual(
                self.client.patch(BASE + "settings/", {"enabled": False}).status_code,
                403,
            )
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(BASE).status_code, 401)

    def test_a_patient_never_sees_another_patients_progress(self):
        other = make_patient()
        journals.create_check_in(patient_profile=other, mood=3)
        self.assertEqual(self.client.get(BASE).data["xp"], 0)
        self.assertEqual(self.client.get(BASE + "history/").data["count"], 0)
