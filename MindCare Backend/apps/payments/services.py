"""Write-path business logic for payments (6.11; docs/decisions.md).

- A patient pays a confirmed session on Stripe's hosted page (test mode only).
  A payment counts only when Stripe says so: a signed webhook, or the server
  asking Stripe. Returning to the success page proves nothing.
- A cancelled session is refunded in full unless the patient cancelled late.
  The refund is marked in the cancel's transaction and sent after commit, so
  Stripe being down never blocks a cancellation; a failure reads as
  `refund_failed` and an admin retries it.
- Lock order: session first, then payment.
- Every write is audited in its own transaction (fail closed).
"""

import logging

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.appointments.models import CancelledBy, Session, SessionStatus
from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.payments.models import (
    ADMIN_REFUND_REASONS,
    CHARGED_STATUSES,
    Payment,
    PaymentStatus,
    RefundReason,
    StripeEvent,
)
from core.exceptions import DomainValidationError
from integrations.stripe_client import client as stripe

logger = logging.getLogger(__name__)

NOT_AVAILABLE = "Online payment isn't available right now."
NOT_PAYABLE = "This session doesn't need a payment now."
ALREADY_PAID = "This session has already been paid."
PROVIDER_DOWN = "The payment page couldn't be opened. Try again in a few minutes."
AMOUNT_REFUSED = "This amount can't be paid online."
NOT_REFUNDABLE = "This payment can't be refunded."

PAID_EVENTS = (
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
)
EXPIRED_EVENT = "checkout.session.expired"


class NotFound(Exception):
    pass


def payments_enabled():
    return settings.PAYMENTS_ENABLED and stripe.has_test_key()


def _audit(actor, action, payment, ip=None):
    record_access(
        actor=actor,
        action=action,
        resource_type=AuditResource.PAYMENT,
        resource_id=payment.pk,
        patient_user_id=payment.patient.user_id,
        ip=ip,
    )


def _error(message):
    return DomainValidationError({"payment": [message]})


def _own_session(patient_user, session_id):
    session = (
        Session.objects.select_for_update(of=("self",))
        .select_related("patient")
        .filter(pk=session_id, patient__user=patient_user)
        .first()
    )
    if session is None:
        raise NotFound()
    return session


def _locked_payment(**filters):
    return (
        Payment.objects.select_for_update(of=("self",))
        .select_related("patient", "psychologist", "session")
        .filter(**filters)
        .first()
    )


# --- paying -------------------------------------------------------------------


def start_checkout(*, patient_user, session_id, return_url, ip=None):
    """The Stripe page for one session. Asking again returns the open page."""
    if not payments_enabled():
        raise _error(NOT_AVAILABLE)
    # An earlier page may have been paid or have expired since.
    _sync_pending(patient_user, session_id)
    try:
        with transaction.atomic():
            session = _own_session(patient_user, session_id)
            existing = session.payments.exclude(status=PaymentStatus.EXPIRED)
            if existing.filter(status__in=CHARGED_STATUSES).exists():
                raise _error(ALREADY_PAID)
            if not (
                session.payment_required
                and session.status == SessionStatus.CONFIRMED
                and session.ends_at > timezone.now()
            ):
                raise _error(NOT_PAYABLE)
            pending = existing.filter(status=PaymentStatus.PENDING).first()
            if pending is not None:
                return pending
            payment = Payment.objects.create(
                session=session,
                patient=session.patient,
                psychologist_id=session.psychologist_id,
                amount_pkr=session.fee_pkr,
            )
            checkout = stripe.create_checkout_session(
                amount_pkr=payment.amount_pkr,
                payment_id=payment.pk,
                session_id=session.pk,
                success_url=return_url,
                cancel_url=return_url,
            )
            payment.checkout_session_id = checkout["id"]
            payment.checkout_url = checkout["url"]
            payment.save(
                update_fields=["checkout_session_id", "checkout_url", "updated_at"]
            )
            _audit(patient_user, AuditAction.CREATE, payment, ip)
    except stripe.StripeError as exc:
        logger.warning("stripe checkout failed: %s %s", exc.reason, exc.code)
        message = AMOUNT_REFUSED if exc.code == "amount_too_small" else PROVIDER_DOWN
        raise _error(message) from None
    return payment


def _sync_pending(patient_user, session_id):
    """Ask Stripe about this session's open page, if any. Raises NotFound."""
    pending = (
        Payment.objects.filter(
            session_id=session_id,
            patient__user=patient_user,
            status=PaymentStatus.PENDING,
        )
        .exclude(checkout_session_id="")
        .first()
    )
    if pending is None:
        if not Session.objects.filter(
            pk=session_id, patient__user=patient_user
        ).exists():
            raise NotFound()
        return
    try:
        checkout = stripe.retrieve_checkout_session(pending.checkout_session_id)
    except stripe.StripeError as exc:
        logger.warning("stripe lookup failed: %s %s", exc.reason, exc.code)
        return
    if checkout.get("status") == "expired":
        _apply_expired(checkout)
    else:
        _apply_paid(checkout)


def refresh_payment(*, patient_user, session_id):
    """For the screen shown after the Stripe page (and where no webhook can
    reach the server, e.g. on a developer machine)."""
    _sync_pending(patient_user, session_id)
    return Session.objects.prefetch_related("payments").get(pk=session_id)


def _apply_paid(checkout):
    if checkout.get("payment_status") != "paid":
        return
    with transaction.atomic():
        found = Payment.objects.filter(checkout_session_id=checkout.get("id")).first()
        if found is None:
            return
        session = Session.objects.select_for_update().get(pk=found.session_id)
        payment = _locked_payment(pk=found.pk)
        if payment.status not in (PaymentStatus.PENDING, PaymentStatus.EXPIRED):
            return
        if (
            checkout.get("amount_total") != stripe.minor_units(payment.amount_pkr)
            or checkout.get("currency") != stripe.CURRENCY
        ):
            logger.error("stripe amount mismatch for payment %s", payment.pk)
            return
        # Money for a session that closed, or a second payment: send it back.
        unwanted = session.status == SessionStatus.CANCELLED or (
            session.payments.exclude(pk=payment.pk)
            .filter(status__in=(PaymentStatus.PENDING, *CHARGED_STATUSES))
            .exists()
        )
        now = timezone.now()
        payment.payment_intent_id = checkout.get("payment_intent") or ""
        payment.paid_at = now
        payment.invoice_number = f"MC-{now.year}-{payment.pk:06d}"
        payment.status = (
            PaymentStatus.REFUND_PENDING if unwanted else PaymentStatus.PAID
        )
        if unwanted:
            payment.refund_reason = RefundReason.SESSION_UNAVAILABLE
        payment.save()
        _audit(None, AuditAction.UPDATE, payment)
        if unwanted:
            _send_refund_after_commit(payment)
        else:
            notify(
                recipients=[payment.patient.user_id, payment.psychologist.user_id],
                type=NotificationType.PAYMENT_RECEIVED,
                target_id=session.pk,
            )


def _apply_expired(checkout):
    with transaction.atomic():
        payment = _locked_payment(checkout_session_id=checkout.get("id") or None)
        if payment is None or payment.status != PaymentStatus.PENDING:
            return
        payment.status = PaymentStatus.EXPIRED
        payment.save(update_fields=["status", "updated_at"])


def handle_webhook(*, payload, signature):
    """Raises StripeError for anything Stripe didn't sign. A failure while
    applying rolls the event record back, so Stripe's retry is handled."""
    event = stripe.verify_webhook(payload, signature)
    apply = {EXPIRED_EVENT: _apply_expired, **dict.fromkeys(PAID_EVENTS, _apply_paid)}
    handler = apply.get(event["type"])
    if handler is None:
        return
    with transaction.atomic():
        try:
            with transaction.atomic():
                StripeEvent.objects.create(
                    event_id=event["id"], event_type=event["type"]
                )
        except IntegrityError:
            return
        handler(event["data"]["object"])


# --- refunds ------------------------------------------------------------------


def _send_refund_after_commit(payment):
    payment_id = payment.pk
    transaction.on_commit(lambda: send_refund(payment_id=payment_id), robust=True)


def _mark_refund(payment, reason):
    payment.status = PaymentStatus.REFUND_PENDING
    payment.refund_reason = reason
    payment.save(update_fields=["status", "refund_reason", "updated_at"])
    _send_refund_after_commit(payment)


def send_refund(*, payment_id):
    with transaction.atomic():
        payment = _locked_payment(pk=payment_id)
        if payment is None or payment.status != PaymentStatus.REFUND_PENDING:
            return
        refund_id, done = "", False
        try:
            refund = stripe.create_refund(payment.payment_intent_id)
            refund_id = refund.get("id", "")
            done = refund.get("status") not in ("failed", "canceled")
        except stripe.StripeError as exc:
            done = exc.code == "charge_already_refunded"
            if not done:
                logger.warning("stripe refund failed: %s %s", exc.reason, exc.code)
        payment.refund_id = refund_id
        payment.status = PaymentStatus.REFUNDED if done else PaymentStatus.REFUND_FAILED
        payment.refunded_at = timezone.now() if done else None
        payment.save(update_fields=["refund_id", "status", "refunded_at", "updated_at"])
        _audit(None, AuditAction.UPDATE, payment)
        if done:
            notify(
                recipients=[payment.patient.user_id],
                type=NotificationType.PAYMENT_REFUNDED,
                target_id=payment.session_id,
            )


def _expire_page_after_commit(checkout_id):
    def expire():
        try:
            stripe.expire_checkout_session(checkout_id)
        except stripe.StripeError as exc:
            # Paying it anyway is refunded when Stripe tells us.
            logger.warning("stripe expire failed: %s %s", exc.reason, exc.code)

    transaction.on_commit(expire, robust=True)


def on_session_cancelled(*, session):
    """Called by appointments inside the cancel transaction (session locked)."""
    for payment in session.payments.select_for_update().filter(
        status__in=(PaymentStatus.PENDING, PaymentStatus.PAID)
    ):
        if payment.status == PaymentStatus.PENDING:
            # Stays pending until Stripe answers: if it was paid in the
            # meantime, the paid event finds the session cancelled and refunds.
            if payment.checkout_session_id:
                _expire_page_after_commit(payment.checkout_session_id)
        elif not session.is_late_cancellation:
            _mark_refund(
                payment,
                {
                    CancelledBy.PATIENT: RefundReason.PATIENT_CANCELLED,
                    CancelledBy.PSYCHOLOGIST: RefundReason.PSYCHOLOGIST_CANCELLED,
                }.get(session.cancelled_by, RefundReason.CARE_ENDED),
            )


def admin_refund(*, admin, payment_id, reason, ip=None):
    """Refund in full, or retry a refund that failed."""
    if reason not in ADMIN_REFUND_REASONS:
        raise DomainValidationError({"reason": ["Choose a valid option."]})
    with transaction.atomic():
        payment = _locked_payment(pk=payment_id)
        if payment is None:
            raise NotFound()
        if payment.status not in (
            PaymentStatus.PAID,
            PaymentStatus.REFUND_PENDING,
            PaymentStatus.REFUND_FAILED,
        ):
            raise _error(NOT_REFUNDABLE)
        _audit(admin, AuditAction.UPDATE, payment, ip)
        _mark_refund(payment, reason)
    payment.refresh_from_db()
    return payment
