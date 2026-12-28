"""Enquiry service rules (docs/decisions.md, "Public profiles and enquiries") and
the endpoints' permissions and validation."""

from datetime import timedelta

from django.core.cache import cache
from django.db import connection
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.audit.models import AccessLog, AuditResource
from apps.messaging import enquiries
from apps.messaging.models import Enquiry, EnquiryStatus
from apps.notifications.models import Notification, NotificationType
from apps.patients.privacy import complete_request, export_data, request_deletion
from apps.relationships.services import accept_request, request_psychologist
from core.exceptions import DomainValidationError
from core.testing import make_admin, make_patient, make_psychologist

BASE = "/api/v1/messaging/enquiries/"
HELLO = "Hello, do you offer evening sessions?"


def public_psychologist(**extra):
    psych = make_psychologist(**extra)
    psych.is_profile_public = True
    psych.save(update_fields=["is_profile_public"])
    return psych


class EnquiryServiceTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.psych = public_psychologist()
        self.patient = make_patient()

    def start(self, patient=None, psych=None, body=HELLO):
        return enquiries.start_enquiry(
            patient_user=(patient or self.patient).user,
            psychologist_id=(psych or self.psych).pk,
            body=body,
        )

    def send(self, user, enquiry, body="Yes, after six."):
        return enquiries.send_enquiry_message(
            user=user, enquiry_id=enquiry.pk, body=body
        )

    def assertRefused(self, message, fn, *args, **kwargs):
        with self.assertRaises(DomainValidationError) as caught:
            fn(*args, **kwargs)
        self.assertIn(message, str(caught.exception.errors))

    def test_start_encrypts_audits_and_notifies_without_text(self):
        with self.captureOnCommitCallbacks(execute=True):
            enquiry = self.start()
        with connection.cursor() as cursor:
            cursor.execute("SELECT body FROM messaging_enquirymessage")
            self.assertNotIn(HELLO, cursor.fetchone()[0])
        self.assertTrue(
            AccessLog.objects.filter(
                resource_type=AuditResource.ENQUIRY, resource_id=enquiry.pk
            ).exists()
        )
        note = Notification.objects.get(
            recipient=self.psych.user, type=NotificationType.ENQUIRY_MESSAGE
        )
        self.assertNotIn("evening", note.body)

    def test_psychologist_sees_the_pseudonym_only(self):
        enquiry = self.start()
        card = enquiries.card(user=self.psych.user, enquiry=enquiry, detail=True)
        self.assertEqual(
            card["other_party"],
            {"psychologist_id": None, "name": self.patient.pseudonym},
        )
        self.assertNotIn(self.patient.user.full_name, str(card))
        self.assertIn("emergencies", card["safety_notice"])

    def test_a_private_profile_cannot_receive_enquiries(self):
        hidden = make_psychologist()
        self.assertRefused(enquiries.NOT_AVAILABLE, self.start, psych=hidden)

    def test_message_validation(self):
        for body in ("", "   ", "?!", "<b>hi</b>", "a" * 1001):
            with self.subTest(body=body[:10]):
                with self.assertRaises(DomainValidationError):
                    self.start(body=body)
        self.assertFalse(Enquiry.objects.exists())

    def test_patient_limits_until_the_psychologist_replies(self):
        enquiry = self.start()
        self.send(self.patient.user, enquiry)
        self.send(self.patient.user, enquiry)
        self.assertRefused(
            enquiries.WAIT_FOR_REPLY, self.send, self.patient.user, enquiry
        )
        self.send(self.psych.user, enquiry)
        self.send(self.patient.user, enquiry)

    def test_daily_limit_and_one_open_per_pair(self):
        self.start()
        self.assertRefused(enquiries.ALREADY_OPEN, self.start)
        for _ in range(2):
            self.start(psych=public_psychologist())
        self.assertRefused(
            enquiries.DAILY_LIMIT, self.start, psych=public_psychologist()
        )

    def test_decline_cooldown_then_reopen(self):
        enquiry = self.start()
        enquiries.decline_enquiry(
            psychologist_user=self.psych.user, enquiry_id=enquiry.pk
        )
        self.assertRefused(enquiries.CLOSED, self.send, self.patient.user, enquiry)
        self.assertRefused("another enquiry on", self.start)
        Enquiry.objects.update(closed_at=timezone.now() - timedelta(days=31))
        self.assertEqual(self.start().pk, enquiry.pk)

    def test_block_is_silent_and_stops_care_requests(self):
        enquiry = self.start()
        enquiries.block_enquiry(
            psychologist_user=self.psych.user, enquiry_id=enquiry.pk
        )
        enquiry.refresh_from_db()
        card = enquiries.card(user=self.patient.user, enquiry=enquiry)
        self.assertEqual(card["status"], EnquiryStatus.DECLINED)
        self.assertRefused(enquiries.NOT_AVAILABLE, self.start)
        with self.assertRaises(DomainValidationError):
            request_psychologist(
                patient_user=self.patient.user, psychologist_id=self.psych.pk
            )

    def test_care_request_from_an_enquiry_then_it_closes_for_sending(self):
        enquiry = self.start()
        rel = enquiries.request_care_from_enquiry(
            patient_user=self.patient.user, enquiry_id=enquiry.pk
        )
        accept_request(psychologist_user=self.psych.user, relationship_id=rel.pk)
        self.assertRefused(enquiries.CLOSED, self.send, self.patient.user, enquiry)

    def test_export_and_erasure(self):
        self.start()
        self.assertIn(HELLO, str(export_data(user=self.patient.user)))
        request = request_deletion(user=self.patient.user)
        complete_request(admin=make_admin(), request_id=request.pk)
        self.assertFalse(Enquiry.objects.exists())


class EnquiryApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.psych = public_psychologist()
        self.patient = make_patient()

    def as_(self, user):
        self.client.force_authenticate(user)

    def start(self):
        self.as_(self.patient.user)
        return self.client.post(
            BASE, {"psychologist": self.psych.pk, "body": HELLO}, format="json"
        )

    def test_flow(self):
        res = self.start()
        self.assertEqual(res.status_code, 201, res.data)
        url = f"{BASE}{res.data['id']}/"
        self.as_(self.psych.user)
        self.assertEqual(len(self.client.get(BASE).data["results"]), 1)
        reply = self.client.post(f"{url}messages/", {"body": "Yes."}, format="json")
        self.assertEqual(reply.status_code, 201, reply.data)
        self.as_(self.patient.user)
        self.assertEqual(len(self.client.get(url).data["messages"]), 2)
        care = self.client.post(f"{url}care-request/", {}, format="json")
        self.assertEqual(care.status_code, 201, care.data)
        self.as_(self.psych.user)
        self.assertEqual(self.client.post(f"{url}decline/").status_code, 200)
        self.assertEqual(self.client.post(f"{url}block/").status_code, 200)

    def test_permissions(self):
        pk = self.start().data["id"]
        url = f"{BASE}{pk}/"
        for user in (make_patient().user, make_psychologist().user):
            self.as_(user)
            self.assertEqual(self.client.get(url).status_code, 404)
        self.as_(make_admin())
        self.assertEqual(self.client.get(url).status_code, 403)
        self.as_(self.patient.user)
        self.assertEqual(self.client.post(f"{url}block/").status_code, 403)
        self.as_(self.psych.user)
        self.assertEqual(self.client.post(f"{url}care-request/").status_code, 403)
        res = self.client.post(
            BASE, {"psychologist": self.psych.pk, "body": HELLO}, format="json"
        )
        self.assertEqual(res.status_code, 403)

    def test_field_validation(self):
        self.as_(self.patient.user)
        for data in (
            {"body": HELLO},
            {"psychologist": 0, "body": HELLO},
            {"psychologist": self.psych.pk},
            {"psychologist": self.psych.pk, "body": "<script>x</script>"},
            {"psychologist": self.psych.pk, "body": HELLO, "notes": "x"},
        ):
            res = self.client.post(BASE, data, format="json")
            self.assertEqual(res.status_code, 400, data)
