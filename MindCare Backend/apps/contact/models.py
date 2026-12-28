from django.db import models

from core.encryption import EncryptedTextField
from core.fields import PersonNameField
from core.models import ValidatedModelMixin
from core.validators import FreeTextValidator


class ContactTopic(models.TextChoices):
    """The values are what the Web sends (its contact-api-contract.md)."""

    GENERAL = "General question", "General question"
    THERAPY = "Therapy & sessions", "Therapy & sessions"
    PARTNERSHIPS = "Partnerships", "Partnerships"
    PRESS = "Press", "Press"
    FEEDBACK = "Feedback", "Feedback"


class ContactMessage(ValidatedModelMixin, models.Model):
    """A message from the public contact form. The text is encrypted: people
    write about their health in it."""

    name = PersonNameField(max_length=60, label="Name")
    email = models.EmailField()
    topic = models.CharField(max_length=30, choices=ContactTopic.choices)
    message = EncryptedTextField(validators=[FreeTextValidator("Message", 10, 1000)])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Contact message #{self.pk}"
