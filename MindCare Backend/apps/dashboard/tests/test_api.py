from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import ApprovalStatus
from apps.appointments.models import Session, SessionStatus
from apps.relationships.models import CareRelationship, RelationshipStatus
from core.testing import make_admin, make_patient, make_psychologist

BASE = "/api/v1/dashboard/"


class DashboardTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.psych = make_psychologist()
        self.patient = make_patient()
        rel = CareRelationship.objects.create(
            patient=self.patient,
            psychologist=self.psych,
            status=RelationshipStatus.ACCEPTED,
            expires_at=timezone.now() + timedelta(days=3),
            responded_at=timezone.now(),
        )
        start = timezone.now()
        end = start + timedelta(minutes=50)
        self.session = Session.objects.create(
            relationship=rel,
            patient=self.patient,
            psychologist=self.psych,
            status=SessionStatus.CONFIRMED,
            starts_at=start,
            ends_at=end,
            blocked_until=end + timedelta(minutes=10),
            duration_minutes=50,
            fee_pkr=3000,
            requested_starts_at=start,
        )

    def get(self, page, user):
        self.client.force_authenticate(user)
        return self.client.get(BASE + page + "/")

    def test_patient_home(self):
        body = self.get("patient-home", self.patient.user).json()
        self.assertEqual(body["psychologist"]["id"], self.psych.pk)
        self.assertEqual(
            [s["id"] for s in body["upcoming_sessions"]], [self.session.pk]
        )
        self.assertIsNone(body["check_in"])
        self.assertEqual(body["care_plans"], [])
        self.assertEqual(body["unread_notifications"], 0)

    def test_patient_home_shows_only_their_own_data(self):
        body = self.get("patient-home", make_patient().user).json()
        self.assertIsNone(body["psychologist"])
        self.assertEqual(body["upcoming_sessions"], [])

    def test_psychologist_today(self):
        body = self.get("psychologist-today", self.psych.user).json()
        self.assertEqual([s["id"] for s in body["sessions"]], [self.session.pk])
        self.assertEqual(body["current_patients"], 1)
        other = self.get("psychologist-today", make_psychologist().user).json()
        self.assertEqual((other["sessions"], other["current_patients"]), ([], 0))

    def test_admin_overview_lists_applicants_oldest_first(self):
        first = make_psychologist(approval_status=ApprovalStatus.PENDING)
        make_psychologist(approval_status=ApprovalStatus.PENDING)
        body = self.get("admin-overview", make_admin()).json()
        self.assertEqual(body["pending_applications"][0]["id"], first.user_id)
        self.assertEqual(body["open_content_cases"], 0)
        self.assertIn("users", body["overview"])

    def test_each_page_is_for_one_role(self):
        users = {
            "patient-home": self.patient.user,
            "psychologist-today": self.psych.user,
            "admin-overview": make_admin(),
        }
        self.client.force_authenticate(None)
        for page, owner in users.items():
            self.client.force_authenticate(None)
            self.assertEqual(self.client.get(BASE + page + "/").status_code, 401)
            for user in users.values():
                expected = 200 if user == owner else 403
                self.assertEqual(self.get(page, user).status_code, expected, page)
        pending = make_psychologist(approval_status=ApprovalStatus.PENDING)
        self.assertEqual(self.get("psychologist-today", pending.user).status_code, 403)
