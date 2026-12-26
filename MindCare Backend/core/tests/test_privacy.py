"""Patient data export and account deletion by anonymising
(docs/decisions.md, 2026-12-27)."""

from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.appointments.models import Session
from apps.audit.models import AccessLog, AuditAction, AuditResource
from apps.clinical_notes.models import TherapyNote
from apps.communities.models import Community, CreatorApplication, Membership
from apps.emergency.models import EmergencyContact
from apps.journals.models import JournalEntry
from apps.patients.models import AccountDeletionRequest
from apps.patients.privacy import complete_request
from apps.recommendations.models import TrainingConsent
from apps.recommendations.services import set_training_consent
from apps.relationships.models import CareRelationship
from apps.relationships.services import accept_request, request_psychologist
from core.testing import PASSWORD, make_admin, make_patient, make_psychologist

EXPORT = "/api/v1/patients/me/export/"
REQUEST = "/api/v1/patients/me/deletion-request/"
ADMIN = "/api/v1/patients/admin/deletion-requests/"


class PrivacyTestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.patient = make_patient(full_name="Hina Qureshi")
        self.patient.phone_number = "+923001234567"
        self.patient.save(update_fields=["phone_number", "updated_at"])
        self.user = self.patient.user
        self.email = self.user.email
        self.psych = make_psychologist()
        rel = request_psychologist(
            patient_user=self.user, psychologist_id=self.psych.pk
        )
        accept_request(psychologist_user=self.psych.user, relationship_id=rel.pk)
        self.client.force_authenticate(self.user)
        self.post("/api/v1/journals/entries/", {"body": "A private thought."})
        self.post(
            "/api/v1/emergency/contacts/",
            {
                "name": "Sara Malik",
                "relationship": "sibling",
                "email": "sara@example.com",
                "consent_confirmed": True,
            },
        )

    def post(self, url, body):
        response = self.client.post(url, body, format="json")
        self.assertLess(response.status_code, 300, response.data)
        return response


class ExportTests(PrivacyTestCase):
    def test_the_patient_gets_their_own_data_after_confirming_the_password(self):
        response = self.client.post(EXPORT, {"password": PASSWORD}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("attachment", response["Content-Disposition"])
        data = response.json()
        self.assertEqual(data["account"]["email"], self.email)
        self.assertEqual(data["journal_entries"][0]["body"], "A private thought.")
        self.assertEqual(data["emergency_contacts"][0]["name"], "Sara Malik")
        self.assertNotIn("therapy_notes", data)
        self.assertTrue(
            AccessLog.objects.filter(
                action=AuditAction.DOWNLOAD, resource_type=AuditResource.ACCOUNT_DATA
            ).exists()
        )

    def test_refused(self):
        for body in (
            {},
            {"password": "wrong-password"},
            {"password": PASSWORD, "x": 1},
        ):
            response = self.client.post(EXPORT, body, format="json")
            self.assertEqual(response.status_code, 400, body)
        self.client.force_authenticate(self.psych.user)
        self.assertEqual(
            self.client.post(EXPORT, {"password": PASSWORD}).status_code, 403
        )


class DeletionTests(PrivacyTestCase):
    def ask(self):
        return self.client.post(REQUEST, {"password": PASSWORD}, format="json")

    def test_request_once_and_withdraw(self):
        self.assertIsNone(self.client.get(REQUEST).data["request"])
        self.assertEqual(self.client.post(REQUEST, {"password": "no"}).status_code, 400)
        self.assertEqual(self.ask().status_code, 201)
        self.assertEqual(self.ask().status_code, 400)
        self.assertEqual(self.client.get(REQUEST).data["request"]["status"], "open")
        self.assertEqual(self.client.delete(REQUEST).status_code, 204)
        self.assertIsNone(self.client.get(REQUEST).data["request"])
        self.assertEqual(self.client.delete(REQUEST).status_code, 404)

    def test_password_guessing_is_throttled(self):
        codes = [
            self.client.post(REQUEST, {"password": "wrong-password"}).status_code
            for _ in range(6)
        ]
        self.assertEqual(codes[-1], 429, codes)
        self.assertEqual(self.client.get(REQUEST).status_code, 200)

    def test_only_admins_see_and_complete_requests(self):
        pk = self.ask().data["id"]
        for url in (ADMIN, f"{ADMIN}{pk}/complete/", f"{ADMIN}{pk}/decline/"):
            self.assertEqual(self.client.post(url, {}).status_code, 403, url)

    def test_completing_anonymises_and_keeps_the_care_record(self):
        pk = self.ask().data["id"]
        self.client.force_authenticate(make_admin())
        rows = self.client.get(ADMIN).data["results"]
        self.assertEqual(rows[0]["patient"]["display_name"], self.patient.pseudonym)
        url = f"{ADMIN}{pk}/complete/"
        self.assertEqual(self.client.post(url, {}).status_code, 400)  # no confirm
        done = self.client.post(url, {"confirm": True}, format="json")
        self.assertEqual(done.status_code, 200, done.data)

        user = User.objects.get(pk=self.user.pk)
        self.assertEqual(user.full_name, "Deleted user")
        self.assertEqual(user.email, f"deleted-{user.pk}@deleted.invalid")
        self.assertFalse(user.is_active)
        self.assertFalse(user.has_usable_password())
        self.patient.refresh_from_db()
        self.assertIsNone(self.patient.phone_number)
        self.assertIsNone(self.patient.date_of_birth)
        self.assertFalse(JournalEntry.objects.filter(patient=self.patient).exists())
        self.assertFalse(EmergencyContact.objects.filter(patient=self.patient).exists())
        relationship = CareRelationship.objects.get(patient=self.patient)
        self.assertEqual(relationship.status, "ended")
        self.assertFalse(User.objects.filter(email=self.email).exists())
        self.assertEqual(AccountDeletionRequest.objects.get(pk=pk).status, "completed")
        self.assertEqual(self.client.post(url, {"confirm": True}).status_code, 400)
        self.assertEqual(TherapyNote.objects.count() + Session.objects.count(), 0)

    def test_completing_removes_application_text_nickname_and_consent(self):
        community = Community.objects.create(
            creator=make_patient(), name="Calm", description="d" * 40, topic="anxiety"
        )
        membership = Membership.objects.create(
            community=community, patient=self.patient, nickname="Hina Q"
        )
        CreatorApplication.objects.create(
            patient=self.patient, story="s" * 120, motivation="m" * 120
        )
        set_training_consent(patient_profile=self.patient, granted=True)
        pk = self.ask().data["id"]
        complete_request(admin=make_admin(), request_id=pk)

        application = CreatorApplication.objects.get(patient=self.patient)
        self.assertEqual((application.story, application.motivation), ("", ""))
        membership.refresh_from_db()
        self.assertEqual(membership.nickname, f"Deleted{membership.pk}")
        self.assertEqual(membership.status, "left")
        self.assertFalse(TrainingConsent.objects.get(patient=self.patient).granted)

    def test_decline_leaves_the_account_alone(self):
        pk = self.ask().data["id"]
        self.client.force_authenticate(make_admin())
        self.assertEqual(self.client.post(f"{ADMIN}{pk}/decline/").status_code, 200)
        self.assertTrue(User.objects.get(pk=self.user.pk).is_active)
        self.assertEqual(self.client.post(f"{ADMIN}99/decline/").status_code, 404)
