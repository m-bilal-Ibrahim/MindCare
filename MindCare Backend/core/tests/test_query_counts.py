"""No N+1 queries on the main list endpoints: the number of queries for a list
with two rows must be the same with five (docs/engineering-standards.md)."""

from datetime import timedelta

from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import ApprovalStatus
from apps.appointments.models import Session, SessionStatus
from apps.emergency.models import SOSEvent
from apps.messaging.models import Conversation, Message
from apps.moderation.models import Report, ReportReason
from apps.motivation.models import Quote
from apps.notifications.models import Notification
from apps.relationships.models import CareRelationship, RelationshipStatus
from apps.wellness.models import WellnessItem
from core.testing import make_admin, make_patient, make_psychologist


def care(psych, status=RelationshipStatus.ACCEPTED, patient=None):
    now = timezone.now()
    ended = status == RelationshipStatus.ENDED
    return CareRelationship.objects.create(
        patient=patient or make_patient(),
        psychologist=psych,
        status=status,
        expires_at=now + timedelta(days=3),
        responded_at=None if status == RelationshipStatus.PENDING else now,
        ended_at=now if ended else None,
    )


def session(rel, days):
    start = timezone.now() + timedelta(days=days)
    end = start + timedelta(minutes=50)
    return Session.objects.create(
        relationship=rel,
        patient=rel.patient,
        psychologist=rel.psychologist,
        status=SessionStatus.CONFIRMED,
        starts_at=start,
        ends_at=end,
        blocked_until=end + timedelta(minutes=10),
        duration_minutes=50,
        fee_pkr=3000,
        requested_starts_at=start,
    )


class QueryCountTests(APITestCase):
    def setUp(self):
        self.psych = make_psychologist()
        self.patient = make_patient()
        self.admin = make_admin()
        self.rel = care(self.psych, patient=self.patient)
        self.day = 0

    def next_day(self):
        self.day += 1
        return self.day

    def assertFlat(self, user, url, add_row, *, rows_key=None):
        def fetch():
            cache.clear()
            # A fresh instance: no related objects cached from building rows.
            self.client.force_authenticate(type(user).objects.get(pk=user.pk))
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, response.content)
            body = response.json()
            return body["results"] if isinstance(body, dict) else body

        add_row()
        add_row()
        with CaptureQueriesContext(connection) as before:
            small = fetch()
        for _ in range(3):
            add_row()
        with CaptureQueriesContext(connection) as after:
            large = fetch()
        self.assertGreater(len(large), len(small), "the rows never reached the list")
        self.assertEqual(
            len(after),
            len(before),
            "\n".join(q["sql"][:160] for q in after.captured_queries),
        )
        with self.assertNumQueries(len(before)):
            fetch()

    # --- patient ------------------------------------------------------------

    def test_directory(self):
        self.assertFlat(
            self.patient.user,
            "/api/v1/psychologists/directory/",
            make_psychologist,
        )

    def test_my_requests(self):
        self.assertFlat(
            self.patient.user,
            "/api/v1/relationships/requests/",
            lambda: care(
                make_psychologist(), RelationshipStatus.ENDED, patient=self.patient
            ),
        )

    def test_my_sessions(self):
        self.assertFlat(
            self.patient.user,
            "/api/v1/appointments/sessions/",
            lambda: session(self.rel, self.next_day()),
        )

    def test_wellness_items(self):
        self.assertFlat(
            self.patient.user,
            "/api/v1/wellness/items/",
            lambda: WellnessItem.objects.create(
                kind="article",
                category="sleep",
                title="Winding down",
                summary="A calm evening routine for better sleep.",
                body="Put screens away and keep the room quiet and dim at night.",
                duration_minutes=5,
                is_published=True,
            ),
        )

    def test_quotes(self):
        self.assertFlat(
            self.patient.user,
            "/api/v1/motivation/quotes/?page_size=50",
            lambda: Quote.objects.create(text="One small step is still a step."),
        )

    def test_notifications(self):
        self.assertFlat(
            self.patient.user,
            "/api/v1/notifications/",
            lambda: Notification.objects.create(
                recipient=self.patient.user,
                type="new_message",
                title="New message",
                body="You have a new message.",
                target_type="conversation",
                target_id=1,
            ),
        )

    def test_my_conversations(self):
        def add():
            conversation = Conversation.objects.create(
                patient=self.patient, psychologist=make_psychologist()
            )
            Message.objects.create(
                conversation=conversation,
                sender=conversation.psychologist.user,
                body="Hello",
            )

        self.assertFlat(self.patient.user, "/api/v1/messaging/conversations/", add)

    # --- psychologist ---------------------------------------------------------

    def test_psychologist_conversations(self):
        def add():
            rel = care(self.psych)
            Conversation.objects.create(patient=rel.patient, psychologist=self.psych)

        self.assertFlat(self.psych.user, "/api/v1/messaging/conversations/", add)

    def test_patient_list(self):
        self.assertFlat(
            self.psych.user,
            "/api/v1/relationships/patients/",
            lambda: care(self.psych),
        )

    def test_inbox(self):
        self.assertFlat(
            self.psych.user,
            "/api/v1/relationships/inbox/",
            lambda: care(self.psych, RelationshipStatus.PENDING),
        )

    def test_history(self):
        self.assertFlat(
            self.psych.user,
            "/api/v1/relationships/history/",
            lambda: care(self.psych, RelationshipStatus.ENDED),
        )

    def test_psychologist_sessions(self):
        self.assertFlat(
            self.psych.user,
            "/api/v1/appointments/psychologist/sessions/",
            lambda: session(care(self.psych), self.next_day()),
        )

    # --- admin ----------------------------------------------------------------

    def test_admin_users(self):
        self.assertFlat(self.admin, "/api/v1/accounts/admin/users/", make_patient)

    def test_admin_psychologists(self):
        self.assertFlat(
            self.admin, "/api/v1/accounts/admin/psychologists/", make_psychologist
        )

    def test_pending_accounts(self):
        self.assertFlat(
            self.admin,
            "/api/v1/accounts/admin/pending/?role=psychologist",
            # A shared number and a CNIC, so both review flags are looked up.
            lambda: make_psychologist(
                approval_status=ApprovalStatus.PENDING,
                ahpc_registration_number="AHPC-CP-001",
                cnic="3520212345671",
            ),
        )

    def test_admin_reports(self):
        def add():
            psych = make_psychologist()
            rel = care(psych)
            Report.objects.create(
                reporter=rel.patient.user,
                reported_user=psych.user,
                relationship=rel,
                reason=ReportReason.values[0],
            )

        self.assertFlat(self.admin, "/api/v1/moderation/admin/reports/", add)

    def test_admin_sos_queue(self):
        self.assertFlat(
            self.admin,
            "/api/v1/emergency/admin/sos/",
            lambda: SOSEvent.objects.create(
                patient=make_patient(), location_source="none"
            ),
        )
