"""Enquiries: a patient's first question to a psychologist with a public profile
(docs/decisions.md, "Public profiles and enquiries"). Reads and writes.

- Separate from care conversations and holds no clinical data. One per pair.
- The psychologist sees the patient's pseudonym only.
- The psychologist can reply, decline (30 days before the patient may ask again)
  or block for good. A patient is never told they were blocked.
- Limits: a few new enquiries a day, a few messages in a row without a reply, and
  a cap on the whole enquiry. The endpoints are throttled too.
- Bodies are encrypted, never logged or put in a notification; every write is
  audited. Admins have no way to read them.
"""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import ApprovalStatus, Role
from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.messaging.models import (
    ENQUIRIES_PER_DAY,
    ENQUIRY_DECLINE_COOLDOWN,
    ENQUIRY_MESSAGE_MAX,
    ENQUIRY_TOTAL_MAX,
    ENQUIRY_UNANSWERED_MAX,
    Enquiry,
    EnquiryMessage,
    EnquiryStatus,
)
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.patients.models import PatientProfile
from apps.psychologists.selectors import get_public_profile, visible_psychologists
from apps.relationships.models import CareRelationship, RelationshipStatus
from apps.relationships.services import request_psychologist
from core.exceptions import DomainValidationError
from core.validators import (
    MessageTextValidator,
    normalize_multiline_text,
    run_validator,
)

SAFETY_NOTICE = (
    "Enquiries are for questions about working together, not for emergencies or "
    "medical details. In an emergency, press the SOS button or call your local "
    "emergency number."
)
NOT_AVAILABLE = "This psychologist isn't available."
IN_CARE = "You're already in care with this psychologist. Use your conversation."
ALREADY_OPEN = "You already have an open enquiry with this psychologist."
TOO_SOON = "You can send this psychologist another enquiry on {date}."
DAILY_LIMIT = f"You can send at most {ENQUIRIES_PER_DAY} new enquiries a day."
WAIT_FOR_REPLY = "Wait for a reply before sending more."
FULL = "This enquiry has reached its limit."
CLOSED = "This enquiry is closed."


class NotFound(Exception):
    pass


def _refuse(message, field="non_field_errors"):
    raise DomainValidationError({field: [message]})


def _is_patient(user):
    return user.role == Role.PATIENT


def _in_care(patient_id, psychologist_id):
    return CareRelationship.objects.filter(
        patient_id=patient_id,
        psychologist_id=psychologist_id,
        status=RelationshipStatus.ACCEPTED,
    ).exists()


def _clean(body):
    body = normalize_multiline_text(body or "")
    run_validator(
        MessageTextValidator("Message", ENQUIRY_MESSAGE_MAX), body, field="body"
    )
    return body


def _audit(user, action, enquiry, ip):
    record_access(
        actor=user,
        action=action,
        resource_type=AuditResource.ENQUIRY,
        resource_id=enquiry.pk,
        patient_user_id=enquiry.patient.user_id,
        ip=ip,
    )


def _add(enquiry, user, body, ip):
    now = timezone.now()
    message = EnquiryMessage.objects.create(
        enquiry=enquiry, sender=user, body=body, created_at=now
    )
    enquiry.last_message_at = now
    enquiry.save(update_fields=["last_message_at"])
    _audit(user, AuditAction.CREATE, enquiry, ip)
    recipient = (
        enquiry.psychologist.user_id if _is_patient(user) else enquiry.patient.user_id
    )
    notify(
        recipients=[recipient],
        type=NotificationType.ENQUIRY_MESSAGE,
        target_id=enquiry.pk,
    )
    return message


# --- reads ---------------------------------------------------------------------


def enquiries_for(*, user):
    """The viewer's own. Callers have already limited psychologists to approved,
    active ones (the permission class)."""
    qs = Enquiry.objects.select_related("patient", "psychologist__user")
    if _is_patient(user):
        return qs.filter(patient__user=user)
    if user.role == Role.PSYCHOLOGIST and (
        user.is_active and user.approval_status == ApprovalStatus.APPROVED
    ):
        return qs.filter(psychologist__user=user, patient__user__is_active=True)
    return qs.none()


def get_enquiry(*, user, enquiry_id):
    enquiry = enquiries_for(user=user).filter(pk=enquiry_id).first()
    if enquiry is None:
        raise NotFound()
    return enquiry


def can_send(*, user, enquiry):
    if enquiry.status != EnquiryStatus.OPEN:
        return False
    if _in_care(enquiry.patient_id, enquiry.psychologist_id):
        return False
    if not _is_patient(user):
        return True
    return visible_psychologists().filter(pk=enquiry.psychologist_id).exists()


def card(*, user, enquiry, detail=False):
    if _is_patient(user):
        other = {
            "psychologist_id": enquiry.psychologist_id,
            "name": enquiry.psychologist.user.full_name,
        }
        # A block looks like a decline to the patient.
        state = (
            EnquiryStatus.DECLINED
            if enquiry.status == EnquiryStatus.BLOCKED
            else enquiry.status
        )
    else:
        other = {"psychologist_id": None, "name": enquiry.patient.pseudonym}
        state = enquiry.status
    data = {
        "id": enquiry.pk,
        "status": state,
        "other_party": other,
        "opened_at": enquiry.opened_at,
        "last_message_at": enquiry.last_message_at,
        "can_send": can_send(user=user, enquiry=enquiry),
    }
    if detail:
        messages = EnquiryMessage.objects.filter(enquiry=enquiry).order_by("id")
        data["messages"] = [
            {
                "id": m.pk,
                "body": m.body,
                "is_mine": m.sender_id == user.pk,
                "created_at": m.created_at,
            }
            for m in messages
        ]
        data["safety_notice"] = SAFETY_NOTICE
    return data


# --- writes --------------------------------------------------------------------


@transaction.atomic
def start_enquiry(*, patient_user, psychologist_id, body, ip=None):
    """Opens the pair's enquiry, or reopens a declined one after the cooldown."""
    body = _clean(body)
    patient = PatientProfile.objects.select_for_update().get(user=patient_user)
    psychologist = get_public_profile(profile_id=psychologist_id)
    if psychologist is None:
        _refuse(NOT_AVAILABLE, "psychologist")
    if _in_care(patient.pk, psychologist.pk):
        _refuse(IN_CARE)
    now = timezone.now()
    enquiry = (
        Enquiry.objects.select_for_update()
        .filter(patient=patient, psychologist=psychologist)
        .first()
    )
    if enquiry is not None:
        if enquiry.status == EnquiryStatus.BLOCKED:
            _refuse(NOT_AVAILABLE, "psychologist")
        if enquiry.status == EnquiryStatus.OPEN:
            _refuse(ALREADY_OPEN)
        again = enquiry.closed_at + ENQUIRY_DECLINE_COOLDOWN
        if now < again:
            local = timezone.localtime(again, ZoneInfo(patient.timezone))
            _refuse(TOO_SOON.format(date=local.date().isoformat()))
    opened = Enquiry.objects.filter(
        patient=patient, opened_at__gt=now - timedelta(days=1)
    ).count()
    if opened >= ENQUIRIES_PER_DAY:
        _refuse(DAILY_LIMIT)
    if enquiry is None:
        enquiry = Enquiry(patient=patient, psychologist=psychologist)
    enquiry.status = EnquiryStatus.OPEN
    enquiry.opened_at = now
    enquiry.closed_at = None
    enquiry.save()
    _add(enquiry, patient_user, body, ip)
    return enquiry


def _locked(user, enquiry_id):
    get_enquiry(user=user, enquiry_id=enquiry_id)  # 404 unless it's theirs
    return (
        Enquiry.objects.select_for_update(of=("self",))
        .select_related("patient", "psychologist__user")
        .get(pk=enquiry_id)
    )


@transaction.atomic
def send_enquiry_message(*, user, enquiry_id, body, ip=None):
    body = _clean(body)
    enquiry = _locked(user, enquiry_id)
    if not can_send(user=user, enquiry=enquiry):
        _refuse(CLOSED)
    messages = EnquiryMessage.objects.filter(
        enquiry=enquiry, created_at__gte=enquiry.opened_at
    )
    if messages.count() >= ENQUIRY_TOTAL_MAX:
        _refuse(FULL)
    if _is_patient(user):
        replied = messages.exclude(sender=user).order_by("-id").first()
        waiting = messages.filter(sender=user)
        if replied is not None:
            waiting = waiting.filter(pk__gt=replied.pk)
        if waiting.count() >= ENQUIRY_UNANSWERED_MAX:
            _refuse(WAIT_FOR_REPLY)
    return _add(enquiry, user, body, ip)


@transaction.atomic
def decline_enquiry(*, psychologist_user, enquiry_id, ip=None):
    enquiry = _locked(psychologist_user, enquiry_id)
    if enquiry.status != EnquiryStatus.OPEN:
        _refuse(CLOSED)
    enquiry.status = EnquiryStatus.DECLINED
    enquiry.closed_at = timezone.now()
    enquiry.save(update_fields=["status", "closed_at"])
    _audit(psychologist_user, AuditAction.UPDATE, enquiry, ip)
    notify(
        recipients=[enquiry.patient.user_id],
        type=NotificationType.ENQUIRY_DECLINED,
        target_id=enquiry.pk,
    )
    return enquiry


@transaction.atomic
def block_enquiry(*, psychologist_user, enquiry_id, ip=None):
    """No more enquiries or care requests from this patient. Silent."""
    enquiry = _locked(psychologist_user, enquiry_id)
    if enquiry.status != EnquiryStatus.BLOCKED:
        enquiry.status = EnquiryStatus.BLOCKED
        enquiry.closed_at = timezone.now()
        enquiry.save(update_fields=["status", "closed_at"])
        _audit(psychologist_user, AuditAction.UPDATE, enquiry, ip)
    return enquiry


def request_care_from_enquiry(*, patient_user, enquiry_id):
    """The normal care request (same rules), sent from an open enquiry."""
    enquiry = get_enquiry(user=patient_user, enquiry_id=enquiry_id)
    if enquiry.status != EnquiryStatus.OPEN:
        _refuse(CLOSED)
    return request_psychologist(
        patient_user=patient_user, psychologist_id=enquiry.psychologist_id
    )
