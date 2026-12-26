"""Small fields the Web and App were missing (docs/decisions.md, 2026-12-27)."""

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APITestCase

from apps.payments.models import Payment
from apps.relationships.services import accept_request, request_psychologist
from core.testing import make_admin, make_patient, make_psychologist
from config.urls import media_patterns


class LocalMediaTests(SimpleTestCase):
    def test_uploaded_files_are_served_only_by_a_debug_server_on_local_disk(self):
        with override_settings(DEBUG=True):
            self.assertEqual(len(media_patterns()), 1)
        with override_settings(DEBUG=False):
            self.assertEqual(media_patterns(), [])


class CareTestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.patient = make_patient()
        self.psych = make_psychologist()
        self.rel = request_psychologist(
            patient_user=self.patient.user, psychologist_id=self.psych.pk
        )
        accept_request(psychologist_user=self.psych.user, relationship_id=self.rel.pk)


class IdTests(CareTestCase):
    def test_patient_page_gives_the_profile_id(self):
        self.client.force_authenticate(self.psych.user)
        page = self.client.get(f"/api/v1/relationships/patients/{self.rel.pk}/")
        self.assertEqual(page.data["patient_id"], self.patient.pk)

    def test_conversations_give_the_relationship_id(self):
        self.client.force_authenticate(self.psych.user)
        rows = self.client.get("/api/v1/messaging/conversations/").data
        self.assertEqual([row["relationship_id"] for row in rows], [self.rel.pk])
        one = self.client.get(f"/api/v1/messaging/conversations/{rows[0]['id']}/")
        self.assertEqual(one.data["relationship_id"], self.rel.pk)


class AdminDisplayTests(CareTestCase):
    def test_payments_show_a_name_or_pseudonym(self):
        from apps.payments.api.serializers import AdminPaymentSerializer

        payment = Payment(patient=self.patient, psychologist=self.psych)
        identity = AdminPaymentSerializer().get_patient(payment)
        self.assertEqual(identity["display_name"], self.patient.pseudonym)
        self.assertFalse(identity["is_real_name"])
        self.patient.is_profile_public = True
        identity = AdminPaymentSerializer().get_patient(payment)
        self.assertEqual(identity["display_name"], self.patient.user.full_name)

    def test_therapist_directory_shows_specialties(self):
        names = sorted(self.psych.specializations.values_list("name", flat=True))
        self.client.force_authenticate(make_admin())
        rows = self.client.get("/api/v1/accounts/admin/psychologists/").data["results"]
        self.assertEqual(rows[0]["specializations"], names)
        self.assertTrue(names)
