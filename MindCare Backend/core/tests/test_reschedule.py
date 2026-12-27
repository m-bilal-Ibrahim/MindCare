"""Patient reschedule (docs/decisions.md, 2026-12-27)."""

from datetime import timedelta

from django.utils import timezone

from apps.appointments.models import Session, SessionStatus
from apps.appointments.tests.test_services import BASE, BookingTestCase, in_care, iso
from apps.payments.models import Payment, PaymentMethod, PaymentStatus


class RescheduleTests(BookingTestCase):
    def reschedule(self, pk, starts_at, patient=None):
        self.as_patient(patient)
        return self.client.post(
            f"{BASE}sessions/{pk}/reschedule/", {"starts_at": iso(starts_at)}
        )

    def test_a_confirmed_session_goes_back_to_the_psychologist(self):
        session = self.make_session(starts_at=self.slots[-10])
        done = self.reschedule(session.pk, self.slots[-1])
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(done.data["status"], SessionStatus.REQUESTED)
        self.assertIsNone(done.data["confirmed_at"])
        self.assertIsNone(done.data["video_link"])
        session.refresh_from_db()
        self.assertEqual(session.starts_at, self.slots[-1])
        self.assertEqual(session.fee_pkr, 3000)

    def test_a_request_can_move_too(self):
        pk = self.book(self.slots[-10]).data["id"]
        self.assertEqual(self.reschedule(pk, self.slots[-1]).status_code, 200)

    def test_refused(self):
        session = self.make_session(starts_at=self.slots[-10])
        for starts_at in (
            session.starts_at,  # same time
            timezone.now() - timedelta(days=1),
            self.slots[-1] + timedelta(minutes=7),  # not a free slot
        ):
            response = self.reschedule(session.pk, starts_at)
            self.assertEqual(response.status_code, 400, starts_at)
        soon = self.make_session(starts_at=timezone.now() + timedelta(hours=5))
        late = self.reschedule(soon.pk, self.slots[-1])
        self.assertEqual(late.status_code, 400)
        cancelled = self.make_session(
            starts_at=self.slots[-20], status=SessionStatus.CANCELLED
        )
        self.assertEqual(self.reschedule(cancelled.pk, self.slots[-1]).status_code, 400)
        other = in_care(self.psych)
        self.assertEqual(
            self.reschedule(session.pk, self.slots[-1], other).status_code, 404
        )
        self.as_psych()
        self.assertEqual(
            self.client.post(f"{BASE}sessions/{session.pk}/reschedule/").status_code,
            403,
        )

    def test_money_in_play_means_cancel_and_book_again(self):
        session = self.make_session(starts_at=self.slots[-10])
        Payment.objects.create(
            session=session,
            patient=self.patient,
            psychologist=self.psych,
            method=PaymentMethod.MANUAL,
            status=PaymentStatus.PAID,
            amount_pkr=3000,
        )
        self.assertEqual(self.reschedule(session.pk, self.slots[-1]).status_code, 400)
        self.assertEqual(
            Session.objects.get(pk=session.pk).status, SessionStatus.CONFIRMED
        )
