"""Database models for the communities app (6.8 Community Support).

docs/decisions.md, "6.8 Community Support":
- Members are patients and, when COMMUNITY_PSYCHOLOGISTS_ENABLED, approved
  psychologists. Each row below names exactly one of the two. Psychologists are
  always shown by real name; patients are only ever a nickname to them.
- A patient with a public profile (or a psychologist) applies to create
  communities; an admin approves.
- Posts and comments are anonymous by default, under a nickname that is different
  in every community (Membership.nickname), never the app-wide pseudonym.
- Everything a person writes about themselves (applications, posts, comments,
  activity descriptions and meeting places) is encrypted at rest and never logged.
- Posts and comments are soft-deleted, then erased after PURGE_AFTER_DAYS unless a
  moderation case is open (services.purge_deleted_content).
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower

from core.encryption import EncryptedFreeTextField, EncryptedMessageTextField
from core.fields import FreeTextField, OrganisationNameField
from core.models import ValidatedModelMixin
from core.validators import whole_number_message

MAX_OPEN_COMMUNITIES = 3
REAPPLY_AFTER_DAYS = 30
PURGE_AFTER_DAYS = 30
NAME_MIN, NAME_MAX = 3, 60
DESCRIPTION_MIN, DESCRIPTION_MAX = 10, 1000
STORY_MIN, STORY_MAX = 100, 3000
MOTIVATION_MIN, MOTIVATION_MAX = 20, 1000
REVIEW_REASON_MIN, REVIEW_REASON_MAX = 10, 500
POST_MAX = 2000
COMMENT_MAX = 1000
TITLE_MIN, TITLE_MAX = 3, 80
ACTIVITY_DESCRIPTION_MIN, ACTIVITY_DESCRIPTION_MAX = 10, 1000
MEETING_PLACE_MIN, MEETING_PLACE_MAX = 5, 200
SPOTS_MIN, SPOTS_MAX = 2, 50
_SPOTS_RULE = ("Spots", SPOTS_MIN, SPOTS_MAX)
ACTIVITY_MIN_NOTICE_HOURS = 1
ACTIVITY_MAX_DAYS_AHEAD = 90


class Topic(models.TextChoices):
    ANXIETY = "anxiety", "Anxiety"
    DEPRESSION = "depression", "Depression"
    STRESS = "stress", "Stress"
    LONELINESS = "loneliness", "Loneliness"
    GRIEF = "grief", "Grief and loss"
    RECOVERY = "recovery", "Recovery"
    NEW_PARENTS = "new_parents", "New parents"
    FAMILY = "family", "Family"
    RELATIONSHIPS = "relationships", "Relationships"
    WORK_STUDY = "work_study", "Work and study"
    FAITH = "faith", "Faith"
    WINS = "wins", "Success stories"
    OTHER = "other", "Something else"


class ApplicationStatus(models.TextChoices):
    PENDING = "pending", "Waiting for review"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Not approved"
    REVOKED = "revoked", "Approval removed"


class CommunityStatus(models.TextChoices):
    OPEN = "open", "Open"
    CLOSED = "closed", "Closed by its creator (read only)"
    REMOVED = "removed", "Removed by an admin"


class MembershipStatus(models.TextChoices):
    ACTIVE = "active", "Member"
    LEFT = "left", "Left"
    REMOVED = "removed", "Removed"


class RemovedBy(models.TextChoices):
    AUTHOR = "author", "The author"
    CREATOR = "creator", "The community creator"
    ADMIN = "admin", "An admin"


class ReactionKind(models.TextChoices):
    HEART = "heart", "Heart"
    HUG = "hug", "Hug"


class ActivityType(models.TextChoices):
    WALK = "walk", "Walk"
    COFFEE = "coffee", "Coffee"
    MEAL = "meal", "Meal"
    HIKE = "hike", "Hike"
    OTHER = "other", "Something else"


class ActivityStatus(models.TextChoices):
    SCHEDULED = "scheduled", "Scheduled"
    CANCELLED = "cancelled", "Cancelled"


def one_of(first, second, name):
    """A database check: exactly one of two nullable foreign keys is set."""
    return models.CheckConstraint(
        condition=models.Q(**{f"{first}__isnull": False, f"{second}__isnull": True})
        | models.Q(**{f"{first}__isnull": True, f"{second}__isnull": False}),
        name=name,
    )


def psychologist_fk(related_name, on_delete=models.PROTECT):
    return models.ForeignKey(
        "psychologists.PsychologistProfile",
        on_delete=on_delete,
        null=True,
        blank=True,
        related_name=related_name,
    )


class CreatorApplication(ValidatedModelMixin, models.Model):
    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.PROTECT,
        related_name="creator_applications",
        null=True,
        blank=True,
    )
    psychologist = psychologist_fk("community_applications")
    # Encrypted: the story of a difficult time. Only the applicant and admins
    # read it; admin reads are audited.
    story = EncryptedFreeTextField(
        label="Story", min_length=STORY_MIN, rule_max_length=STORY_MAX
    )
    motivation = EncryptedFreeTextField(
        label="Motivation",
        min_length=MOTIVATION_MIN,
        rule_max_length=MOTIVATION_MAX,
    )
    status = models.CharField(
        max_length=20,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.PENDING,
    )
    # Shown to the applicant.
    review_reason = FreeTextField(
        label="Reason",
        min_length=REVIEW_REASON_MIN,
        rule_max_length=REVIEW_REASON_MAX,
        blank=True,
        default="",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "created_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["patient"],
                condition=models.Q(status="pending"),
                name="communities_one_pending_application",
            ),
            models.UniqueConstraint(
                fields=["psychologist"],
                condition=models.Q(status="pending"),
                name="communities_one_pending_psych_application",
            ),
            one_of("patient", "psychologist", "communities_application_one_applicant"),
        ]

    @property
    def applicant(self):
        return self.psychologist if self.psychologist_id else self.patient

    def __str__(self):
        return f"Application #{self.pk} ({self.get_status_display()})"


class Community(ValidatedModelMixin, models.Model):
    creator = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.PROTECT,
        related_name="created_communities",
        null=True,
        blank=True,
    )
    creator_psychologist = psychologist_fk("created_communities")
    # When psychologists could first read this community. Null until
    # COMMUNITY_PSYCHOLOGISTS_ENABLED is switched on.
    psychologists_visible_since = models.DateTimeField(null=True, blank=True)
    name = OrganisationNameField(
        label="Community name",
        rule_min_length=NAME_MIN,
        rule_max_length=NAME_MAX,
        max_length=NAME_MAX,
    )
    description = FreeTextField(
        label="Description",
        min_length=DESCRIPTION_MIN,
        rule_max_length=DESCRIPTION_MAX,
    )
    topic = models.CharField(max_length=20, choices=Topic.choices)
    status = models.CharField(
        max_length=20, choices=CommunityStatus.choices, default=CommunityStatus.OPEN
    )
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name", "id"]
        verbose_name_plural = "communities"
        indexes = [models.Index(fields=["status", "topic"])]
        constraints = [
            models.UniqueConstraint(Lower("name"), name="communities_unique_name_ci"),
            one_of(
                "creator", "creator_psychologist", "communities_community_one_creator"
            ),
        ]

    @property
    def creator_profile(self):
        return (
            self.creator_psychologist if self.creator_psychologist_id else self.creator
        )

    def is_created_by(self, profile):
        """`profile` is a patient or a psychologist profile; their ids overlap, so
        the two columns are never mixed."""
        if profile._meta.model_name == "psychologistprofile":
            return self.creator_psychologist_id == profile.pk
        return self.creator_id == profile.pk

    def __str__(self):
        return f"Community #{self.pk}"


class Membership(models.Model):
    community = models.ForeignKey(
        Community, on_delete=models.CASCADE, related_name="memberships"
    )
    patient = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.PROTECT,
        related_name="community_memberships",
        null=True,
        blank=True,
    )
    psychologist = psychologist_fk("community_memberships")
    # What anonymous posts and comments show. Server-generated, different in
    # every community, so it can't be linked to the pseudonym or a real name.
    nickname = models.CharField(max_length=20, editable=False)
    status = models.CharField(
        max_length=20,
        choices=MembershipStatus.choices,
        default=MembershipStatus.ACTIVE,
    )
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-joined_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["community", "patient"], name="communities_one_membership"
            ),
            models.UniqueConstraint(
                fields=["community", "nickname"], name="communities_unique_nickname"
            ),
            models.UniqueConstraint(
                fields=["community", "psychologist"],
                name="communities_one_psychologist_membership",
            ),
            one_of("patient", "psychologist", "communities_membership_one_person"),
        ]

    @property
    def profile(self):
        return self.psychologist if self.psychologist_id else self.patient

    @property
    def patient_user_id(self):
        """For the audit trail: null when a psychologist wrote it."""
        return self.patient.user_id if self.patient_id else None

    def is_of(self, profile):
        if profile._meta.model_name == "psychologistprofile":
            return self.psychologist_id == profile.pk
        return self.patient_id == profile.pk

    def __str__(self):
        return f"Membership #{self.pk}"


class Post(ValidatedModelMixin, models.Model):
    community = models.ForeignKey(
        Community, on_delete=models.PROTECT, related_name="posts"
    )
    author = models.ForeignKey(
        Membership, on_delete=models.PROTECT, related_name="posts"
    )
    body = EncryptedMessageTextField(label="Post", rule_max_length=POST_MAX)
    is_anonymous = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    removed_by = models.CharField(
        max_length=10, choices=RemovedBy.choices, blank=True, default=""
    )

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["community", "-created_at"], name="communities_post_feed"
            ),
            models.Index(fields=["deleted_at"], name="communities_post_deleted"),
        ]

    def __str__(self):
        return f"Post #{self.pk}"


class Comment(ValidatedModelMixin, models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        Membership, on_delete=models.PROTECT, related_name="comments"
    )
    body = EncryptedMessageTextField(label="Comment", rule_max_length=COMMENT_MAX)
    is_anonymous = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    removed_by = models.CharField(
        max_length=10, choices=RemovedBy.choices, blank=True, default=""
    )

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["post", "created_at"], name="communities_thread"),
            models.Index(fields=["deleted_at"], name="communities_comment_deleted"),
        ]

    def __str__(self):
        return f"Comment #{self.pk}"


class Reaction(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="reactions")
    patient = models.ForeignKey(
        "patients.PatientProfile", on_delete=models.CASCADE, related_name="+"
    )
    kind = models.CharField(max_length=10, choices=ReactionKind.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["post", "patient", "kind"], name="communities_one_reaction"
            )
        ]


class HiddenPost(models.Model):
    patient = models.ForeignKey(
        "patients.PatientProfile", on_delete=models.CASCADE, related_name="+"
    )
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="hidden_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["patient", "post"], name="communities_hide_once"
            )
        ]


class Block(models.Model):
    """Blocking never links identities: a block made from an anonymous item hides
    only that person's anonymous items in that community; one made from a named
    item hides only their named items."""

    blocker = models.ForeignKey(
        "patients.PatientProfile", on_delete=models.CASCADE, related_name="+"
    )
    blocked = models.ForeignKey(
        "patients.PatientProfile",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="+",
    )
    # A psychologist, who is always named.
    blocked_psychologist = psychologist_fk("+", on_delete=models.CASCADE)
    is_anonymous = models.BooleanField()
    community = models.ForeignKey(
        Community, on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["blocker", "blocked"],
                condition=models.Q(is_anonymous=False),
                name="communities_one_named_block",
            ),
            models.UniqueConstraint(
                fields=["blocker", "blocked", "community"],
                condition=models.Q(is_anonymous=True),
                name="communities_one_anonymous_block",
            ),
            models.CheckConstraint(
                condition=models.Q(is_anonymous=True, community__isnull=False)
                | models.Q(is_anonymous=False, community__isnull=True),
                name="communities_block_scope",
            ),
            models.UniqueConstraint(
                fields=["blocker", "blocked_psychologist"],
                name="communities_one_psychologist_block",
            ),
            one_of("blocked", "blocked_psychologist", "communities_block_one_person"),
        ]


class Activity(ValidatedModelMixin, models.Model):
    """A real-world meet-up organised by the community's creator, or by a
    psychologist."""

    community = models.ForeignKey(
        Community, on_delete=models.PROTECT, related_name="activities"
    )
    # Set when a psychologist organises it; null means the community's creator.
    organiser_psychologist = psychologist_fk("organised_activities")
    activity_type = models.CharField(max_length=10, choices=ActivityType.choices)
    title = FreeTextField(
        label="Title", min_length=TITLE_MIN, rule_max_length=TITLE_MAX
    )
    description = EncryptedFreeTextField(
        label="Description",
        min_length=ACTIVITY_DESCRIPTION_MIN,
        rule_max_length=ACTIVITY_DESCRIPTION_MAX,
    )
    # Shown only to the organiser and signed-up members.
    meeting_place = EncryptedFreeTextField(
        label="Meeting place",
        min_length=MEETING_PLACE_MIN,
        rule_max_length=MEETING_PLACE_MAX,
    )
    city = models.ForeignKey(
        "reference.City", on_delete=models.PROTECT, related_name="+"
    )
    starts_at = models.DateTimeField()
    spots = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(SPOTS_MIN, whole_number_message(*_SPOTS_RULE)),
            MaxValueValidator(SPOTS_MAX, whole_number_message(*_SPOTS_RULE)),
        ]
    )
    status = models.CharField(
        max_length=12,
        choices=ActivityStatus.choices,
        default=ActivityStatus.SCHEDULED,
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["starts_at", "id"]
        verbose_name_plural = "activities"
        indexes = [
            models.Index(
                fields=["community", "starts_at"], name="communities_activity_when"
            )
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(spots__gte=SPOTS_MIN, spots__lte=SPOTS_MAX),
                name="communities_activity_spots",
            )
        ]

    def is_organised_by(self, profile):
        if self.organiser_psychologist_id:
            return (
                profile._meta.model_name == "psychologistprofile"
                and self.organiser_psychologist_id == profile.pk
            )
        return self.community.is_created_by(profile)

    def __str__(self):
        return f"Activity #{self.pk}"


class ActivitySignup(models.Model):
    activity = models.ForeignKey(
        Activity, on_delete=models.CASCADE, related_name="signups"
    )
    membership = models.ForeignKey(
        Membership, on_delete=models.CASCADE, related_name="signups"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["activity", "membership"], name="communities_one_signup"
            )
        ]
