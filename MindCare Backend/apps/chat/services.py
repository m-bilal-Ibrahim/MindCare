"""Write-path business logic for the AI chat assistant (6.7).

docs/decisions.md, 2026-12-11 (all recommended answers):
- The AI service's `POST /chat` writes the replies; this module decides who may
  chat, what is sent, what is stored and what happens on a safety label.
- Sent to the AI: the last HISTORY_MESSAGES messages of this conversation, the
  tone and two non-identifying flags. Never a name, id, date of birth, check-in,
  note or journal.
- A `crisis` label replaces the AI's text with CRISIS_REPLY and adds the SOS
  resources; the assistant never presses SOS for the patient (project-vision
  section 27: no invented escalation rules). A content-free flag is recorded, the
  admins and the current psychologist get a content-free notification (at most
  once per NOTIFY_COOLDOWN per patient).
- Conversations are the patient's alone; writes are audited by id (fail
  closed), the patient's own reads aren't (the journal rule). Deleted 30 days
  after the last activity. Message text is never logged.
"""

import json
import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.chat.models import (
    NOTICE_VERSION,
    REPLY_MAX,
    ChatMessage,
    ChatSafetyFlag,
    ChatSettings,
    Conversation,
    ConversationStatus,
    FlagStatus,
    Role,
    Safety,
)
from apps.notifications.models import NotificationType
from apps.notifications.services import notify, notify_admins
from apps.relationships.selectors import get_active_relationship
from core.exceptions import DomainValidationError
from core.validators import normalize_multiline_text
from integrations.ai_service import client

logger = logging.getLogger("mindcare.chat")

AI_TIMEOUT_SECONDS = 60  # Render free tier cold starts
HISTORY_MESSAGES = 10
MAX_MESSAGES_PER_CONVERSATION = 50
MAX_CONVERSATIONS_PER_DAY = 5
RETENTION = timedelta(days=30)
NOTIFY_COOLDOWN = timedelta(minutes=30)
MAX_SUGGESTIONS = 2

WELLNESS_PREFIX = "wellness:"
SIMPLE_SUGGESTIONS = ("psychologist", "check_in", "journal", "sos")

CRISIS_REPLY = (
    "I'm really sorry you're going through this. I'm an AI assistant, not a "
    "psychologist, and I can't keep you safe on my own. If you are in immediate "
    "danger, call your local emergency number now. You can press SOS below to "
    "alert your emergency contacts and your psychologist, or call one of the "
    "helplines listed."
)
NOTICE_TEXT = (
    "Aida is an AI assistant, not a psychologist, and it can be wrong. It is not "
    "for emergencies: if you are in danger, use SOS or call your local emergency "
    "number. Your messages are processed by an external AI provider, are never "
    "used to train AI, and are deleted 30 days after your last message."
)
AI_UNAVAILABLE = (
    "Aida is waking up. Please try again in a minute. If you need help now, use "
    "SOS or message your psychologist."
)
NOTICE_REQUIRED = "Please read and accept the chat notice first."
WRONG_NOTICE = "This notice has been updated. Please read it again."
CONVERSATION_ENDED = "This conversation has ended. Start a new one."
TOO_MANY_CONVERSATIONS = (
    f"You can start up to {MAX_CONVERSATIONS_PER_DAY} conversations a day."
)
NOTHING_TO_RETRY = "There is no unanswered message to send again."
STILL_UNANSWERED = "Aida hasn't answered your last message yet. Send it again first."


class NotFound(Exception):
    pass


class NoticeRequired(Exception):
    """The patient hasn't accepted the current notice (409)."""


class AIChatUnavailable(Exception):
    """The AI service couldn't answer. The patient's message is kept."""

    def __init__(self, message_id=None):
        super().__init__(AI_UNAVAILABLE)
        self.message_id = message_id


# --- settings: notice and tone -------------------------------------------------


def chat_settings_for(patient_profile):
    obj, _ = ChatSettings.objects.get_or_create(patient=patient_profile)
    return obj


def has_accepted_notice(patient_profile):
    return ChatSettings.objects.filter(
        patient=patient_profile, notice_version=NOTICE_VERSION
    ).exists()


def accept_notice(*, patient_profile, version, now=None):
    if version != NOTICE_VERSION:
        raise DomainValidationError({"version": [WRONG_NOTICE]})
    obj = chat_settings_for(patient_profile)
    if obj.notice_version != NOTICE_VERSION:
        obj.notice_version = NOTICE_VERSION
        obj.notice_accepted_at = now or timezone.now()
        obj.save(update_fields=["notice_version", "notice_accepted_at", "updated_at"])
    return obj


def set_tone(*, patient_profile, tone):
    obj = chat_settings_for(patient_profile)
    obj.tone = tone
    obj.save(update_fields=["tone", "updated_at"])
    return obj


# --- conversations --------------------------------------------------------------


def _audit(patient_profile, action, resource_type, resource_id, ip):
    record_access(
        actor=patient_profile.user,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_user_id=patient_profile.user_id,
        ip=ip,
    )


def _require_notice(patient_profile):
    if not has_accepted_notice(patient_profile):
        raise NoticeRequired()


def _close(conversation, now):
    conversation.status = ConversationStatus.CLOSED
    conversation.closed_at = now
    conversation.save(update_fields=["status", "closed_at", "updated_at"])


def start_conversation(*, patient_profile, ip=None, now=None):
    """Closes the open conversation, if any, and starts a new one."""
    _require_notice(patient_profile)
    now = now or timezone.now()
    with transaction.atomic():
        # Lock the profile so two parallel starts can't both pass the daily cap.
        type(patient_profile).objects.select_for_update().filter(
            pk=patient_profile.pk
        ).first()
        started_today = Conversation.objects.filter(
            patient=patient_profile, created_at__gte=now - timedelta(days=1)
        ).count()
        if started_today >= MAX_CONVERSATIONS_PER_DAY:
            raise DomainValidationError({"non_field_errors": [TOO_MANY_CONVERSATIONS]})
        for open_one in Conversation.objects.filter(
            patient=patient_profile, status=ConversationStatus.OPEN
        ):
            _close(open_one, now)
        conversation = Conversation.objects.create(patient=patient_profile)
        _audit(
            patient_profile,
            AuditAction.CREATE,
            AuditResource.CHAT_CONVERSATION,
            conversation.pk,
            ip,
        )
    return conversation


def _own(patient_profile, conversation_id, *, lock=False):
    qs = Conversation.objects.filter(pk=conversation_id, patient=patient_profile)
    if lock:
        qs = qs.select_for_update()
    conversation = qs.first()
    if conversation is None:
        raise NotFound()
    return conversation


def close_conversation(*, patient_profile, conversation_id, ip=None, now=None):
    with transaction.atomic():
        conversation = _own(patient_profile, conversation_id, lock=True)
        if conversation.status == ConversationStatus.OPEN:
            _close(conversation, now or timezone.now())
            _audit(
                patient_profile,
                AuditAction.UPDATE,
                AuditResource.CHAT_CONVERSATION,
                conversation.pk,
                ip,
            )
    return conversation


def delete_conversation(*, patient_profile, conversation_id, ip=None):
    """Hard delete; a safety flag stays (it holds no text)."""
    with transaction.atomic():
        conversation = _own(patient_profile, conversation_id, lock=True)
        _audit(
            patient_profile,
            AuditAction.DELETE,
            AuditResource.CHAT_CONVERSATION,
            conversation.pk,
            ip,
        )
        conversation.delete()


def purge_old_conversations(*, now=None):
    """Delete conversations with no activity for 30 days (run_maintenance)."""
    cutoff = (now or timezone.now()) - RETENTION
    deleted, _ = Conversation.objects.filter(updated_at__lt=cutoff).delete()
    return deleted


# --- sending a message ---------------------------------------------------------


def _ai_payload(patient_profile, conversation):
    rows = list(conversation.messages.order_by("-created_at", "-id")[:HISTORY_MESSAGES])
    tone = chat_settings_for(patient_profile).tone
    country = patient_profile.country
    return {
        "messages": [{"role": m.role, "text": m.text} for m in reversed(rows)],
        "tone": tone,
        "context": {
            "has_psychologist": get_active_relationship(patient=patient_profile)
            is not None,
            "country": country.code if country else None,
        },
    }


def _clean_suggestions(raw):
    from apps.wellness.models import WellnessCategory

    allowed = set(SIMPLE_SUGGESTIONS) | {
        WELLNESS_PREFIX + c for c in WellnessCategory.values
    }
    result = []
    for code in raw if isinstance(raw, list) else []:
        if isinstance(code, str) and code in allowed and code not in result:
            result.append(code)
        if len(result) == MAX_SUGGESTIONS:
            break
    return result


def _parse_answer(answer):
    """(reply, safety, suggestions) or AIChatUnavailable for a malformed answer.
    An unknown safety label is a malformed answer, never quietly 'none'."""
    if not isinstance(answer, dict):
        raise AIChatUnavailable()
    reply = answer.get("reply")
    safety = answer.get("safety")
    if safety not in Safety.values:
        logger.warning(json.dumps({"event": "chat_bad_answer", "reason": "safety"}))
        raise AIChatUnavailable()
    if safety != Safety.CRISIS:
        if not isinstance(reply, str) or not normalize_multiline_text(reply).strip():
            logger.warning(json.dumps({"event": "chat_bad_answer", "reason": "reply"}))
            raise AIChatUnavailable()
        reply = normalize_multiline_text(reply).strip()[:REPLY_MAX]
    return reply, safety, _clean_suggestions(answer.get("suggestions"))


def _ask_ai(patient_profile, conversation):
    try:
        answer = client.chat(
            base_url=settings.AI_SERVICE_URL,
            token=settings.AI_SERVICE_TOKEN,
            payload=_ai_payload(patient_profile, conversation),
            timeout=AI_TIMEOUT_SECONDS,
        )
    except (client.AIServiceUnavailable, client.AIServiceRejected) as exc:
        # A 4xx from /chat is our bug, not the patient's: same message.
        logger.warning(
            json.dumps({"event": "chat_ai_failed", "reason": type(exc).__name__})
        )
        raise AIChatUnavailable() from None
    return _parse_answer(answer)


def _flag(patient_profile, conversation, level, now):
    """One flag per conversation and level. On a new crisis flag, notify the
    admins and (outside the cooldown) the current psychologist. No text."""
    flag, created = ChatSafetyFlag.objects.get_or_create(
        conversation=conversation, level=level, defaults={"patient": patient_profile}
    )
    if not created or level != Safety.CRISIS:
        return flag
    notify_admins(type=NotificationType.CHAT_CRISIS_ADMIN, target_id=flag.pk)
    recently = (
        ChatSafetyFlag.objects.filter(
            patient=patient_profile,
            level=Safety.CRISIS,
            psychologist_notified=True,
            created_at__gte=now - NOTIFY_COOLDOWN,
        )
        .exclude(pk=flag.pk)
        .exists()
    )
    relationship = get_active_relationship(patient=patient_profile)
    if relationship is not None and not recently:
        notify(
            recipients=[relationship.psychologist.user_id],
            type=NotificationType.CHAT_CRISIS,
            target_id=relationship.pk,
        )
        flag.psychologist_notified = True
        flag.save(update_fields=["psychologist_notified"])
    _audit(
        patient_profile,
        AuditAction.CREATE,
        AuditResource.CHAT_SAFETY_FLAG,
        flag.pk,
        None,
    )
    return flag


def _answer(patient_profile, conversation, user_message, ip, now):
    """Ask the AI (outside any transaction: it can take a minute), then store
    the reply. On failure the patient's message stays, unanswered."""
    try:
        reply, safety, suggestions = _ask_ai(patient_profile, conversation)
    except AIChatUnavailable:
        raise AIChatUnavailable(user_message.pk) from None
    if safety == Safety.CRISIS:
        reply = CRISIS_REPLY
        suggestions = ["sos", "psychologist"]
    elif safety == Safety.CONCERN and "psychologist" not in suggestions:
        suggestions = ["psychologist", *suggestions][:MAX_SUGGESTIONS]
    with transaction.atomic():
        conversation = _own(patient_profile, conversation.pk, lock=True)
        # A parallel retry may have answered this message while the AI was thinking:
        # claim it under the lock, so only one reply is stored.
        claimed = ChatMessage.objects.filter(pk=user_message.pk, answered=False).update(
            answered=True
        )
        if not claimed:
            raise DomainValidationError({"non_field_errors": [NOTHING_TO_RETRY]})
        message = ChatMessage.objects.create(
            conversation=conversation,
            role=Role.ASSISTANT,
            text=reply,
            safety=safety,
            suggestions=suggestions,
        )
        conversation.message_count += 1
        fields = ["message_count", "updated_at"]
        if conversation.message_count >= MAX_MESSAGES_PER_CONVERSATION:
            conversation.status = ConversationStatus.CLOSED
            conversation.closed_at = now
            fields += ["status", "closed_at"]
        conversation.save(update_fields=fields)
        _audit(
            patient_profile,
            AuditAction.CREATE,
            AuditResource.CHAT_MESSAGE,
            message.pk,
            ip,
        )
        if safety != Safety.NONE:
            _flag(patient_profile, conversation, safety, now)
    return conversation, message


def send_message(*, patient_profile, conversation_id, text, ip=None, now=None):
    """Store the patient's message and the assistant's reply. Returns
    (conversation, reply). Raises AIChatUnavailable (message kept) if the AI
    can't answer."""
    _require_notice(patient_profile)
    now = now or timezone.now()
    text = normalize_multiline_text(text or "")
    with transaction.atomic():
        conversation = _own(patient_profile, conversation_id, lock=True)
        if conversation.status != ConversationStatus.OPEN:
            raise DomainValidationError({"non_field_errors": [CONVERSATION_ENDED]})
        if conversation.messages.filter(answered=False).exists():
            raise DomainValidationError({"non_field_errors": [STILL_UNANSWERED]})
        if conversation.message_count + 2 > MAX_MESSAGES_PER_CONVERSATION:
            _close(conversation, now)
            raise DomainValidationError({"non_field_errors": [CONVERSATION_ENDED]})
        user_message = ChatMessage.objects.create(
            conversation=conversation, role=Role.USER, text=text, answered=False
        )
        conversation.message_count += 1
        conversation.save(update_fields=["message_count", "updated_at"])
        _audit(
            patient_profile,
            AuditAction.CREATE,
            AuditResource.CHAT_MESSAGE,
            user_message.pk,
            ip,
        )
    return _answer(patient_profile, conversation, user_message, ip, now)


def retry_message(*, patient_profile, conversation_id, ip=None, now=None):
    """Ask again for the unanswered message (after a 503)."""
    _require_notice(patient_profile)
    now = now or timezone.now()
    conversation = _own(patient_profile, conversation_id)
    if conversation.status != ConversationStatus.OPEN:
        raise DomainValidationError({"non_field_errors": [CONVERSATION_ENDED]})
    pending = conversation.messages.filter(answered=False, role=Role.USER).last()
    if pending is None:
        raise DomainValidationError({"non_field_errors": [NOTHING_TO_RETRY]})
    return _answer(patient_profile, conversation, pending, ip, now)


def press_sos_from_chat(
    *, patient_profile, conversation_id, latitude=None, longitude=None
):
    """The patient pressed SOS on a chat safety card: the normal SOS (never
    blocked), linked to this conversation's flag when there is one."""
    from apps.emergency.services import press_sos

    conversation = Conversation.objects.filter(
        pk=conversation_id, patient=patient_profile
    ).first()
    if conversation is None:
        raise NotFound()
    event, resources = press_sos(
        patient_user=patient_profile.user, latitude=latitude, longitude=longitude
    )
    if event is not None:
        flag = (
            ChatSafetyFlag.objects.filter(conversation=conversation, sos_event=None)
            .order_by("-created_at")
            .first()
        )
        if flag is not None:
            flag.sos_event = event
            flag.save(update_fields=["sos_event"])
    return event, resources


# --- admins ----------------------------------------------------------------------


def read_flag_for_admin(*, admin, flag_id, ip=None):
    with transaction.atomic():
        flag = (
            ChatSafetyFlag.objects.select_related("patient__user", "reviewed_by")
            .filter(pk=flag_id)
            .first()
        )
        if flag is None:
            raise NotFound()
        record_access(
            actor=admin,
            action=AuditAction.VIEW,
            resource_type=AuditResource.CHAT_SAFETY_FLAG,
            resource_id=flag.pk,
            patient_user_id=flag.patient.user_id,
            ip=ip,
        )
    return flag


def review_flag(*, admin, flag_id, now=None):
    with transaction.atomic():
        flag = ChatSafetyFlag.objects.select_for_update().filter(pk=flag_id).first()
        if flag is None:
            raise NotFound()
        if flag.status != FlagStatus.REVIEWED:
            flag.status = FlagStatus.REVIEWED
            flag.reviewed_by = admin
            flag.reviewed_at = now or timezone.now()
            flag.save(update_fields=["status", "reviewed_by", "reviewed_at"])
    return read_flag_for_admin(admin=admin, flag_id=flag_id)
