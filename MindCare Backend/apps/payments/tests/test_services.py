"""Service-layer tests for payments (6.11). Stripe is always faked."""

import hashlib
import hmac
import itertools
import json
import time
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.appointments import services as booking
from apps.appointments.models import Session
from apps.appointments.tests.test_services import in_care, open_bookings
from apps.audit.models import AccessLog, AuditResource
from apps.notifications.models import Notification, NotificationType
from apps.payments import selectors, services
from apps.payments.models import Payment, PaymentStatus, RefundReason
from apps.relationships.services import patient_end_relationship
from core.exceptions import DomainValidationError
from core.testing import make_admin, make_psychologist
from integrations.stripe_client import client as stripe

RETURN = "http://testserver/api/v1/payments/return/"
SECRET = "whsec_test_only"
ON = override_settings(
    PAYMENTS_ENABLED=True,
    STRIPE_SECRET_KEY="sk_test_fake",
    STRIPE_WEBHOOK_SECRET=SECRET,
)


class FakeStripe:
    def __init__(self):
        self.ids = itertools.count(1)
        self.checkouts = {}
        self.refunded = []
        self.expired = []
        self.refund_error = None

    def create(self, *, amount_pkr, **kwargs):
        checkout_id = f"cs_test_{next(self.ids)}"
        self.checkouts[checkout_id] = {
            "id": checkout_id,
            "url": f"https://checkout.stripe.com/{checkout_id}",
            "status": "open",
            "payment_status": "unpaid",
            "amount_total": amount_pkr * 100,
            "currency": "pkr",
            "payment_intent": f"pi_{checkout_id}",
        }
        return dict(self.checkouts[checkout_id])

    def retrieve(self, checkout_id):
        return dict(self.checkouts[checkout_id])

    def expire(self, checkout_id):
        self.expired.append(checkout_id)

    def refund(self, payment_intent_id):
        if self.refund_error:
            raise self.refund_error
        self.refunded.append(payment_intent_id)
        return {"id": "re_1", "status": "succeeded"}

    def complete(self, checkout_id):
        self.checkouts[checkout_id].update(status="complete", payment_status="paid")
        return dict(self.checkouts[checkout_id])


def signed(event, *, secret=SECRET, at=None):
    payload = json.dumps(event).encode()
    at = int(at or time.time())
    digest = hmac.new(secret.encode(), f"{at}.".encode() + payload, hashlib.sha256)
    return payload, f"t={at},v1={digest.hexdigest()}"


def paid_event(checkout, event_id="evt_1", **extra):
    return {
        "id": event_id,
        "type": "checkout.session.completed",
        "livemode": False,
        "data": {"object": checkout},
        **extra,
    }


@ON
class PaymentTestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.fake = FakeStripe()
        for name, fn in (
            ("create_checkout_session", self.fake.create),
            ("retrieve_checkout_session", self.fake.retrieve),
            ("expire_checkout_session", self.fake.expire),
            ("create_refund", self.fake.refund),
        ):
            patcher = mock.patch.object(stripe, name, fn)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.psych = make_psychologist()
        open_bookings(self.psych)
        self.patient = in_care(self.psych)

    def confirmed(self, slot=-1):
        """A confirmed session far enough ahead to cancel for free."""
        session = booking.book_session(
            patient_user=self.patient.user,
            starts_at=selectors_free(self.psych)[slot],
        )
        booking.confirm_session(psychologist_profile=self.psych, session_id=session.pk)
        return Session.objects.get(pk=session.pk)

    def checkout(self, session):
        return services.start_checkout(
            patient_user=self.patient.user, session_id=session.pk, return_url=RETURN
        )

    def webhook(self, event):
        payload, header = signed(event)
        with self.captureOnCommitCallbacks(execute=True):
            services.handle_webhook(payload=payload, signature=header)

    def pay(self, session):
        payment = self.checkout(session)
        self.webhook(paid_event(self.fake.complete(payment.checkout_session_id)))
        payment.refresh_from_db()
        return payment

    def refused(self, message, fn, **kwargs):
        with self.assertRaises(DomainValidationError) as caught:
            fn(**kwargs)
        self.assertEqual(caught.exception.errors["payment"], [message])


def selectors_free(psych):
    from apps.appointments.selectors import free_slots

    return free_slots(psych)


class CheckoutTests(PaymentTestCase):
    def test_confirmation_marks_the_session_for_payment(self):
        self.assertTrue(self.confirmed().payment_required)

    def test_off_means_nothing_changes(self):
        with override_settings(PAYMENTS_ENABLED=False):
            session = self.confirmed()
            self.assertFalse(session.payment_required)
            self.refused(
                services.NOT_AVAILABLE,
                services.start_checkout,
                patient_user=self.patient.user,
                session_id=session.pk,
                return_url=RETURN,
            )
        # Confirmed while off: never charged, even once switched on.
        self.refused(
            services.NOT_PAYABLE,
            services.start_checkout,
            patient_user=self.patient.user,
            session_id=session.pk,
            return_url=RETURN,
        )

    def test_live_key_is_never_used(self):
        with override_settings(STRIPE_SECRET_KEY="sk_live_x"):
            self.assertFalse(services.payments_enabled())
            with self.assertRaises(stripe.StripeError):
                stripe._request("GET", "checkout/sessions/x")

    def test_asking_twice_returns_the_open_page(self):
        session = self.confirmed()
        first = self.checkout(session)
        self.assertEqual(first.amount_pkr, 3000)
        self.assertEqual(self.checkout(session).pk, first.pk)
        self.assertEqual(Payment.objects.count(), 1)

    def test_expired_page_is_replaced(self):
        session = self.confirmed()
        first = self.checkout(session)
        self.fake.checkouts[first.checkout_session_id]["status"] = "expired"
        self.assertNotEqual(self.checkout(session).pk, first.pk)
        first.refresh_from_db()
        self.assertEqual(first.status, PaymentStatus.EXPIRED)

    def test_only_your_own_session(self):
        session = self.confirmed()
        other = in_care(self.psych)
        with self.assertRaises(services.NotFound):
            services.start_checkout(
                patient_user=other.user, session_id=session.pk, return_url=RETURN
            )

    def test_stripe_failure_leaves_no_payment(self):
        session = self.confirmed()
        error = stripe.StripeError("http_400", code="amount_too_small")
        with mock.patch.object(
            stripe, "create_checkout_session", side_effect=error
        ), self.assertLogs("apps.payments.services", "WARNING"):
            self.refused(
                services.AMOUNT_REFUSED,
                services.start_checkout,
                patient_user=self.patient.user,
                session_id=session.pk,
                return_url=RETURN,
            )
        self.assertEqual(Payment.objects.count(), 0)


class SettlementTests(PaymentTestCase):
    def test_paid_webhook_records_invoice_audit_and_notifies(self):
        session = self.confirmed()
        payment = self.pay(session)
        self.assertEqual(payment.status, PaymentStatus.PAID)
        self.assertRegex(payment.invoice_number, r"^MC-\d{4}-\d{6}$")
        self.assertTrue(
            AccessLog.objects.filter(resource_type=AuditResource.PAYMENT).exists()
        )
        self.assertEqual(
            Notification.objects.filter(type=NotificationType.PAYMENT_RECEIVED).count(),
            2,
        )
        self.refused(
            services.ALREADY_PAID,
            services.start_checkout,
            patient_user=self.patient.user,
            session_id=session.pk,
            return_url=RETURN,
        )

    def test_repeated_event_changes_nothing(self):
        payment = self.checkout(self.confirmed())
        event = paid_event(self.fake.complete(payment.checkout_session_id))
        self.webhook(event)
        before = AccessLog.objects.count()
        self.webhook(event)
        self.assertEqual(AccessLog.objects.count(), before)

    def test_forged_stale_and_live_events_are_refused(self):
        payment = self.checkout(self.confirmed())
        checkout = self.fake.complete(payment.checkout_session_id)
        bad = [
            signed(paid_event(checkout), secret="whsec_wrong"),
            signed(paid_event(checkout), at=time.time() - 3600),
            signed(paid_event(checkout, livemode=True)),
            (b"{}", ""),
            (b"{}", "t=١,v1=é"),
        ]
        for payload, header in bad:
            with self.assertRaises(stripe.StripeError):
                services.handle_webhook(payload=payload, signature=header)
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.PENDING)

    def test_wrong_amount_is_not_accepted(self):
        payment = self.checkout(self.confirmed())
        checkout = self.fake.complete(payment.checkout_session_id)
        checkout["amount_total"] = 100
        with self.assertLogs("apps.payments.services", "ERROR"):
            self.webhook(paid_event(checkout))
        payment.refresh_from_db()
        # The money is sent back, not kept, and the admins are told.
        self.assertIn(
            payment.status, (PaymentStatus.REFUND_PENDING, PaymentStatus.REFUNDED)
        )
        self.assertEqual(payment.refund_reason, "payment_error")
        self.assertEqual(self.fake.refunded, [payment.payment_intent_id])

    def test_refresh_asks_stripe(self):
        session = self.confirmed()
        payment = self.checkout(session)
        found = services.refresh_payment(
            patient_user=self.patient.user, session_id=session.pk
        )
        self.assertEqual(selectors.session_payment_status(found), "unpaid")
        self.fake.complete(payment.checkout_session_id)
        found = services.refresh_payment(
            patient_user=self.patient.user, session_id=session.pk
        )
        self.assertEqual(selectors.session_payment_status(found), "paid")


class RefundTests(PaymentTestCase):
    def cancel(self, fn, **kwargs):
        with self.captureOnCommitCallbacks(execute=True):
            fn(**kwargs)

    def test_patient_in_time_is_refunded(self):
        session = self.confirmed()
        payment = self.pay(session)
        self.cancel(
            booking.patient_cancel_session,
            patient_user=self.patient.user,
            session_id=session.pk,
        )
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.REFUNDED)
        self.assertEqual(payment.refund_reason, RefundReason.PATIENT_CANCELLED)

    def test_late_patient_cancellation_is_not_refunded(self):
        session = self.confirmed()
        payment = self.pay(session)
        soon = timezone.now() + timedelta(hours=2)
        Session.objects.filter(pk=session.pk).update(
            starts_at=soon,
            ends_at=soon + timedelta(minutes=50),
            blocked_until=soon + timedelta(minutes=60),
        )
        self.cancel(
            booking.patient_cancel_session,
            patient_user=self.patient.user,
            session_id=session.pk,
        )
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.PAID)
        self.assertEqual(self.fake.refunded, [])

    def test_psychologist_cancel_and_care_ending_refund(self):
        first, second = self.confirmed(-1), self.confirmed(-5)
        a, b = self.pay(first), None
        payment = self.checkout(second)
        self.webhook(
            paid_event(self.fake.complete(payment.checkout_session_id), "evt_2")
        )
        self.cancel(
            booking.psychologist_cancel_session,
            psychologist_profile=self.psych,
            session_id=first.pk,
        )
        self.cancel(
            patient_end_relationship, patient_user=self.patient.user, confirm=True
        )
        a.refresh_from_db()
        b = Payment.objects.get(pk=payment.pk)
        self.assertEqual(a.refund_reason, RefundReason.PSYCHOLOGIST_CANCELLED)
        self.assertEqual(b.refund_reason, RefundReason.CARE_ENDED)
        self.assertEqual(len(self.fake.refunded), 2)

    def test_paying_after_cancellation_is_sent_back(self):
        session = self.confirmed()
        payment = self.checkout(session)
        self.cancel(
            booking.psychologist_cancel_session,
            psychologist_profile=self.psych,
            session_id=session.pk,
        )
        self.assertEqual(self.fake.expired, [payment.checkout_session_id])
        self.webhook(paid_event(self.fake.complete(payment.checkout_session_id)))
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.REFUNDED)
        self.assertEqual(payment.refund_reason, RefundReason.SESSION_UNAVAILABLE)

    def test_failed_refund_does_not_block_and_admin_retries(self):
        session = self.confirmed()
        payment = self.pay(session)
        self.fake.refund_error = stripe.StripeError("URLError")
        with self.assertLogs("apps.payments.services", "WARNING"):
            self.cancel(
                booking.psychologist_cancel_session,
                psychologist_profile=self.psych,
                session_id=session.pk,
            )
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.REFUND_FAILED)
        self.fake.refund_error = None
        with self.captureOnCommitCallbacks(execute=True):
            services.admin_refund(
                admin=make_admin(), payment_id=payment.pk, reason="other"
            )
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.REFUNDED)
        self.refused(
            services.NOT_REFUNDABLE,
            services.admin_refund,
            admin=make_admin(),
            payment_id=payment.pk,
            reason="other",
        )

    def test_admin_reason_is_limited(self):
        payment = self.pay(self.confirmed())
        with self.assertRaises(DomainValidationError):
            services.admin_refund(
                admin=make_admin(), payment_id=payment.pk, reason="care_ended"
            )


class TotalsTests(PaymentTestCase):
    def test_totals_follow_the_money(self):
        first = self.confirmed(-1)
        self.confirmed(-5)
        self.pay(first)
        summary = selectors.patient_summary(patient_profile=self.patient)
        self.assertEqual(summary["total_paid_pkr"], 3000)
        self.assertEqual(len(summary["unpaid_sessions"]), 1)
        totals = selectors.psychologist_totals(psychologist_profile=self.psych)
        self.assertEqual(totals["total_earned_pkr"], 3000)
        self.assertEqual(totals["unpaid_sessions"], 1)
        with self.captureOnCommitCallbacks(execute=True):
            booking.psychologist_cancel_session(
                psychologist_profile=self.psych, session_id=first.pk
            )
        summary = selectors.patient_summary(patient_profile=self.patient)
        self.assertEqual(summary["total_paid_pkr"], 0)
        self.assertEqual(summary["total_refunded_pkr"], 3000)
