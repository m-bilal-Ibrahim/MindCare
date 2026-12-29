"""The public contact form (docs/decisions.md, 2026-12-29). Nothing the visitor
typed is ever logged."""

from django.conf import settings
from django.db import transaction

from apps.contact.models import ContactMessage
from apps.notifications import emails
from apps.notifications.services import send_email_after_commit


def submit_contact_message(*, name, email, topic, message):
    """Store the message and, if SUPPORT_EMAIL is set, email it there with the
    sender as reply-to. Storing is what counts: a failed email loses nothing."""
    with transaction.atomic():
        entry = ContactMessage.objects.create(
            name=name, email=email.strip().lower(), topic=topic, message=message
        )
        if settings.SUPPORT_EMAIL:
            send_email_after_commit(
                template="contact_message",
                to=settings.SUPPORT_EMAIL,
                reply_to=entry.email,
                message=emails.contact_message(
                    name=entry.name,
                    email=entry.email,
                    topic=entry.topic,
                    text=entry.message,
                ),
            )
    return entry
