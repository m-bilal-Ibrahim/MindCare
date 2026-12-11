"""API tests for AI drafts (6.6): permissions, the happy path, errors and the
patient's training-consent switch. The AI is mocked: tests never reach it."""

from unittest import mock

from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase

from apps.ai.tests.helpers import AI_RESPONSE, VALID_FEATURES
from apps.appointments.tests.test_services import in_care
from apps.recommendations import services
from apps.recommendations.models import AIDraft
from apps.relationships.selectors import patient_current
from core.testing import make_patient, make_psychologist

PREDICT = "apps.recommendations.services.ai.predict_anxiety_risk"
FORM = {k: v for k, v in VALID_FEATURES.items() if k != "Age"}


class DraftAPITests(APITestCase):
    def setUp(self):
        cache.clear()
        self.psych = make_psychologist()
        self.patient = in_care(self.psych)
        self.rel = patient_current(patient_user=self.patient.user)
        self.base = (
            f"/api/v1/recommendations/psychologist/patients/{self.rel.pk}/ai-drafts/"
        )
        self.client.force_authenticate(self.psych.user)

    def tearDown(self):
        cache.clear()

    def create(self, body=None):
        with mock.patch(PREDICT, return_value=AI_RESPONSE):
            return self.client.post(self.base, body or FORM, format="json")

    def test_full_flow(self):
        r = self.create()
        self.assertEqual(r.status_code, status.HTTP_201_CREATED, r.json())
        draft = r.json()
        self.assertEqual(draft["status"], "draft")
        self.assertEqual(draft["assessment"]["predicted_class"], "Low")
        # the fixture's "Protein: not provided" line is a note, not a task
        self.assertEqual(len(draft["items"]), 2)
        self.assertEqual(
            draft["notes"],
            [{"category": "diet", "text": "Protein: not provided (needs Gender)"}],
        )
        self.assertEqual([i["source_index"] for i in draft["items"]], [0, 1])
        url = f"{self.base}{draft['id']}/"
        r = self.client.patch(
            url,
            {
                "items": [
                    {
                        "category": "exercise",
                        "title": "Walking 30 min/day",
                        "frequency": "weekly",
                        "times_per_week": 4,
                        "source_index": 0,
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.json())
        self.assertEqual(r.json()["items"][0]["times_per_week"], 4)
        self.assertEqual(r.json()["items"][0]["source_index"], 0)
        r = self.client.post(url + "approve/")
        self.assertEqual(r.status_code, 200, r.json())
        self.assertEqual(r.json()["status"], "approved")
        plan = self.client.get(
            f"/api/v1/recommendations/psychologist/patients/{self.rel.pk}/care-plan/"
        ).json()
        self.assertEqual(len(plan["goals"]), 1)
        self.assertEqual(self.client.get(self.base).json()[0]["status"], "approved")

    def test_age_is_not_accepted_from_the_form(self):
        r = self.create({**FORM, "Age": 30})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json(), {"Age": ["This field can't be set."]})

    def test_invalid_form_names_the_field(self):
        r = self.create({**FORM, "Heart Rate (bpm)": 5})
        self.assertEqual(r.status_code, 400)
        self.assertIn("Heart Rate (bpm)", r.json())

    def test_ineligible_patient_gets_a_clear_400_and_no_ai_call(self):
        self.patient.date_of_birth = None
        self.patient.save(update_fields=["date_of_birth", "updated_at"])
        with mock.patch(PREDICT) as call:
            r = self.client.post(self.base, FORM, format="json")
        call.assert_not_called()
        self.assertEqual(r.status_code, 400)
        self.assertIn("no date of birth", r.json()["non_field_errors"][0])

    def test_ai_errors_map_to_400_and_503(self):
        with mock.patch(PREDICT, side_effect=services.AIPredictionRejected("Nope.")):
            r = self.client.post(self.base, FORM, format="json")
        self.assertEqual((r.status_code, r.json()), (400, {"detail": "Nope."}))
        with mock.patch(PREDICT, side_effect=services.AIServiceUnavailable()):
            r = self.client.post(self.base, FORM, format="json")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(AIDraft.objects.count(), 0)

    def test_reject_needs_a_valid_reason(self):
        draft = self.create().json()
        url = f"{self.base}{draft['id']}/reject/"
        self.assertEqual(self.client.post(url, {}, format="json").status_code, 400)
        r = self.client.post(url, {"reason": "too_generic"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "rejected")

    def test_discard(self):
        draft = self.create().json()
        r = self.client.delete(f"{self.base}{draft['id']}/")
        self.assertEqual(r.status_code, 204)
        self.assertEqual(self.client.get(self.base).json()[0]["status"], "discarded")

    def test_permissions(self):
        draft = self.create().json()
        url = f"{self.base}{draft['id']}/"
        other = make_psychologist()
        self.client.force_authenticate(other.user)
        for call in (
            lambda: self.client.get(self.base),
            lambda: self.client.get(url),
            lambda: self.client.post(url + "approve/"),
        ):
            self.assertEqual(call().status_code, 404)
        self.client.force_authenticate(self.patient.user)
        self.assertEqual(self.client.get(self.base).status_code, 403)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.base).status_code, 401)

    def test_patient_never_sees_draft_content_in_their_plan_list(self):
        self.create()
        self.client.force_authenticate(self.patient.user)
        r = self.client.get("/api/v1/recommendations/care-plans/")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("assessment", str(r.json()))

    def test_unknown_keys_rejected_on_items(self):
        draft = self.create().json()
        r = self.client.patch(
            f"{self.base}{draft['id']}/",
            {"items": [], "status": "approved"},
            format="json",
        )
        self.assertEqual(r.status_code, 400)


class TrainingConsentAPITests(APITestCase):
    URL = "/api/v1/recommendations/patient/ai-training-consent/"

    def setUp(self):
        cache.clear()
        self.patient = make_patient()

    def test_default_off_then_grant_and_withdraw(self):
        self.client.force_authenticate(self.patient.user)
        r = self.client.get(self.URL)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["granted"])
        self.assertIn("separate", r.json()["wording"])
        r = self.client.put(self.URL, {"granted": True}, format="json")
        self.assertTrue(r.json()["granted"])
        self.assertIsNotNone(r.json()["granted_at"])
        r = self.client.put(self.URL, {"granted": False}, format="json")
        self.assertFalse(r.json()["granted"])
        self.assertIsNotNone(r.json()["withdrawn_at"])

    def test_bad_body_and_roles(self):
        self.client.force_authenticate(self.patient.user)
        self.assertEqual(self.client.put(self.URL, {}, format="json").status_code, 400)
        self.assertEqual(
            self.client.put(self.URL, {"granted": "maybe"}, format="json").status_code,
            400,
        )
        self.client.force_authenticate(make_psychologist().user)
        self.assertEqual(self.client.get(self.URL).status_code, 403)
