"""DRF serializers for the payments API (6.11)."""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.patients.selectors import get_patient_display_identity
from apps.payments.models import (
    ADMIN_REFUND_REASONS,
    CHARGED_STATUSES,
    Payment,
    PaymentStatus,
)
from apps.payments.selectors import SessionPaymentStatus
from core.serializers import RejectUnknownFieldsMixin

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


class CheckoutSerializer(serializers.Serializer):
    payment_id = serializers.IntegerField()
    checkout_url = serializers.URLField(help_text="Open this in a browser to pay.")
    amount_pkr = serializers.IntegerField()


class SessionPaymentSerializer(serializers.Serializer):
    session_id = serializers.IntegerField()
    payment_status = serializers.ChoiceField(choices=SessionPaymentStatus.CHOICES)


class _PaymentBase(serializers.ModelSerializer):
    """The invoice, which is also the receipt once paid."""

    currency = serializers.SerializerMethodField()
    status = serializers.ChoiceField(choices=PaymentStatus.choices, read_only=True)
    session = serializers.SerializerMethodField()

    _FIELDS = [
        "id",
        "invoice_number",
        "status",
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
        fields = [*_PaymentBase._FIELDS, "psychologist", "patient_name"]
        read_only_fields = fields

    @extend_schema_field(_PERSON_SCHEMA)
    def get_psychologist(self, obj):
        return {"id": obj.psychologist_id, "full_name": obj.psychologist.user.full_name}


class PsychologistPaymentSerializer(_PaymentBase):
    patient = serializers.SerializerMethodField(
        help_text="Real name while the patient is yours, else the pseudonym."
    )

    class Meta:
        model = Payment
        fields = [*_PaymentBase._FIELDS, "patient"]
        read_only_fields = fields

    @extend_schema_field(_IDENTITY_SCHEMA)
    def get_patient(self, obj):
        return get_patient_display_identity(
            patient_profile=obj.patient, viewer=self.context["request"].user
        )


class AdminPaymentSerializer(_PaymentBase):
    patient_user_id = serializers.IntegerField(source="patient.user_id")
    psychologist = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [*_PaymentBase._FIELDS, "patient_user_id", "psychologist"]
        read_only_fields = fields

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


class AdminPaymentQuerySerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=CHARGED_CHOICES, required=False)


class RefundSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    reason = serializers.ChoiceField(
        choices=[(r.value, r.label) for r in ADMIN_REFUND_REASONS]
    )
