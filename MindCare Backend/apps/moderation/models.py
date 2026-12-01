"""Database models for the moderation app.

6.3: reports and complaints between people in a care relationship, in both
directions (patient → psychologist, psychologist → patient), reviewed by admins
(docs/decisions.md, 2026-10-06 and 2026-10-11).

6.8: community content reports, one open case per reported item, and community-only
time-limited bans (docs/decisions.md, "6.8 Community Support").
"""

from django.conf import settings
from django.db import models

from core.encryption import EncryptedFreeTextField
from core.models import ValidatedModelMixin


class ReportReason(models.TextChoices):
    HARASSMENT = "harassment", "Harassment or bullying"
    THREATS = "threats_or_violence", "Threats or violence"
    INAPPROPRIATE_CONTENT = "inappropriate_content", "Inappropriate messages or content"
    UNPROFESSIONAL = "unprofessional_conduct", "Unprofessional conduct"
    PRIVACY = "privacy_breach", "Shared my private information"
    OTHER = "other", "Something else"


class ReportStatus(models.TextChoices):
    OPEN = "open", "Open"
    DISMISSED = "dismissed", "Dismissed (no violation found)"
    ACTIONED = "actioned", "Actioned (account deactivated)"


class Report(ValidatedModelMixin, models.Model):
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reports_made"
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reports_received",
    )
    # The care relationship that gives the reporter standing (and the admin context).
    relationship = models.ForeignKey(
        "relationships.CareRelationship", on_delete=models.PROTECT, related_name="+"
    )
    reason = models.CharField(max_length=40, choices=ReportReason.choices)
    # Optional. Encrypted at rest; shown only to admins, every read audited;
    # never logged.
    description = EncryptedFreeTextField(
        label="Description", min_length=10, rule_max_length=1000, blank=True, default=""
    )
    status = models.CharField(
        max_length=20, choices=ReportStatus.choices, default=ReportStatus.OPEN
    )
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "created_at"])]
        constraints = [
            # One open report per reporter per relationship: no pile-on spam.
            models.UniqueConstraint(
                fields=["reporter", "relationship"],
                condition=models.Q(status="open"),
                name="moderation_one_open_report_per_relationship",
            )
        ]

    def __str__(self):
        return f"Report #{self.pk} ({self.get_status_display()})"


class ContentReason(models.TextChoices):
    SELF_HARM = "self_harm", "Self-harm or suicide risk"
    THREATS = "threats_or_violence", "Threats or violence"
    HARASSMENT = "harassment", "Harassment or bullying"
    HATE = "hate_speech", "Hate speech"
    DANGEROUS_ADVICE = "dangerous_advice", "Dangerous or medical advice"
    PRIVACY = "privacy_breach", "Shared private information"
    SPAM = "spam", "Spam or selling"
    INAPPROPRIATE = "inappropriate_content", "Inappropriate content"
    OTHER = "other", "Something else"


# Reasons that put a case at the top of the admin queue. No counts or thresholds
# are invented (project-vision §27): every report reaches admins at once.
PRIORITY_REASONS = (ContentReason.SELF_HARM, ContentReason.THREATS)
BAN_DAYS = (7, 15, 30)


class ContentKind(models.TextChoices):
    POST = "post", "Post"
    COMMENT = "comment", "Comment"
    ACTIVITY = "activity", "Activity"
    COMMUNITY = "community", "Community"


class CaseStatus(models.TextChoices):
    OPEN = "open", "Open"
    DISMISSED = "dismissed", "Dismissed (no violation found)"
    REMOVED = "removed", "Content removed"


class ContentCase(models.Model):
    """All reports about one piece of community content, reviewed together."""

    kind = models.CharField(max_length=10, choices=ContentKind.choices)
    community = models.ForeignKey(
        "communities.Community", on_delete=models.PROTECT, related_name="+"
    )
    # The item, by kind. Posts and comments become null once erased (30 days
    # after deletion, never while the case is open).
    post = models.ForeignKey(
        "communities.Post",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="moderation_cases",
    )
    comment = models.ForeignKey(
        "communities.Comment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="moderation_cases",
    )
    activity = models.ForeignKey(
        "communities.Activity",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="moderation_cases",
    )
    # Who wrote or created the item.
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    status = models.CharField(
        max_length=12, choices=CaseStatus.choices, default=CaseStatus.OPEN
    )
    is_priority = models.BooleanField(default=False)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "created_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["post"],
                condition=models.Q(status="open", kind="post"),
                name="moderation_one_open_post_case",
            ),
            models.UniqueConstraint(
                fields=["comment"],
                condition=models.Q(status="open", kind="comment"),
                name="moderation_one_open_comment_case",
            ),
            models.UniqueConstraint(
                fields=["activity"],
                condition=models.Q(status="open", kind="activity"),
                name="moderation_one_open_activity_case",
            ),
            models.UniqueConstraint(
                fields=["community"],
                condition=models.Q(status="open", kind="community"),
                name="moderation_one_open_community_case",
            ),
        ]

    def __str__(self):
        return f"Case #{self.pk} ({self.get_status_display()})"


class ContentReport(ValidatedModelMixin, models.Model):
    case = models.ForeignKey(
        ContentCase, on_delete=models.CASCADE, related_name="reports"
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    reason = models.CharField(max_length=40, choices=ContentReason.choices)
    # Optional. Encrypted; only admins read it, audited; never logged.
    description = EncryptedFreeTextField(
        label="Description", min_length=10, rule_max_length=1000, blank=True, default=""
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["case", "reporter"], name="moderation_one_report_per_case"
            )
        ]

    def __str__(self):
        return f"Content report #{self.pk}"


class CommunityBan(models.Model):
    """Pauses posting and organising in every community until `ends_at`. Therapy,
    SOS and the account itself are never affected."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    case = models.ForeignKey(ContentCase, on_delete=models.PROTECT, related_name="bans")
    reason = models.CharField(max_length=40, choices=ContentReason.choices)
    days = models.PositiveSmallIntegerField(
        choices=[(d, f"{d} days") for d in BAN_DAYS]
    )
    ends_at = models.DateTimeField()
    imposed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    lifted_at = models.DateTimeField(null=True, blank=True)
    lifted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "ends_at"])]

    def __str__(self):
        return f"Community ban #{self.pk}"
