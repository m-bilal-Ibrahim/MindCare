"""Database models for the AI chat assistant (6.7, docs/decisions.md 2026-12-11).

The patient chats with "Aida", an AI assistant that is not a psychologist.
- Conversations are private to the patient: no psychologist or admin path, not
  in Django admin (like the journal). Message text is encrypted and every
  conversation is deleted 30 days after its last activity.
- A `ChatSafetyFlag` is content-free: who, when, `concern` or `crisis`, and
  whether SOS was then pressed from the chat. Admins follow crisis flags up; no
  message text ever leaves the conversation.
- Chat is never used for training (Q8).
"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from core.encryption import EncryptedTextField
from core.models import ValidatedModelMixin
from core.validators import MessageTextValidator

# Bump when the notice wording changes: every patient accepts it again.
NOTICE_VERSION = "2026-12-11"
MESSAGE_MAX = 1000
REPLY_MAX = 4000  # a longer AI answer is cut, never refused


class Tone(models.TextChoices):
    """The App's "Aida personality". Style only: never the safety wording."""

    GENTLE = "gentle", "Gentle"
    DIRECT = "direct", "Direct"
    PLAYFUL = "playful", "Playful"
    ANALYTICAL = "analytical", "Analytical"


class ChatSettings(models.Model):
    patient = models.OneToOneField(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="chat_settings",
    )
    notice_version = models.CharField(max_length=20, blank=True, default="")
    notice_accepted_at = models.DateTimeField(null=True, blank=True)
    tone = models.CharField(max_length=20, choices=Tone.choices, default=Tone.GENTLE)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Chat settings #{self.pk}"


class ConversationStatus(models.TextChoices):
    OPEN = "open", "Open"
    CLOSED = "closed", "Closed"


class Conversation(models.Model):
    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="chat_conversations",
    )
    status = models.CharField(
        max_length=10,
        choices=ConversationStatus.choices,
        default=ConversationStatus.OPEN,
    )
    message_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    # Last activity: the 30-day purge counts from here.
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["patient", "created_at"], name="chat_conv_patient"),
            models.Index(fields=["updated_at"], name="chat_conv_activity"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["patient"],
                condition=models.Q(status="open"),
                name="chat_one_open_conversation",
            )
        ]

    def __str__(self):
        return f"Conversation #{self.pk}"


class Role(models.TextChoices):
    USER = "user", "Patient"
    ASSISTANT = "assistant", "Assistant"


class Safety(models.TextChoices):
    NONE = "none", "None"
    CONCERN = "concern", "Concern"
    CRISIS = "crisis", "Crisis"


class ChatMessage(ValidatedModelMixin, models.Model):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=10, choices=Role.choices)
    # Encrypted. The patient's text follows the message rule (1-1,000); the
    # assistant's reply is checked in services (trimmed, at most REPLY_MAX).
    text = EncryptedTextField()
    # Assistant replies only: the AI's safety label and suggestion codes
    # (resolved into links when read, so library changes show up).
    safety = models.CharField(
        max_length=10, choices=Safety.choices, blank=True, default=""
    )
    suggestions = models.JSONField(default=list, blank=True)
    # A patient message the assistant hasn't answered yet (the AI was down).
    answered = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def clean(self):
        super().clean()
        if self.role == Role.USER:
            try:
                MessageTextValidator("Message", MESSAGE_MAX)(self.text)
            except ValidationError as exc:
                raise ValidationError({"text": exc.messages}) from exc

    def __str__(self):
        return f"Chat message #{self.pk}"


class FlagStatus(models.TextChoices):
    OPEN = "open", "Open"
    REVIEWED = "reviewed", "Reviewed"


class ChatSafetyFlag(models.Model):
    """Content-free. One per conversation and level."""

    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        related_name="chat_safety_flags",
    )
    # Kept when the conversation is purged or deleted: the flag holds no text.
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="safety_flags",
    )
    level = models.CharField(
        max_length=10,
        choices=[(Safety.CONCERN, "Concern"), (Safety.CRISIS, "Crisis")],
    )
    psychologist_notified = models.BooleanField(default=False)
    sos_event = models.ForeignKey(
        "emergency.SOSEvent",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="chat_flags",
    )
    status = models.CharField(
        max_length=10, choices=FlagStatus.choices, default=FlagStatus.OPEN
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["level", "status", "created_at"], name="chat_flag_q")
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "level"], name="chat_one_flag_per_level"
            )
        ]

    def __str__(self):
        return f"Chat safety flag #{self.pk} ({self.level})"
