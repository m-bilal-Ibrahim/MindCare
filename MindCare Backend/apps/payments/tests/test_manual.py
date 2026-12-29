"""Tests for manual payments (docs/decisions.md, 2026-12-06): the patient pays
outside the app, uploads a screenshot and an admin confirms it. Stripe stays
faked and is never called for a manual payment."""

from io import BytesIO

from django.core.cache import cache
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

from apps.appointments import services as booking
from apps.audit.models import AccessLog, AuditResource
from apps.notifications.models import Notification, NotificationType
from apps.payments import selectors, services
from apps.payments.api.serializers import MethodDetailSerializer
from apps.payments.models import (
    Payment,
    PaymentMethod,
    PaymentMethodDetail,
    PaymentStatus,
    RefundReason,
    RejectionReason,
)
from apps.payments.tests.test_services import RETURN, PaymentTestCase
from core.exceptions import DomainValidationError
from core.files import PHOTO_KINDS, check_upload
from core.testing import make_admin, make_patient

BASE = "/api/v1/payments/"
SESSIONS = "/api/v1/appointments/sessions/"


def screenshot(name="shot.png", size=(40, 40)):
    out = BytesIO()
    Image.new("RGB", size, "white").save(out, format="PNG")
    return SimpleUploadedFile(name, out.getvalue(), content_type="image/png")


def checked(name="shot.png"):
    return check_upload(
        screenshot(name), label="Screenshot", allowed=PHOTO_KINDS, max_mb=5
    )


@override_settings(MANUAL_PAYMENTS_ENABLED=True)
class ManualTestCase(PaymentTestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.method = PaymentMethodDetail.objects.create(
            kind="jazzcash",
            account_title="Demo Account",
            account_number="03001234567",
            is_demo=True,
        )
        self.admin = make_admin()

    def start(self, session, user=None):
        return services.start_manual(
            patient_user=user or self.patient.user, session_id=session.pk
        )

    def upload(self, payment, user=None):
        with self.captureOnCommitCallbacks(execute=True):
            return services.upload_proof(
                patient_user=user or self.patient.user,
                payment_id=payment.pk,
                checked=checked(),
            )

    def confirm(self, payment, amount=None):
        with self.captureOnCommitCallbacks(execute=True):
            return services.admin_confirm(
                admin=self.admin,
                payment_id=payment.pk,
                received_amount_pkr=amount or payment.amount_pkr,
            )

    def paid_manually(self, session):
        payment = self.start(session)
        self.upload(payment)
        return self.confirm(payment)


class MethodKindTests(ManualTestCase):
    def add(self, kind):
        return PaymentMethodDetail.objects.create(
            kind=kind,
            account_title="Demo Account",
            account_number="03001234567",
            is_demo=True,
        )

    def test_nayapay_is_accepted_and_serialized(self):
        data = MethodDetailSerializer(self.add("nayapay")).data
        self.assertEqual(data["kind"], "nayapay")
        self.assertEqual(data["kind_label"], "NayaPay")

    def test_unlisted_kind_is_rejected(self):
        for kind in ("", "sadapay", "NayaPay", "<script>"):
            with self.subTest(kind=kind), self.assertRaises(
                DomainValidationError
            ) as ctx:
                self.add(kind)
            self.assertIn("kind", ctx.exception.errors)


class StartTests(ManualTestCase):
    def test_reference_code_is_the_invoice_number(self):
        payment = self.start(self.confirmed())
        self.assertEqual(payment.method, PaymentMethod.MANUAL)
        self.assertEqual(payment.status, PaymentStatus.PENDING)
        self.assertRegex(payment.invoice_number, r"^MC-\d{4}-\d{6}$")

    def test_asking_again_returns_the_same_payment(self):
        session = self.confirmed()
        self.assertEqual(self.start(session).pk, self.start(session).pk)

    def test_off_means_not_available(self):
        session = self.confirmed()
        with override_settings(MANUAL_PAYMENTS_ENABLED=False):
            self.refused(
                services.NOT_AVAILABLE,
                services.start_manual,
                patient_user=self.patient.user,
                session_id=session.pk,
            )

    def test_needs_an_active_method(self):
        session = self.confirmed()
        PaymentMethodDetail.objects.update(is_active=False)
        self.refused(
            services.NOT_AVAILABLE,
            services.start_manual,
            patient_user=self.patient.user,
            session_id=session.pk,
        )

    def test_manual_alone_marks_a_session_for_payment(self):
        with override_settings(PAYMENTS_ENABLED=False):
            self.assertTrue(self.confirmed().payment_required)

    def test_other_patients_session_is_not_found(self):
        session = self.confirmed()
        stranger = make_patient()
        with self.assertRaises(services.NotFound):
            self.start(session, user=stranger.user)

    def test_card_page_and_manual_payment_exclude_each_other(self):
        session = self.confirmed()
        self.start(session)
        self.refused(
            services.ALREADY_OPEN,
            services.start_checkout,
            patient_user=self.patient.user,
            session_id=session.pk,
            return_url=RETURN,
        )
        other = self.confirmed(slot=0)
        self.checkout(other)
        self.refused(
            services.ALREADY_OPEN,
            services.start_manual,
            patient_user=self.patient.user,
            session_id=other.pk,
        )


class ProofTests(ManualTestCase):
    def test_upload_waits_for_an_admin_and_hides_the_link(self):
        session = self.confirmed()
        payment = self.upload(self.start(session))
        self.assertEqual(payment.status, PaymentStatus.AWAITING_CONFIRMATION)
        self.assertTrue(default_storage.exists(payment.proof_key))
        session = type(session).objects.prefetch_related("payments").get(pk=session.pk)
        self.assertEqual(
            selectors.session_payment_status(session), "awaiting_confirmation"
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.admin, type=NotificationType.PAYMENT_PROOF_RECEIVED
            ).exists()
        )

    def test_only_the_owner_can_upload(self):
        payment = self.start(self.confirmed())
        with self.assertRaises(services.NotFound):
            self.upload(payment, user=make_patient().user)

    def test_not_for_a_card_payment(self):
        card = self.checkout(self.confirmed())
        with self.assertRaises(DomainValidationError) as caught:
            self.upload(card)
        self.assertEqual(
            caught.exception.errors["payment"], [services.PROOF_NOT_ALLOWED]
        )

    def test_a_second_upload_replaces_the_first(self):
        payment = self.upload(self.start(self.confirmed()))
        first = payment.proof_key
        payment = self.upload(payment)
        self.assertNotEqual(first, payment.proof_key)
        self.assertFalse(default_storage.exists(first))
        self.assertTrue(default_storage.exists(payment.proof_key))

    def test_admin_link_is_audited_and_needs_a_screenshot(self):
        payment = self.start(self.confirmed())
        with self.assertRaises(DomainValidationError):
            services.admin_proof_url(admin=self.admin, payment_id=payment.pk)
        payment = self.upload(payment)
        url = services.admin_proof_url(admin=self.admin, payment_id=payment.pk)
        self.assertTrue(url)
        self.assertTrue(
            AccessLog.objects.filter(
                resource_type=AuditResource.PAYMENT,
                action="download",
                actor_id=self.admin.pk,
            ).exists()
        )


class ConfirmTests(ManualTestCase):
    def test_confirm_pays_and_deletes_the_screenshot(self):
        session = self.confirmed()
        payment = self.upload(self.start(session))
        key = payment.proof_key
        reference = payment.invoice_number
        payment = self.confirm(payment)
        self.assertEqual(payment.status, PaymentStatus.PAID)
        self.assertEqual(payment.invoice_number, reference)
        self.assertEqual(payment.received_amount_pkr, payment.amount_pkr)
        self.assertEqual(payment.proof_key, "")
        self.assertFalse(default_storage.exists(key))
        for user in (self.patient.user, self.psych.user):
            self.assertTrue(
                Notification.objects.filter(
                    recipient=user, type=NotificationType.PAYMENT_RECEIVED
                ).exists()
            )
        self.assertEqual(
            selectors.patient_summary(patient_profile=self.patient)["total_paid_pkr"],
            payment.amount_pkr,
        )

    def test_the_amount_must_match_the_fee(self):
        payment = self.upload(self.start(self.confirmed()))
        with self.assertRaises(DomainValidationError) as caught:
            services.admin_confirm(
                admin=self.admin,
                payment_id=payment.pk,
                received_amount_pkr=payment.amount_pkr - 1,
            )
        self.assertEqual(
            caught.exception.errors["received_amount_pkr"], [services.WRONG_AMOUNT]
        )
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.AWAITING_CONFIRMATION)

    def test_confirming_twice_or_before_upload_is_refused(self):
        payment = self.start(self.confirmed())
        with self.assertRaises(DomainValidationError):
            self.confirm(payment)
        self.upload(payment)
        self.confirm(payment)
        with self.assertRaises(DomainValidationError):
            self.confirm(payment)

    def test_money_for_a_cancelled_session_is_marked_for_refund(self):
        session = self.confirmed()
        payment = self.upload(self.start(session))
        with self.captureOnCommitCallbacks(execute=True):
            booking.psychologist_cancel_session(
                psychologist_profile=self.psych, session_id=session.pk
            )
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.AWAITING_CONFIRMATION)
        # The money did arrive after all: it goes back.
        payment = self.confirm(payment)
        self.assertEqual(payment.status, PaymentStatus.REFUND_PENDING)
        self.assertEqual(payment.refund_reason, RefundReason.SESSION_UNAVAILABLE)
        self.assertEqual(self.fake.refunded, [])


class RejectTests(ManualTestCase):
    def test_reject_returns_to_waiting_and_allows_a_new_upload(self):
        payment = self.upload(self.start(self.confirmed()))
        key = payment.proof_key
        with self.captureOnCommitCallbacks(execute=True):
            payment = services.admin_reject(
                admin=self.admin,
                payment_id=payment.pk,
                reason=RejectionReason.WRONG_AMOUNT,
            )
        self.assertEqual(payment.status, PaymentStatus.PENDING)
        self.assertEqual(payment.rejection_reason, RejectionReason.WRONG_AMOUNT)
        self.assertFalse(default_storage.exists(key))
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.patient.user, type=NotificationType.PAYMENT_REJECTED
            ).exists()
        )
        payment = self.upload(payment)
        self.assertEqual(payment.status, PaymentStatus.AWAITING_CONFIRMATION)
        self.assertEqual(payment.rejection_reason, "")

    def test_reject_needs_a_listed_reason(self):
        payment = self.upload(self.start(self.confirmed()))
        with self.assertRaises(DomainValidationError):
            services.admin_reject(
                admin=self.admin, payment_id=payment.pk, reason="because"
            )


class CancelAndRefundTests(ManualTestCase):
    def cancel_by_psychologist(self, session):
        with self.captureOnCommitCallbacks(execute=True):
            booking.psychologist_cancel_session(
                psychologist_profile=self.psych, session_id=session.pk
            )

    def test_cancelling_an_unpaid_payment_expires_it(self):
        session = self.confirmed()
        payment = self.start(session)
        self.cancel_by_psychologist(session)
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.EXPIRED)

    def test_paid_then_cancelled_waits_for_the_admin_to_return_the_money(self):
        session = self.confirmed()
        payment = self.paid_manually(session)
        self.cancel_by_psychologist(session)
        payment.refresh_from_db()
        self.assertEqual(payment.status, PaymentStatus.REFUND_PENDING)
        self.assertEqual(payment.refund_reason, RefundReason.PSYCHOLOGIST_CANCELLED)
        self.assertEqual(self.fake.refunded, [])
        with self.captureOnCommitCallbacks(execute=True):
            payment = services.admin_refund(
                admin=self.admin, payment_id=payment.pk, reason="other"
            )
        self.assertEqual(payment.status, PaymentStatus.REFUNDED)
        self.assertIsNotNone(payment.refunded_at)
        self.assertEqual(payment.refund_reason, RefundReason.PSYCHOLOGIST_CANCELLED)
        self.assertEqual(self.fake.refunded, [])
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.patient.user, type=NotificationType.PAYMENT_REFUNDED
            ).exists()
        )

    def test_admin_can_refund_a_paid_manual_payment(self):
        payment = self.paid_manually(self.confirmed())
        with self.captureOnCommitCallbacks(execute=True):
            payment = services.admin_refund(
                admin=self.admin, payment_id=payment.pk, reason="payment_error"
            )
        self.assertEqual(payment.status, PaymentStatus.REFUNDED)
        self.assertEqual(payment.refund_reason, RefundReason.PAYMENT_ERROR)
        self.assertEqual(Payment.objects.filter(status="refunded").count(), 1)


class ManualApiTests(ManualTestCase):
    def test_full_flow_through_the_api(self):
        session = self.confirmed()
        self.client.force_authenticate(self.patient.user)

        res = self.client.get(BASE + "instructions/")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["enabled"])
        self.assertTrue(res.data["methods"][0]["is_demo"])

        res = self.client.post(f"{BASE}sessions/{session.pk}/manual/")
        self.assertEqual(res.status_code, 200)
        payment_id = res.data["payment_id"]
        self.assertTrue(res.data["reference_code"].startswith("MC-"))
        self.assertEqual(res.data["status"], "pending")

        bad = SimpleUploadedFile("x.txt", b"not an image", content_type="text/plain")
        res = self.client.post(
            f"{BASE}{payment_id}/proof/", {"proof": bad}, format="multipart"
        )
        self.assertEqual(res.status_code, 400)
        res = self.client.post(f"{BASE}{payment_id}/proof/", {}, format="multipart")
        self.assertEqual(res.status_code, 400)

        res = self.client.post(
            f"{BASE}{payment_id}/proof/", {"proof": screenshot()}, format="multipart"
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["status"], "awaiting_confirmation")
        detail = self.client.get(f"{BASE}{payment_id}/")
        self.assertEqual(detail.data["method"], "manual")
        self.assertEqual(detail.data["status"], "awaiting_confirmation")
        row = self.client.get(SESSIONS).data["results"][0]
        self.assertEqual(row["payment_status"], "awaiting_confirmation")
        self.assertIsNone(row["video_link"])

        # A patient can't use the admin endpoints.
        for path, body in (
            ("confirm/", {"received_amount_pkr": 3000}),
            ("reject/", {"reason": "other"}),
        ):
            res = self.client.post(f"{BASE}admin/{payment_id}/{path}", body)
            self.assertEqual(res.status_code, 403)
        self.assertEqual(
            self.client.get(f"{BASE}admin/{payment_id}/proof/").status_code, 403
        )

        self.client.force_authenticate(self.admin)
        res = self.client.get(BASE + "admin/?status=awaiting_confirmation")
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["totals"]["awaiting_confirmation"], 1)
        self.assertTrue(res.data["results"][0]["has_proof"])
        res = self.client.get(f"{BASE}admin/{payment_id}/proof/")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["url"])

        res = self.client.post(
            f"{BASE}admin/{payment_id}/confirm/", {"received_amount_pkr": 1}
        )
        self.assertEqual(res.status_code, 400)
        res = self.client.post(
            f"{BASE}admin/{payment_id}/confirm/", {"received_amount_pkr": 3000}
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["status"], "paid")
        self.assertFalse(res.data["has_proof"])

        self.client.force_authenticate(self.patient.user)
        row = self.client.get(SESSIONS).data["results"][0]
        self.assertEqual(row["payment_status"], "paid")
        self.assertIsNotNone(row["video_link"])
        self.assertEqual(
            self.client.get(BASE + "summary/").data["total_paid_pkr"], 3000
        )

    def test_reject_then_try_again(self):
        session = self.confirmed()
        payment = self.upload(self.start(session))
        self.client.force_authenticate(self.admin)
        res = self.client.post(
            f"{BASE}admin/{payment.pk}/reject/", {"reason": "made up"}
        )
        self.assertEqual(res.status_code, 400)
        res = self.client.post(
            f"{BASE}admin/{payment.pk}/reject/", {"reason": "unreadable_proof"}
        )
        self.assertEqual(res.status_code, 200)
        self.client.force_authenticate(self.patient.user)
        detail = self.client.get(f"{BASE}{payment.pk}/")
        self.assertEqual(detail.data["status"], "pending")
        self.assertEqual(detail.data["rejection_reason"], "unreadable_proof")

    def test_nobody_else_sees_the_payment_or_uploads(self):
        payment = self.start(self.confirmed())
        self.client.force_authenticate(make_patient().user)
        self.assertEqual(self.client.get(f"{BASE}{payment.pk}/").status_code, 404)
        res = self.client.post(
            f"{BASE}{payment.pk}/proof/", {"proof": screenshot()}, format="multipart"
        )
        self.assertEqual(res.status_code, 404)
        self.client.force_authenticate(self.psych.user)
        self.assertEqual(self.client.get(BASE + "instructions/").status_code, 403)

    def test_unauthenticated_is_refused(self):
        self.assertEqual(self.client.get(BASE + "instructions/").status_code, 401)


class ProofStorageHygieneTests(ManualTestCase):
    def test_a_refused_upload_stores_nothing(self):
        session = self.confirmed()
        payment = self.start(session)
        type(session).objects.filter(pk=session.pk).update(status="cancelled")
        with self.assertRaises(DomainValidationError):
            self.upload(payment)
        folder = f"payment-proofs/{payment.pk}"
        self.assertFalse(default_storage.exists(folder))
        payment.refresh_from_db()
        self.assertEqual(payment.proof_key, "")
