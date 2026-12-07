"""Reward vouchers on session payments (6.13). A discount lowers what the
patient pays, never the session fee, and the psychologist is credited the full
fee. Stripe is faked (apps.payments.tests); manual payments use the same code."""

from datetime import timedelta

from django.test import override_settings
from django.utils import timezone

from apps.payments import services as pay
from apps.payments.models import Payment, PaymentMethodDetail, PaymentStatus
from apps.payments.tests.test_manual import checked
from apps.appointments.tests.test_services import open_bookings
from apps.payments.tests.test_services import RETURN, PaymentTestCase
from apps.rewards import selectors, services
from apps.rewards.models import RewardVoucher
from core.exceptions import DomainValidationError
from core.testing import make_admin, make_patient


@override_settings(MANUAL_PAYMENTS_ENABLED=True)
class VoucherTestCase(PaymentTestCase):
    def setUp(self):
        super().setUp()
        self.admin = make_admin()
        PaymentMethodDetail.objects.create(
            kind="jazzcash",
            account_title="Demo Account",
            account_number="03001234567",
            is_demo=True,
        )

    def unlock(self, patient=None, points=150):
        """Level 3: one 5% voucher; 500 XP (level 5) adds a 10% one."""
        patient = patient or self.patient
        services.add_correction(
            admin=self.admin,
            patient_profile=patient,
            points=points,
            reason="Seeding a voucher for the test.",
        )
        return RewardVoucher.objects.filter(patient=patient).order_by("level")

    def start(self, session, voucher, **kwargs):
        return pay.start_manual(
            patient_user=self.patient.user,
            session_id=session.pk,
            voucher_id=voucher.pk if voucher else None,
            **kwargs,
        )

    def state(self, voucher):
        voucher.refresh_from_db()
        return selectors.voucher_state(voucher)


class ApplyTests(VoucherTestCase):
    def test_discount_lowers_the_payment_not_the_session_fee(self):
        voucher = self.unlock()[0]  # 5% of 3000
        session = self.confirmed()
        payment = self.start(session, voucher)
        self.assertEqual((payment.amount_pkr, payment.discount_pkr), (2850, 150))
        self.assertEqual(payment.voucher_id, voucher.pk)
        session.refresh_from_db()
        self.assertEqual(session.fee_pkr, 3000)
        self.assertEqual(self.state(voucher), selectors.VoucherState.IN_USE)

    def test_without_a_voucher_nothing_changes(self):
        payment = self.start(self.confirmed(), None)
        self.assertEqual((payment.amount_pkr, payment.discount_pkr), (3000, 0))
        self.assertIsNone(payment.voucher_id)

    def test_card_checkout_charges_the_discounted_amount(self):
        voucher = self.unlock()[0]
        session = self.confirmed()
        payment = pay.start_checkout(
            patient_user=self.patient.user,
            session_id=session.pk,
            return_url=RETURN,
            voucher_id=voucher.pk,
        )
        self.assertEqual(payment.amount_pkr, 2850)
        checkout = self.fake.checkouts[payment.checkout_session_id]
        self.assertEqual(checkout["amount_total"], pay.stripe.minor_units(2850))

    def test_the_payable_amount_never_drops_below_the_minimum(self):
        for points in (1000, 1000, 1000, 200):
            self.unlock(points=points)
        voucher = RewardVoucher.objects.get(patient=self.patient, percent=20)
        open_bookings(self.psych, fee=110)
        session = self.confirmed(slot=-2)
        payment = self.start(session, voucher)
        self.assertEqual(payment.amount_pkr, 100)
        self.assertEqual(payment.discount_pkr, 10)

    def test_voucher_is_used_up_once_paid(self):
        voucher = self.unlock()[0]
        session = self.confirmed()
        payment = self.start(session, voucher)
        with self.captureOnCommitCallbacks(execute=True):
            pay.upload_proof(
                patient_user=self.patient.user,
                payment_id=payment.pk,
                checked=checked(),
            )
            pay.admin_confirm(
                admin=self.admin, payment_id=payment.pk, received_amount_pkr=2850
            )
        self.assertEqual(self.state(voucher), selectors.VoucherState.USED)
        other = self.confirmed(slot=-3)
        with self.assertRaises(DomainValidationError) as caught:
            self.start(other, voucher)
        self.assertEqual(
            caught.exception.errors["voucher_id"], [services.VOUCHER_UNAVAILABLE]
        )

    def test_the_admin_must_confirm_the_discounted_amount(self):
        voucher = self.unlock()[0]
        payment = self.start(self.confirmed(), voucher)
        with self.captureOnCommitCallbacks(execute=True):
            pay.upload_proof(
                patient_user=self.patient.user,
                payment_id=payment.pk,
                checked=checked(),
            )
        with self.assertRaises(DomainValidationError):
            pay.admin_confirm(
                admin=self.admin, payment_id=payment.pk, received_amount_pkr=3000
            )

    def test_two_sessions_cannot_share_one_voucher(self):
        voucher = self.unlock()[0]
        self.start(self.confirmed(), voucher)
        with self.assertRaises(DomainValidationError):
            self.start(self.confirmed(slot=-2), voucher)

    def test_not_your_voucher_and_unknown_ids_are_refused(self):
        stranger = make_patient()
        theirs = self.unlock(stranger)[0]
        session = self.confirmed()
        for voucher_id in (theirs.pk, 99999):
            with self.assertRaises(DomainValidationError):
                pay.start_manual(
                    patient_user=self.patient.user,
                    session_id=session.pk,
                    voucher_id=voucher_id,
                )
        self.assertFalse(Payment.objects.exists())

    def test_expired_voucher_is_refused(self):
        voucher = self.unlock()[0]
        RewardVoucher.objects.filter(pk=voucher.pk).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        self.assertEqual(self.state(voucher), selectors.VoucherState.EXPIRED)
        with self.assertRaises(DomainValidationError):
            self.start(self.confirmed(), voucher)

    def test_voucher_comes_back_when_the_session_is_cancelled_unpaid(self):
        from apps.appointments import services as booking

        voucher = self.unlock()[0]
        session = self.confirmed()
        self.start(session, voucher)
        with self.captureOnCommitCallbacks(execute=True):
            booking.patient_cancel_session(
                patient_user=self.patient.user, session_id=session.pk
            )
        self.assertEqual(self.state(voucher), selectors.VoucherState.AVAILABLE)

    def test_voucher_comes_back_after_a_full_refund(self):
        voucher = self.unlock()[0]
        session = self.confirmed()
        payment = self.start(session, voucher)
        with self.captureOnCommitCallbacks(execute=True):
            pay.upload_proof(
                patient_user=self.patient.user,
                payment_id=payment.pk,
                checked=checked(),
            )
            pay.admin_confirm(
                admin=self.admin, payment_id=payment.pk, received_amount_pkr=2850
            )
            pay.admin_refund(
                admin=self.admin, payment_id=payment.pk, reason="payment_error"
            )
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.REFUNDED)
        self.assertEqual(self.state(voucher), selectors.VoucherState.AVAILABLE)

    def test_psychologist_is_credited_the_full_fee(self):
        from apps.payments import selectors as pay_selectors

        voucher = self.unlock()[0]
        payment = self.start(self.confirmed(), voucher)
        with self.captureOnCommitCallbacks(execute=True):
            pay.upload_proof(
                patient_user=self.patient.user,
                payment_id=payment.pk,
                checked=checked(),
            )
            pay.admin_confirm(
                admin=self.admin, payment_id=payment.pk, received_amount_pkr=2850
            )
        totals = pay_selectors.psychologist_totals(psychologist_profile=self.psych)
        self.assertEqual(totals["total_earned_pkr"], 3000)
        summary = pay_selectors.patient_summary(patient_profile=self.patient)
        self.assertEqual(summary["total_paid_pkr"], 2850)
