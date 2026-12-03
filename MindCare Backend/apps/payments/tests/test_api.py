"""API-layer tests for payments (6.11)."""

from apps.audit.models import AccessLog, AuditResource
from apps.payments.tests.test_services import (
    PaymentTestCase,
    paid_event,
    signed,
)
from core.testing import make_admin, make_psychologist

BASE = "/api/v1/payments/"
SESSIONS = "/api/v1/appointments/sessions/"


class PaymentApiTests(PaymentTestCase):
    def get_session(self):
        self.client.force_authenticate(self.patient.user)
        return self.client.get(SESSIONS).data["results"][0]

    def test_pay_through_the_api_then_see_link_invoice_and_totals(self):
        session = self.confirmed()
        row = self.get_session()
        self.assertEqual((row["payment_status"], row["video_link"]), ("unpaid", None))

        res = self.client.post(f"{BASE}sessions/{session.pk}/checkout/")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["checkout_url"].startswith("https://checkout.stripe"))

        checkout_id = list(self.fake.checkouts)[0]
        payload, header = signed(paid_event(self.fake.complete(checkout_id)))
        self.client.force_authenticate(None)
        res = self.client.post(
            BASE + "stripe/webhook/",
            data=payload,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=header,
        )
        self.assertEqual(res.status_code, 200)

        row = self.get_session()
        self.assertEqual(row["payment_status"], "paid")
        self.assertIsNotNone(row["video_link"])
        payment = self.client.get(BASE).data["results"][0]
        detail = self.client.get(f"{BASE}{payment['id']}/")
        self.assertEqual(detail.data["currency"], "PKR")
        self.assertTrue(detail.data["invoice_number"])
        self.assertEqual(
            self.client.get(BASE + "summary/").data["total_paid_pkr"], 3000
        )

        self.client.force_authenticate(self.psych.user)
        res = self.client.get(BASE + "psychologist/earnings/")
        self.assertEqual(res.data["totals"]["total_earned_pkr"], 3000)
        self.assertEqual(res.data["count"], 1)

        admin = make_admin()
        self.client.force_authenticate(admin)
        res = self.client.get(BASE + "admin/")
        self.assertEqual(res.data["totals"]["total_received_pkr"], 3000)
        self.assertTrue(
            AccessLog.objects.filter(
                resource_type=AuditResource.PAYMENT, actor_id=admin.pk
            ).exists()
        )
        url = f"{BASE}admin/{payment['id']}/refund/"
        self.assertEqual(self.client.post(url, {"reason": "nope"}).status_code, 400)
        self.assertEqual(
            self.client.post(url, {"reason": "other", "amount": 1}).status_code, 400
        )
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(
                self.client.post(url, {"reason": "other"}).status_code, 200
            )
        self.assertEqual(len(self.fake.refunded), 1)

    def test_others_see_nothing(self):
        session = self.confirmed()
        payment = self.pay(session)
        other = make_psychologist()
        self.client.force_authenticate(other.user)
        res = self.client.get(BASE + "psychologist/earnings/")
        self.assertEqual(res.data["count"], 0)
        for url in (BASE, BASE + "summary/", BASE + "admin/"):
            self.assertEqual(self.client.get(url).status_code, 403)
        from apps.appointments.tests.test_services import in_care

        self.client.force_authenticate(in_care(self.psych).user)
        self.assertEqual(self.client.get(f"{BASE}{payment.pk}/").status_code, 404)
        res = self.client.post(f"{BASE}sessions/{session.pk}/refresh/")
        self.assertEqual(res.status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(BASE).status_code, 401)

    def test_bad_webhook_and_return_page(self):
        res = self.client.post(
            BASE + "stripe/webhook/", data=b"{}", content_type="application/json"
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.get(BASE + "return/").status_code, 200)
