"""Write-path business logic for payments (6.11; docs/decisions.md).

Two ways to pay, both off by default:
- Stripe's hosted page (test mode only), below.
- Manual (2026-12-06): the patient pays outside the app, uploads a screenshot and
  an admin confirms or rejects it. The screenshot is deleted once the admin has
  decided. Refunds of manual payments are sent by the admin outside the app and
  marked here.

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

from integrations.storage_client import client as storage

from apps.appointments.models import CancelledBy, Session, SessionStatus
from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.notifications.models import NotificationType
from apps.notifications.services import notify, notify_admins
from apps.rewards import services as rewards
from apps.payments.models import (
    ADMIN_REFUND_REASONS,
    CHARGED_STATUSES,
    Payment,
    PaymentMethod,
    PaymentMethodDetail,
    PaymentStatus,
    RefundReason,
    RejectionReason,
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
NOT_CONFIRMABLE = "This payment isn't waiting for confirmation."
WRONG_AMOUNT = "The amount received must match the session fee."
ALREADY_OPEN = "A card payment is already open for this session."
PROOF_NOT_ALLOWED = "You can't upload a screenshot for this payment now."
NO_PROOF = "There is no screenshot to open."
OPEN_STATUSES = (PaymentStatus.PENDING, PaymentStatus.AWAITING_CONFIRMATION)

PAID_EVENTS = (
    "checkout.session.completed",
    "checkout.session.async_payment_succeeded",
)
EXPIRED_EVENT = "checkout.session.expired"


class NotFound(Exception):
    pass


def stripe_enabled():
    return settings.PAYMENTS_ENABLED and stripe.has_test_key()


def manual_enabled():
    return (
        settings.MANUAL_PAYMENTS_ENABLED
        and PaymentMethodDetail.objects.filter(is_active=True).exists()
    )


def payments_enabled():
    """A confirmed session needs payment while any way of paying is on."""
    return stripe_enabled() or manual_enabled()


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


def _new_payment(session, *, voucher_id, **extra):
    """A payment for the session fee, less the reward voucher if one is used
    (6.13: the discount is the platform's cost; `session.fee_pkr` is unchanged)."""
    voucher, discount = None, 0
    if voucher_id:
        voucher, discount = rewards.apply_voucher(
            patient_profile=session.patient,
            voucher_id=voucher_id,
            fee_pkr=session.fee_pkr,
        )
    return Payment.objects.create(
        session=session,
        patient=session.patient,
        psychologist_id=session.psychologist_id,
        amount_pkr=session.fee_pkr - discount,
        discount_pkr=discount,
        voucher=voucher,
        **extra,
    )


def start_checkout(*, patient_user, session_id, return_url, voucher_id=None, ip=None):
    """The Stripe page for one session. Asking again returns the open page."""
    if not stripe_enabled():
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
            open_payment = existing.filter(status__in=OPEN_STATUSES).first()
            if open_payment is not None:
                if open_payment.method != PaymentMethod.STRIPE:
                    raise _error(ALREADY_OPEN)
                return open_payment
            payment = _new_payment(session, voucher_id=voucher_id)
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
            _refund_mismatch(payment, checkout)
            return
        payment.payment_intent_id = checkout.get("payment_intent") or ""
        _settle(payment, session)


def _refund_mismatch(payment, checkout):
    """Stripe took a different amount or currency than we asked for: send it all
    back and tell the admins. The event is already recorded, so without this the
    money would just sit there. Needs the locked payment."""
    payment.payment_intent_id = checkout.get("payment_intent") or ""
    payment.paid_at = timezone.now()
    payment.status = PaymentStatus.REFUND_PENDING
    payment.refund_reason = RefundReason.PAYMENT_ERROR
    payment.save()
    _audit(None, AuditAction.UPDATE, payment)
    _send_refund_after_commit(payment)
    notify_admins(type=NotificationType.PAYMENT_NEEDS_ATTENTION, target_id=payment.pk)


def _settle(payment, session, *, actor=None, ip=None, now=None):
    """The money arrived (locked payment and session). A closed session or a
    second payment is sent back instead of kept."""
    unwanted = session.status == SessionStatus.CANCELLED or (
        session.payments.exclude(pk=payment.pk)
        .filter(
            status__in=(
                PaymentStatus.PENDING,
                PaymentStatus.AWAITING_CONFIRMATION,
                *CHARGED_STATUSES,
            )
        )
        .exists()
    )
    now = now or timezone.now()
    payment.paid_at = now
    if not payment.invoice_number:
        payment.invoice_number = f"MC-{now.year}-{payment.pk:06d}"
    payment.status = PaymentStatus.REFUND_PENDING if unwanted else PaymentStatus.PAID
    if unwanted:
        payment.refund_reason = RefundReason.SESSION_UNAVAILABLE
    payment.save()
    _audit(actor, AuditAction.UPDATE, payment, ip)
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
        if payment.method == PaymentMethod.MANUAL:
            return  # the admin sends the money back and marks it (admin_refund)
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
        if payment.status == PaymentStatus.PENDING and (
            payment.method == PaymentMethod.MANUAL
        ):
            # Nothing was uploaded yet. A screenshot already waiting for an admin
            # stays: if the money did arrive, confirming it refunds it.
            payment.status = PaymentStatus.EXPIRED
            payment.save(update_fields=["status", "updated_at"])
        elif payment.status == PaymentStatus.PENDING:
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
        if payment.method == PaymentMethod.MANUAL:
            # The admin has sent the money back outside the app.
            if payment.status == PaymentStatus.PAID:
                payment.refund_reason = reason
            payment.status = PaymentStatus.REFUNDED
            payment.refunded_at = timezone.now()
            payment.save(
                update_fields=["status", "refund_reason", "refunded_at", "updated_at"]
            )
            notify(
                recipients=[payment.patient.user_id],
                type=NotificationType.PAYMENT_REFUNDED,
                target_id=payment.session_id,
            )
        else:
            _mark_refund(payment, reason)
    payment.refresh_from_db()
    return payment


# --- manual payments (2026-12-06) ----------------------------------------------


def _payable(session):
    return (
        session.payment_required
        and session.status == SessionStatus.CONFIRMED
        and session.ends_at > timezone.now()
    )


def start_manual(*, patient_user, session_id, voucher_id=None, ip=None):
    """The patient's open manual payment for one session (created if needed); its
    invoice number is the reference code they put on their transfer."""
    if not manual_enabled():
        raise _error(NOT_AVAILABLE)
    with transaction.atomic():
        session = _own_session(patient_user, session_id)
        existing = session.payments.exclude(status=PaymentStatus.EXPIRED)
        if existing.filter(status__in=CHARGED_STATUSES).exists():
            raise _error(ALREADY_PAID)
        if not _payable(session):
            raise _error(NOT_PAYABLE)
        open_payment = existing.filter(status__in=OPEN_STATUSES).first()
        if open_payment is not None:
            if open_payment.method != PaymentMethod.MANUAL:
                raise _error(ALREADY_OPEN)
            return open_payment
        payment = _new_payment(
            session, voucher_id=voucher_id, method=PaymentMethod.MANUAL
        )
        payment.invoice_number = f"MC-{timezone.now().year}-{payment.pk:06d}"
        payment.save(update_fields=["invoice_number", "updated_at"])
        _audit(patient_user, AuditAction.CREATE, payment, ip)
    return payment


def upload_proof(*, patient_user, payment_id, checked, ip=None):
    """Store the screenshot (already checked by content) and ask for confirmation.
    A second upload replaces the first."""
    new_key = None
    try:
        with transaction.atomic():
            found = Payment.objects.filter(
                pk=payment_id, patient__user=patient_user
            ).first()
            if found is None:
                raise NotFound()
            session = Session.objects.select_for_update().get(pk=found.session_id)
            payment = _locked_payment(pk=found.pk)
            if (
                payment.method != PaymentMethod.MANUAL
                or payment.status not in OPEN_STATUSES
                or not _payable(session)
            ):
                raise _error(PROOF_NOT_ALLOWED)
            new_key = storage.replace_file(
                old_key=payment.proof_key,
                checked=checked,
                folder=f"payment-proofs/{payment.pk}",
            )
            payment.proof_key = new_key
            payment.proof_uploaded_at = timezone.now()
            payment.rejection_reason = ""
            payment.status = PaymentStatus.AWAITING_CONFIRMATION
            payment.save(
                update_fields=[
                    "proof_key",
                    "proof_uploaded_at",
                    "rejection_reason",
                    "status",
                    "updated_at",
                ]
            )
            _audit(patient_user, AuditAction.UPDATE, payment, ip)
            notify_admins(
                type=NotificationType.PAYMENT_PROOF_RECEIVED, target_id=payment.pk
            )
    except Exception:
        if new_key:
            storage.delete_file(new_key)
        raise
    return payment


def _drop_proof(payment):
    """Forget the screenshot once an admin has decided (file removed after commit)."""
    old_key, payment.proof_key = payment.proof_key, ""
    if old_key:
        transaction.on_commit(lambda: storage.delete_file(old_key), robust=True)


def _waiting_manual(payment_id):
    """Lock session then payment (the usual order); None if not waiting."""
    found = Payment.objects.filter(pk=payment_id).first()
    if found is None:
        raise NotFound()
    session = Session.objects.select_for_update().get(pk=found.session_id)
    payment = _locked_payment(pk=found.pk)
    if (
        payment.method != PaymentMethod.MANUAL
        or payment.status != PaymentStatus.AWAITING_CONFIRMATION
    ):
        raise _error(NOT_CONFIRMABLE)
    return payment, session


def admin_proof_url(*, admin, payment_id, ip=None):
    """A 5-minute link to the screenshot. Every call is audited first (fail closed)."""
    with transaction.atomic():
        payment = _locked_payment(pk=payment_id)
        if payment is None:
            raise NotFound()
        if payment.method != PaymentMethod.MANUAL or not payment.proof_key:
            raise _error(NO_PROOF)
        _audit(admin, AuditAction.DOWNLOAD, payment, ip)
        return storage.signed_url(payment.proof_key)


def admin_confirm(*, admin, payment_id, received_amount_pkr, ip=None):
    with transaction.atomic():
        payment, session = _waiting_manual(payment_id)
        if received_amount_pkr != payment.amount_pkr:
            raise DomainValidationError(
                {"received_amount_pkr": [WRONG_AMOUNT]}, code="wrong_amount"
            )
        payment.received_amount_pkr = received_amount_pkr
        payment.decided_at = timezone.now()
        _drop_proof(payment)
        _settle(payment, session, actor=admin, ip=ip)
    payment.refresh_from_db()
    return payment


def admin_reject(*, admin, payment_id, reason, ip=None):
    if reason not in RejectionReason.values:
        raise DomainValidationError({"reason": ["Choose a valid option."]})
    with transaction.atomic():
        payment, _session = _waiting_manual(payment_id)
        payment.status = PaymentStatus.PENDING
        payment.rejection_reason = reason
        payment.decided_at = timezone.now()
        payment.proof_uploaded_at = None
        _drop_proof(payment)
        payment.save()
        _audit(admin, AuditAction.UPDATE, payment, ip)
        notify(
            recipients=[payment.patient.user_id],
            type=NotificationType.PAYMENT_REJECTED,
            target_id=payment.pk,
        )
    payment.refresh_from_db()
    return payment
