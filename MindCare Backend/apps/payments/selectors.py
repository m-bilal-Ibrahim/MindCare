"""Read-path query logic for payments (6.11).

Every patient and psychologist query starts from their own profile. "Total
paid" is money received and not yet returned.
"""

from django.db.models import F, Q, Sum
from django.utils import timezone

from apps.appointments.models import Session, SessionStatus
from apps.payments.models import (
    CHARGED_STATUSES,
    HELD_STATUSES,
    Payment,
    PaymentMethod,
    PaymentMethodDetail,
    PaymentStatus,
)


class SessionPaymentStatus:
    NOT_REQUIRED = "not_required"
    UNPAID = "unpaid"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    PAID = "paid"
    REFUND_PENDING = "refund_pending"
    REFUNDED = "refunded"

    CHOICES = [
        (NOT_REQUIRED, "No online payment needed"),
        (UNPAID, "Not paid"),
        (AWAITING_CONFIRMATION, "Waiting for confirmation"),
        (PAID, "Paid"),
        (REFUND_PENDING, "Refund in progress"),
        (REFUNDED, "Refunded"),
    ]


def session_payment_status(session):
    """Reads `session.payments.all()`: prefetch it for lists."""
    statuses = {p.status for p in session.payments.all()}
    if PaymentStatus.PAID in statuses:
        return SessionPaymentStatus.PAID
    if PaymentStatus.AWAITING_CONFIRMATION in statuses:
        return SessionPaymentStatus.AWAITING_CONFIRMATION
    if statuses & {PaymentStatus.REFUND_PENDING, PaymentStatus.REFUND_FAILED}:
        return SessionPaymentStatus.REFUND_PENDING
    if PaymentStatus.REFUNDED in statuses:
        return SessionPaymentStatus.REFUNDED
    if session.payment_required and session.effective_status != SessionStatus.CANCELLED:
        return SessionPaymentStatus.UNPAID
    return SessionPaymentStatus.NOT_REQUIRED


def _related(qs):
    return qs.select_related("session", "patient__user", "psychologist__user")


def _total(qs, statuses, *, full_fee=False):
    """Money in `statuses`. `full_fee` adds back the patient's reward discount:
    psychologists are credited the whole session fee (6.13)."""
    amount = F("amount_pkr") + F("discount_pkr") if full_fee else F("amount_pkr")
    return qs.filter(status__in=statuses).aggregate(t=Sum(amount))["t"] or 0


def _charged(qs):
    return _related(qs.filter(status__in=CHARGED_STATUSES)).order_by("-paid_at", "-id")


def _awaiting_payment(**owner):
    return (
        Session.objects.filter(
            status=SessionStatus.CONFIRMED,
            payment_required=True,
            ends_at__gt=timezone.now(),
            **owner,
        )
        .exclude(payments__status__in=CHARGED_STATUSES)
        .order_by("starts_at", "id")
    )


def patient_payments(*, patient_profile):
    return _charged(Payment.objects.filter(patient=patient_profile))


def patient_payment(*, patient_profile, payment_id):
    """A charged payment, or the patient's open manual one (reference code,
    waiting status, why a screenshot was rejected)."""
    return (
        _related(Payment.objects.filter(patient=patient_profile, pk=payment_id))
        .filter(
            Q(status__in=CHARGED_STATUSES)
            | Q(
                method=PaymentMethod.MANUAL,
                status__in=[PaymentStatus.PENDING, PaymentStatus.AWAITING_CONFIRMATION],
            )
        )
        .first()
    )


def payment_methods():
    return PaymentMethodDetail.objects.filter(is_active=True)


def patient_summary(*, patient_profile):
    rows = Payment.objects.filter(patient=patient_profile)
    return {
        "sessions_completed": Session.objects.filter(
            patient=patient_profile, status=SessionStatus.COMPLETED
        ).count(),
        "total_paid_pkr": _total(rows, HELD_STATUSES),
        "total_refunded_pkr": _total(rows, [PaymentStatus.REFUNDED]),
        "unpaid_sessions": list(
            _awaiting_payment(patient=patient_profile).values(
                "id", "starts_at", "fee_pkr"
            )
        ),
    }


def psychologist_payments(*, psychologist_profile):
    return _charged(Payment.objects.filter(psychologist=psychologist_profile))


def psychologist_totals(*, psychologist_profile):
    rows = Payment.objects.filter(psychologist=psychologist_profile)
    return {
        # A refund in progress or failed is money on its way back, not earned.
        "total_earned_pkr": _total(rows, [PaymentStatus.PAID], full_fee=True),
        "total_refunded_pkr": _total(rows, [PaymentStatus.REFUNDED], full_fee=True),
        "sessions_completed": Session.objects.filter(
            psychologist=psychologist_profile, status=SessionStatus.COMPLETED
        ).count(),
        "unpaid_sessions": _awaiting_payment(psychologist=psychologist_profile).count(),
    }


def admin_payments(*, status=None):
    """Charged payments plus the ones waiting for an admin, those first."""
    qs = _related(
        Payment.objects.filter(
            status__in=[PaymentStatus.AWAITING_CONFIRMATION, *CHARGED_STATUSES]
        )
    ).order_by(F("paid_at").desc(nulls_first=True), "-id")
    return qs.filter(status=status) if status else qs


def admin_totals():
    rows = Payment.objects.all()
    return {
        "total_received_pkr": _total(rows, HELD_STATUSES),
        "total_refunded_pkr": _total(rows, [PaymentStatus.REFUNDED]),
        "refunds_needing_attention": rows.filter(
            status__in=[PaymentStatus.REFUND_FAILED, PaymentStatus.REFUND_PENDING]
        ).count(),
        "awaiting_confirmation": rows.filter(
            status=PaymentStatus.AWAITING_CONFIRMATION
        ).count(),
    }
