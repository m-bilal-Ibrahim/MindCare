"""DRF serializers for the payments API (6.11)."""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.patients.selectors import (
    get_patient_display_identity,
    list_display_identity,
)
from apps.payments.models import (
    ADMIN_REFUND_REASONS,
    CHARGED_STATUSES,
    Payment,
    PaymentMethodDetail,
    PaymentStatus,
    RejectionReason,
)
from apps.payments.selectors import SessionPaymentStatus
from core.files import PHOTO_KINDS, check_upload
from core.serializers import (
    RejectUnknownFieldsMixin,
    RejectUnknownQueryKeysMixin,
    whole_number_field,
)
from integrations.storage_client import client as storage

_SESSION_SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "integer"},
        "starts_at": {"type": "string", "format": "date-time"},
        "duration_minutes": {"type": "integer"},
        "status": {"type": "string"},
    },
}
_PERSON_SCHEMA = {
    "type": "object",
    "properties": {"id": {"type": "integer"}, "full_name": {"type": "string"}},
}
_IDENTITY_SCHEMA = {
    "type": "object",
    "properties": {
        "display_name": {"type": "string"},
        "is_real_name": {"type": "boolean"},
    },
}
CHARGED_CHOICES = [(s.value, s.label) for s in CHARGED_STATUSES]
ADMIN_LIST_CHOICES = [
    (
        PaymentStatus.AWAITING_CONFIRMATION.value,
        PaymentStatus.AWAITING_CONFIRMATION.label,
    ),
    *CHARGED_CHOICES,
]
PROOF_MAX_MB = 5
PROOF_MAX_SIDE = 2000  # pixels; a screenshot stays readable


class VoucherBodySerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    voucher_id = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1,
        help_text="A reward voucher of yours (rewards/me/vouchers/) to use on this "
        "payment. Only applies when the payment is created.",
    )


class CheckoutSerializer(serializers.Serializer):
    payment_id = serializers.IntegerField()
    checkout_url = serializers.URLField(help_text="Open this in a browser to pay.")
    amount_pkr = serializers.IntegerField()
    discount_pkr = serializers.IntegerField()


class SessionPaymentSerializer(serializers.Serializer):
    session_id = serializers.IntegerField()
    payment_status = serializers.ChoiceField(choices=SessionPaymentStatus.CHOICES)


class _PaymentBase(serializers.ModelSerializer):
    """The invoice, which is also the receipt once paid."""

    currency = serializers.SerializerMethodField()
    status = serializers.ChoiceField(choices=PaymentStatus.choices, read_only=True)
    session = serializers.SerializerMethodField()
    # Manual payments: the invoice number is also the reference code to quote.

    _FIELDS = [
        "id",
        "invoice_number",
        "method",
        "status",
        "rejection_reason",
        "amount_pkr",
        "currency",
        "paid_at",
        "refunded_at",
        "refund_reason",
        "session",
    ]

    def get_currency(self, obj) -> str:
        return "PKR"

    @extend_schema_field(_SESSION_SCHEMA)
    def get_session(self, obj):
        session = obj.session
        return {
            "id": session.pk,
            "starts_at": serializers.DateTimeField().to_representation(
                session.starts_at
            ),
            "duration_minutes": session.duration_minutes,
            "status": session.effective_status,
        }


class PatientPaymentSerializer(_PaymentBase):
    psychologist = serializers.SerializerMethodField()
    patient_name = serializers.CharField(source="patient.user.full_name")

    class Meta:
        model = Payment
        fields = [*_PaymentBase._FIELDS, "discount_pkr", "psychologist", "patient_name"]
        read_only_fields = fields

    @extend_schema_field(_PERSON_SCHEMA)
    def get_psychologist(self, obj):
        return {"id": obj.psychologist_id, "full_name": obj.psychologist.user.full_name}


class PsychologistPaymentSerializer(_PaymentBase):
    patient = serializers.SerializerMethodField(
        help_text="Real name while the patient is yours, else the pseudonym."
    )
    # The full session fee: a patient's reward discount (6.13) is the platform's
    # cost and the psychologist never sees it.
    amount_pkr = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [*_PaymentBase._FIELDS, "patient"]
        read_only_fields = fields

    def get_amount_pkr(self, obj) -> int:
        return obj.amount_pkr + obj.discount_pkr

    @extend_schema_field(_IDENTITY_SCHEMA)
    def get_patient(self, obj):
        return get_patient_display_identity(
            patient_profile=obj.patient, viewer=self.context["request"].user
        )


class AdminPaymentSerializer(_PaymentBase):
    patient_user_id = serializers.IntegerField(source="patient.user_id")
    patient = serializers.SerializerMethodField(
        help_text="Real name only for a public profile, else the pseudonym."
    )
    psychologist = serializers.SerializerMethodField()
    has_proof = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            *_PaymentBase._FIELDS,
            "discount_pkr",
            "patient_user_id",
            "patient",
            "psychologist",
            "has_proof",
            "proof_uploaded_at",
            "received_amount_pkr",
        ]
        read_only_fields = fields

    @extend_schema_field(_IDENTITY_SCHEMA)
    def get_patient(self, obj):
        return list_display_identity(patient_profile=obj.patient)

    def get_has_proof(self, obj) -> bool:
        return bool(obj.proof_key)

    @extend_schema_field(_PERSON_SCHEMA)
    def get_psychologist(self, obj):
        return {"id": obj.psychologist_id, "full_name": obj.psychologist.user.full_name}


class UnpaidSessionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    starts_at = serializers.DateTimeField()
    fee_pkr = serializers.IntegerField()


class PatientSummarySerializer(serializers.Serializer):
    sessions_completed = serializers.IntegerField()
    total_paid_pkr = serializers.IntegerField()
    total_refunded_pkr = serializers.IntegerField()
    unpaid_sessions = UnpaidSessionSerializer(many=True)


class EarningsTotalsSerializer(serializers.Serializer):
    total_earned_pkr = serializers.IntegerField()
    total_refunded_pkr = serializers.IntegerField()
    sessions_completed = serializers.IntegerField()
    unpaid_sessions = serializers.IntegerField()


class AdminTotalsSerializer(serializers.Serializer):
    total_received_pkr = serializers.IntegerField()
    total_refunded_pkr = serializers.IntegerField()
    refunds_needing_attention = serializers.IntegerField()
    awaiting_confirmation = serializers.IntegerField()


class AdminPaymentQuerySerializer(RejectUnknownQueryKeysMixin, serializers.Serializer):
    status = serializers.ChoiceField(choices=ADMIN_LIST_CHOICES, required=False)


class RefundSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    reason = serializers.ChoiceField(
        choices=[(r.value, r.label) for r in ADMIN_REFUND_REASONS]
    )


class MethodDetailSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display")
    qr_url = serializers.SerializerMethodField(
        help_text="A link that works for 5 minutes, or null."
    )

    class Meta:
        model = PaymentMethodDetail
        fields = [
            "id",
            "kind",
            "kind_label",
            "account_title",
            "account_number",
            "qr_url",
            "is_demo",
        ]
        read_only_fields = fields

    def get_qr_url(self, obj) -> str | None:
        return storage.url_or_none(obj.qr_key)


class InstructionsSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()
    methods = MethodDetailSerializer(many=True)


class ManualPaymentSerializer(serializers.Serializer):
    payment_id = serializers.IntegerField()
    reference_code = serializers.CharField(
        help_text="Put this in the payment's note or reference. It becomes the invoice number."
    )
    amount_pkr = serializers.IntegerField(help_text="What to pay, after any discount.")
    discount_pkr = serializers.IntegerField()
    status = serializers.ChoiceField(choices=PaymentStatus.choices)
    rejection_reason = serializers.ChoiceField(
        choices=RejectionReason.choices, allow_blank=True
    )
    methods = MethodDetailSerializer(many=True)


class ProofUploadSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    """multipart/form-data with one `proof` image, checked by content."""

    proof = serializers.FileField(
        error_messages={
            "required": "Choose a screenshot to upload.",
            "null": "Choose a screenshot to upload.",
            "invalid": "Choose a screenshot to upload.",
            "empty": "Screenshot is empty.",
        }
    )

    def validate_proof(self, value):
        from django.core.exceptions import ValidationError as DjangoValidationError

        try:
            return check_upload(
                value,
                label="Screenshot",
                allowed=PHOTO_KINDS,
                max_mb=PROOF_MAX_MB,
                max_image_side=PROOF_MAX_SIDE,
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc


class ProofLinkSerializer(serializers.Serializer):
    url = serializers.URLField(help_text="Works for 5 minutes.")


class ConfirmSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    received_amount_pkr = whole_number_field("Amount received", 1, 1000000)


class PaymentRejectSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    reason = serializers.ChoiceField(choices=RejectionReason.choices)
