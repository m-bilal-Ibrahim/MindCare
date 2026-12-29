"""Database models for the payments app (6.11).

One `Payment` per attempt to pay a session, either through Stripe's hosted page
(test mode only) or manually: the patient pays outside the app, uploads a
screenshot and an admin confirms it (docs/decisions.md, 2026-12-06). No card
data is stored or ever seen. No free text, so nothing to encrypt. Rows `PROTECT`
their session and profiles: they are financial records.
"""

from django.db import models
from django.db.models import Q

from core.fields import IdentifierField, OrganisationNameField
from core.models import ValidatedModelMixin


class PaymentStatus(models.TextChoices):
    PENDING = "pending", "Waiting for payment"
    AWAITING_CONFIRMATION = "awaiting_confirmation", "Waiting for confirmation"
    PAID = "paid", "Paid"
    EXPIRED = "expired", "Not paid (page expired)"
    REFUND_PENDING = "refund_pending", "Refund in progress"
    REFUNDED = "refunded", "Refunded"
    REFUND_FAILED = "refund_failed", "Refund failed"


# Money was received at some point: these appear in histories.
CHARGED_STATUSES = (
    PaymentStatus.PAID,
    PaymentStatus.REFUND_PENDING,
    PaymentStatus.REFUNDED,
    PaymentStatus.REFUND_FAILED,
)
# Money received and not (yet) returned: these count in totals.
HELD_STATUSES = (
    PaymentStatus.PAID,
    PaymentStatus.REFUND_PENDING,
    PaymentStatus.REFUND_FAILED,
)


class PaymentMethod(models.TextChoices):
    STRIPE = "stripe", "Stripe (test mode)"
    MANUAL = "manual", "Manual (screenshot, confirmed by an admin)"


class RejectionReason(models.TextChoices):
    AMOUNT_NOT_RECEIVED = "amount_not_received", "Amount not received"
    WRONG_AMOUNT = "wrong_amount", "Wrong amount"
    UNREADABLE_PROOF = "unreadable_proof", "Screenshot unreadable"
    WRONG_REFERENCE = "wrong_reference", "Wrong reference code"
    OTHER = "other", "Other"


class RefundReason(models.TextChoices):
    PSYCHOLOGIST_CANCELLED = "psychologist_cancelled", "Psychologist cancelled"
    PATIENT_CANCELLED = "patient_cancelled", "Patient cancelled in time"
    CARE_ENDED = "care_ended", "Care ended"
    SESSION_UNAVAILABLE = "session_unavailable", "Paid after the session closed"
    SERVICE_NOT_PROVIDED = "service_not_provided", "Session didn't happen"
    PAYMENT_ERROR = "payment_error", "Paid in error"
    COMPLAINT_UPHELD = "complaint_upheld", "Complaint upheld"
    OTHER = "other", "Other"


ADMIN_REFUND_REASONS = (
    RefundReason.SERVICE_NOT_PROVIDED,
    RefundReason.PAYMENT_ERROR,
    RefundReason.COMPLAINT_UPHELD,
    RefundReason.OTHER,
)


class Payment(models.Model):
    session = models.ForeignKey(
        "appointments.Session", on_delete=models.PROTECT, related_name="payments"
    )
    patient = models.ForeignKey(
        "patients.PatientProfile", on_delete=models.PROTECT, related_name="payments"
    )
    psychologist = models.ForeignKey(
        "psychologists.PsychologistProfile",
        on_delete=models.PROTECT,
        related_name="payments",
    )
    # What the patient pays: the session fee minus `discount_pkr` (6.13 voucher).
    amount_pkr = models.PositiveIntegerField()
    discount_pkr = models.PositiveIntegerField(default=0)
    voucher = models.ForeignKey(
        "rewards.RewardVoucher",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="payments",
    )
    status = models.CharField(
        max_length=24, choices=PaymentStatus.choices, default=PaymentStatus.PENDING
    )
    method = models.CharField(
        max_length=10, choices=PaymentMethod.choices, default=PaymentMethod.STRIPE
    )
    # Manual payments: the screenshot sits in private storage only until an admin
    # decides (or it is replaced or the payment expires), then it is deleted.
    proof_key = models.CharField(max_length=255, blank=True)
    proof_uploaded_at = models.DateTimeField(null=True, blank=True)
    received_amount_pkr = models.PositiveIntegerField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.CharField(
        max_length=30, choices=RejectionReason.choices, blank=True
    )
    checkout_session_id = models.CharField(max_length=255, blank=True)
    checkout_url = models.TextField(blank=True)
    payment_intent_id = models.CharField(max_length=255, blank=True)
    refund_id = models.CharField(max_length=255, blank=True)
    # Set when paid; the same number is the receipt.
    invoice_number = models.CharField(max_length=20, unique=True, null=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    refunded_at = models.DateTimeField(null=True, blank=True)
    refund_reason = models.CharField(
        max_length=30, choices=RefundReason.choices, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["session"],
                condition=Q(status__in=["pending", "awaiting_confirmation", "paid"]),
                name="payments_one_active_per_session",
            ),
            models.UniqueConstraint(
                fields=["checkout_session_id"],
                condition=~Q(checkout_session_id=""),
                name="payments_unique_checkout",
            ),
        ]

    def __str__(self):
        return f"Payment #{self.pk} ({self.status})"


class StripeEvent(models.Model):
    """Webhook events already handled, so a repeat does nothing."""

    event_id = models.CharField(max_length=255, unique=True)
    event_type = models.CharField(max_length=80)
    received_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.event_id


class PaymentMethodDetail(ValidatedModelMixin, models.Model):
    """Where to send a manual payment (JazzCash, Raast, bank). Edited by admins in
    Django admin only. `is_demo` rows are shown with a "no real money" flag."""

    class Kind(models.TextChoices):
        JAZZCASH = "jazzcash", "JazzCash"
        EASYPAISA = "easypaisa", "Easypaisa"
        NAYAPAY = "nayapay", "NayaPay"
        RAAST = "raast", "Raast"
        BANK = "bank_transfer", "Bank transfer"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    account_title = OrganisationNameField(label="Account title")
    account_number = IdentifierField(label="Account number")
    qr_key = models.CharField(max_length=255, blank=True)
    is_demo = models.BooleanField(
        default=False, help_text="Fake details: the apps show 'Demo, no real money'."
    )
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"{self.get_kind_display()} ({self.account_title})"
