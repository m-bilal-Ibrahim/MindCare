"""DRF views for the payments API (6.11).

Views stay thin: parse the request, delegate to services.py (writes) or
selectors.py (reads), then serialize the result. No business logic here.
"""

from django.db import transaction
from django.http import Http404, HttpResponse
from django.urls import reverse
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.payments import selectors, services
from apps.payments.api.serializers import (
    AdminPaymentQuerySerializer,
    AdminPaymentSerializer,
    AdminTotalsSerializer,
    CheckoutSerializer,
    ConfirmSerializer,
    InstructionsSerializer,
    ManualPaymentSerializer,
    ProofLinkSerializer,
    ProofUploadSerializer,
    VoucherBodySerializer,
    PaymentRejectSerializer,
    EarningsTotalsSerializer,
    PatientPaymentSerializer,
    PatientSummarySerializer,
    PsychologistPaymentSerializer,
    RefundSerializer,
    SessionPaymentSerializer,
)
from core.exceptions import DomainValidationError
from core.pagination import StandardPagination
from core.permissions import (
    IsAdmin,
    IsApprovedPsychologist,
    IsPatient,
    IsPsychologist,
    PasswordChangeNotRequired,
)
from integrations.stripe_client.client import StripeError

ERRORS = {
    400: OpenApiResponse(description="Invalid input or not allowed now."),
    404: OpenApiResponse(),
}


def _ip(request):
    return request.META.get("REMOTE_ADDR")


def _run(fn, **kwargs):
    try:
        return fn(**kwargs)
    except services.NotFound as exc:
        raise Http404 from exc
    except DomainValidationError as exc:
        raise ValidationError(exc.errors, code=exc.code) from exc


class PaymentThrottle(UserRateThrottle):
    scope = "payments"


class PaymentReadThrottle(UserRateThrottle):
    scope = "payments_read"


def _throttles(request):
    """Writes: 60 an hour. Reads: 240 a minute."""
    return [PaymentThrottle() if request.method == "POST" else PaymentReadThrottle()]


def _page(view, rows, serializer_cls, **extra):
    paginator = StandardPagination()
    page = paginator.paginate_queryset(rows, view.request, view=view)
    data = serializer_cls(page, many=True, context={"request": view.request}).data
    response = paginator.get_paginated_response(data)
    response.data.update(extra)
    return response


# --- patient ------------------------------------------------------------------


class PatientView(APIView):
    permission_classes = [IsAuthenticated, IsPatient]

    def get_throttles(self):
        return _throttles(self.request)

    def profile(self):
        return self.request.user.patient_profile


class CheckoutView(PatientView):
    @extend_schema(
        request=VoucherBodySerializer,
        responses={200: CheckoutSerializer, **ERRORS},
        description="Pay your confirmed session on Stripe's page (test mode). "
        "Asking again returns the page that is still open. Optional `voucher_id`: "
        "a reward voucher; `amount_pkr` is then the discounted amount.",
    )
    def post(self, request, session_id):
        body = VoucherBodySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        payment = _run(
            services.start_checkout,
            patient_user=request.user,
            session_id=session_id,
            voucher_id=body.validated_data.get("voucher_id"),
            return_url=request.build_absolute_uri(reverse("payments:return")),
            ip=_ip(request),
        )
        return Response(
            CheckoutSerializer(
                {
                    "payment_id": payment.pk,
                    "checkout_url": payment.checkout_url,
                    "amount_pkr": payment.amount_pkr,
                    "discount_pkr": payment.discount_pkr,
                }
            ).data
        )


class InstructionsView(PatientView):
    @extend_schema(
        responses={200: InstructionsSerializer},
        description="Where to send a manual payment. `enabled` is false while manual "
        "payments are off. Methods with `is_demo` are fake: show 'Demo, no real money'.",
    )
    def get(self, request):
        data = {
            "enabled": services.manual_enabled(),
            "methods": selectors.payment_methods(),
        }
        return Response(InstructionsSerializer(data).data)


def _manual_response(payment):
    return ManualPaymentSerializer(
        {
            "payment_id": payment.pk,
            "reference_code": payment.invoice_number,
            "amount_pkr": payment.amount_pkr,
            "discount_pkr": payment.discount_pkr,
            "status": payment.status,
            "rejection_reason": payment.rejection_reason,
            "methods": selectors.payment_methods(),
        }
    ).data


class ManualStartView(PatientView):
    @extend_schema(
        request=VoucherBodySerializer,
        responses={200: ManualPaymentSerializer, **ERRORS},
        description="Start (or reopen) a manual payment for your confirmed session: "
        "pay outside the app using the reference code, then upload a screenshot. "
        "Optional `voucher_id`: a reward voucher; pay the discounted `amount_pkr`.",
    )
    def post(self, request, session_id):
        body = VoucherBodySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        payment = _run(
            services.start_manual,
            patient_user=request.user,
            session_id=session_id,
            voucher_id=body.validated_data.get("voucher_id"),
            ip=_ip(request),
        )
        return Response(_manual_response(payment))


class ProofUploadView(PatientView):
    parser_classes = [MultiPartParser]

    @extend_schema(
        request={"multipart/form-data": ProofUploadSerializer},
        responses={200: ManualPaymentSerializer, **ERRORS},
        description="JPG, PNG or WEBP screenshot, max 5 MB. Sets the payment to "
        "'waiting for confirmation'; uploading again replaces it.",
    )
    def post(self, request, payment_id):
        body = ProofUploadSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        payment = _run(
            services.upload_proof,
            patient_user=request.user,
            payment_id=payment_id,
            checked=body.validated_data["proof"],
            ip=_ip(request),
        )
        return Response(_manual_response(payment))


class RefreshView(PatientView):
    @extend_schema(
        request=None,
        responses={200: SessionPaymentSerializer, **ERRORS},
        description="Call after the Stripe page: the server asks Stripe what happened.",
    )
    def post(self, request, session_id):
        session = _run(
            services.refresh_payment,
            patient_user=request.user,
            session_id=session_id,
        )
        return Response(
            {
                "session_id": session.pk,
                "payment_status": selectors.session_payment_status(session),
            }
        )


class SummaryView(PatientView):
    @extend_schema(responses={200: PatientSummarySerializer})
    def get(self, request):
        data = selectors.patient_summary(patient_profile=self.profile())
        return Response(PatientSummarySerializer(data).data)


class PatientPaymentsView(PatientView):
    @extend_schema(
        operation_id="payments_history",
        responses={200: PatientPaymentSerializer(many=True)},
        description="Your payments, newest first, paginated.",
    )
    def get(self, request):
        rows = selectors.patient_payments(patient_profile=self.profile())
        return _page(self, rows, PatientPaymentSerializer)


class PatientPaymentDetailView(PatientView):
    @extend_schema(responses={200: PatientPaymentSerializer, 404: ERRORS[404]})
    def get(self, request, payment_id):
        payment = selectors.patient_payment(
            patient_profile=self.profile(), payment_id=payment_id
        )
        if payment is None:
            raise Http404
        return Response(PatientPaymentSerializer(payment).data)


# --- psychologist -------------------------------------------------------------


class EarningsView(APIView):
    permission_classes = [IsAuthenticated, IsPsychologist, IsApprovedPsychologist]

    @extend_schema(
        responses={200: PsychologistPaymentSerializer(many=True)},
        description="Your sessions' payments, paginated, plus `totals`. There are "
        "no payouts in this version.",
    )
    def get(self, request):
        profile = request.user.psychologist_profile
        totals = selectors.psychologist_totals(psychologist_profile=profile)
        return _page(
            self,
            selectors.psychologist_payments(psychologist_profile=profile),
            PsychologistPaymentSerializer,
            totals=EarningsTotalsSerializer(totals).data,
        )


# --- admin --------------------------------------------------------------------


class AdminView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin, PasswordChangeNotRequired]

    def get_throttles(self):
        return _throttles(self.request)


class AdminPaymentsView(AdminView):
    @extend_schema(
        parameters=[AdminPaymentQuerySerializer],
        responses={200: AdminPaymentSerializer(many=True)},
        description="Every payment, paginated, plus `totals`.",
    )
    def get(self, request):
        query = AdminPaymentQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        with transaction.atomic():  # the audit row and the read together
            record_access(
                actor=request.user,
                action=AuditAction.VIEW,
                resource_type=AuditResource.PAYMENT,
                ip=_ip(request),
            )
            return _page(
                self,
                selectors.admin_payments(**query.validated_data),
                AdminPaymentSerializer,
                totals=AdminTotalsSerializer(selectors.admin_totals()).data,
            )


class AdminProofView(AdminView):
    @extend_schema(
        responses={200: ProofLinkSerializer, **ERRORS},
        description="A 5-minute link to the screenshot. Every call is audited.",
    )
    def get(self, request, payment_id):
        url = _run(
            services.admin_proof_url,
            admin=request.user,
            payment_id=payment_id,
            ip=_ip(request),
        )
        return Response({"url": url})


class AdminConfirmView(AdminView):
    @extend_schema(
        request=ConfirmSerializer,
        responses={200: AdminPaymentSerializer, **ERRORS},
        description="Confirm a manual payment after checking the real statement. "
        "The amount received must equal the session fee.",
    )
    def post(self, request, payment_id):
        body = ConfirmSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        payment = _run(
            services.admin_confirm,
            admin=request.user,
            payment_id=payment_id,
            received_amount_pkr=body.validated_data["received_amount_pkr"],
            ip=_ip(request),
        )
        return Response(AdminPaymentSerializer(payment).data)


class AdminRejectView(AdminView):
    @extend_schema(
        request=PaymentRejectSerializer,
        responses={200: AdminPaymentSerializer, **ERRORS},
        description="Reject the screenshot. The patient is told why and can upload again.",
    )
    def post(self, request, payment_id):
        body = PaymentRejectSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        payment = _run(
            services.admin_reject,
            admin=request.user,
            payment_id=payment_id,
            reason=body.validated_data["reason"],
            ip=_ip(request),
        )
        return Response(AdminPaymentSerializer(payment).data)


class AdminRefundView(AdminView):
    @extend_schema(
        request=RefundSerializer,
        responses={200: AdminPaymentSerializer, **ERRORS},
        description="Full refund, or retry one that failed. For a manual payment, "
        "send the money back first, then call this to mark it refunded.",
    )
    def post(self, request, payment_id):
        body = RefundSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        payment = _run(
            services.admin_refund,
            admin=request.user,
            payment_id=payment_id,
            reason=body.validated_data["reason"],
            ip=_ip(request),
        )
        return Response(AdminPaymentSerializer(payment).data)


# --- Stripe and the browser ---------------------------------------------------


class StripeWebhookView(APIView):
    """Called by Stripe. The signature is the authentication."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    @extend_schema(exclude=True)
    def post(self, request):
        try:
            services.handle_webhook(
                payload=request.body,
                signature=request.META.get("HTTP_STRIPE_SIGNATURE", ""),
            )
        except StripeError:
            return Response({"detail": "Invalid event."}, status=400)
        return Response({"received": True})


class ReturnView(APIView):
    """Where Stripe sends the browser. It changes nothing."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    @extend_schema(exclude=True)
    def get(self, request):
        return HttpResponse(
            "Return to MindCare to see your payment status.",
            content_type="text/plain; charset=utf-8",
        )
