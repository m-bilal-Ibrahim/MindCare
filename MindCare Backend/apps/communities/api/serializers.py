"""DRF serializers for the communities API (6.8). Field rules and messages:
docs/validation-rules.md."""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.communities import selectors
from apps.communities.models import (
    ACTIVITY_DESCRIPTION_MAX,
    ACTIVITY_DESCRIPTION_MIN,
    COMMENT_MAX,
    DESCRIPTION_MAX,
    DESCRIPTION_MIN,
    MEETING_PLACE_MAX,
    MEETING_PLACE_MIN,
    MOTIVATION_MAX,
    MOTIVATION_MIN,
    NAME_MAX,
    NAME_MIN,
    POST_MAX,
    REVIEW_REASON_MAX,
    REVIEW_REASON_MIN,
    SPOTS_MAX,
    SPOTS_MIN,
    STORY_MAX,
    STORY_MIN,
    TITLE_MAX,
    TITLE_MIN,
    ActivityStatus,
    ActivityType,
    ApplicationStatus,
    CommunityStatus,
    CreatorApplication,
    Topic,
)
from apps.moderation.models import ContentKind, ContentReason
from apps.reference.api.serializers import CitySerializer
from core.serializers import (
    NormalizedCharField,
    RejectUnknownFieldsMixin,
    RejectUnknownQueryKeysMixin,
    free_text_field,
    organisation_name_field,
    search_field,
    whole_number_field,
)
from core.validators import (
    FreeTextValidator,
    MessageTextValidator,
    normalize_multiline_text,
)

ACTIVITY_SAFETY_NOTICE = (
    "Meet in a public place, tell someone where you're going, and leave whenever "
    "you want to. MindCare doesn't check who attends. In an emergency, press the "
    "SOS button or call your local emergency number."
)
SELF_HARM_NOTICE = (
    "Thank you for telling us. Our team will review this. If someone may be in "
    "immediate danger, call your local emergency number now. These helplines can "
    "help you or them."
)


def _message_field(label, max_length):
    return NormalizedCharField(
        normaliser=normalize_multiline_text,
        validators=[MessageTextValidator(label, max_length)],
        error_messages={
            "blank": f"{label} must be between 1 and {max_length} characters."
        },
    )


# --- input -------------------------------------------------------------------------


class ApplicationWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    story = free_text_field(
        "Story",
        STORY_MIN,
        STORY_MAX,
        help_text="Your experience and journey. Encrypted; only admins read it.",
    )
    motivation = free_text_field(
        "Motivation",
        MOTIVATION_MIN,
        MOTIVATION_MAX,
        help_text="Why you want to help others. Encrypted; only admins read it.",
    )


class ReviewSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    reason = free_text_field(
        "Reason",
        REVIEW_REASON_MIN,
        REVIEW_REASON_MAX,
        required=False,
        allow_blank=True,
        help_text="Optional; shown to the applicant.",
    )


class CommunityWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    name = organisation_name_field("Community name", NAME_MAX, min_length=NAME_MIN)
    description = free_text_field("Description", DESCRIPTION_MIN, DESCRIPTION_MAX)
    topic = serializers.ChoiceField(choices=Topic.choices)


class CommunityQuerySerializer(RejectUnknownQueryKeysMixin, serializers.Serializer):
    search = search_field(required=False, allow_blank=True)
    topic = serializers.ChoiceField(choices=Topic.choices, required=False)
    joined = serializers.BooleanField(required=False, default=False)


class PostWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    body = _message_field("Post", POST_MAX)
    is_anonymous = serializers.BooleanField(
        required=False,
        default=True,
        help_text="False shows your real name (public profiles only).",
    )


class CommentWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    body = _message_field("Comment", COMMENT_MAX)
    is_anonymous = serializers.BooleanField(
        required=False,
        default=True,
        help_text="False shows your real name (public profiles only).",
    )


class ActivityWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    activity_type = serializers.ChoiceField(choices=ActivityType.choices)
    title = NormalizedCharField(
        validators=[FreeTextValidator("Title", TITLE_MIN, TITLE_MAX)]
    )
    description = free_text_field(
        "Description", ACTIVITY_DESCRIPTION_MIN, ACTIVITY_DESCRIPTION_MAX
    )
    meeting_place = free_text_field(
        "Meeting place",
        MEETING_PLACE_MIN,
        MEETING_PLACE_MAX,
        help_text="Encrypted; shown only to you and people who sign up.",
    )
    city = serializers.IntegerField(
        min_value=1, help_text="An id from GET /reference/cities/."
    )
    starts_at = serializers.DateTimeField(help_text="1 hour to 90 days from now.")
    spots = whole_number_field("Spots", SPOTS_MIN, SPOTS_MAX)


class ActivityQuerySerializer(RejectUnknownQueryKeysMixin, serializers.Serializer):
    when = serializers.ChoiceField(
        choices=["upcoming", "past"], required=False, default="upcoming"
    )


class ContentReportWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    target = serializers.ChoiceField(choices=ContentKind.choices)
    id = serializers.IntegerField(min_value=1)
    reason = serializers.ChoiceField(choices=ContentReason.choices)
    description = free_text_field(
        "Description",
        10,
        1000,
        required=False,
        allow_blank=True,
        help_text="Optional. Encrypted; only admins read it.",
    )


# --- output ------------------------------------------------------------------------


class ApplicationSerializer(serializers.ModelSerializer):
    """The applicant's own view (their text isn't echoed back)."""

    class Meta:
        model = CreatorApplication
        fields = ["id", "status", "review_reason", "created_at", "reviewed_at"]
        read_only_fields = fields


class BanSummarySerializer(serializers.Serializer):
    ends_at = serializers.DateTimeField()
    reason = serializers.ChoiceField(choices=ContentReason.choices)
    message = serializers.CharField()


class MyStatusSerializer(serializers.Serializer):
    application = ApplicationSerializer(allow_null=True)
    can_apply = serializers.BooleanField()
    can_apply_from = serializers.DateTimeField(allow_null=True)
    can_create = serializers.BooleanField()
    open_communities = serializers.IntegerField()
    max_open_communities = serializers.IntegerField()
    is_profile_public = serializers.BooleanField()
    ban = BanSummarySerializer(allow_null=True)


class CommunitySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    description = serializers.CharField()
    topic = serializers.ChoiceField(choices=Topic.choices)
    status = serializers.ChoiceField(choices=CommunityStatus.choices)
    creator_name = serializers.SerializerMethodField()
    member_count = serializers.IntegerField()
    is_member = serializers.BooleanField()
    is_creator = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()

    def get_creator_name(self, obj) -> str:
        return selectors.public_name(obj.creator)

    def get_is_creator(self, obj) -> bool:
        return obj.creator_id == self.context["viewer"].pk


class CommunityRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()


class AuthorSerializer(serializers.Serializer):
    name = serializers.CharField()
    is_anonymous = serializers.BooleanField()
    is_mine = serializers.BooleanField()
    is_creator = serializers.BooleanField()


class ReactionCountsSerializer(serializers.Serializer):
    heart = serializers.IntegerField()
    hug = serializers.IntegerField()


class PostSerializer(serializers.Serializer):
    """Built from selectors.feed() rows."""

    id = serializers.IntegerField()
    community = CommunityRefSerializer()
    body = serializers.CharField()
    author = serializers.SerializerMethodField()
    comment_count = serializers.IntegerField()
    reactions = serializers.SerializerMethodField()
    my_reactions = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()

    @extend_schema_field(AuthorSerializer)
    def get_author(self, obj):
        return selectors.author_card(obj, viewer=self.context["viewer"])

    @extend_schema_field(ReactionCountsSerializer)
    def get_reactions(self, obj):
        return {"heart": obj.hearts, "hug": obj.hugs}

    def get_my_reactions(self, obj) -> list[str]:
        return sorted(row.kind for row in obj.my_reaction_rows)


class CommentSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    post = serializers.IntegerField(source="post_id")
    body = serializers.CharField()
    author = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()

    @extend_schema_field(AuthorSerializer)
    def get_author(self, obj):
        return selectors.author_card(obj, viewer=self.context["viewer"])


class BlockSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.SerializerMethodField()
    is_anonymous = serializers.BooleanField()
    community = CommunityRefSerializer(allow_null=True)
    created_at = serializers.DateTimeField()

    def get_name(self, obj) -> str:
        return selectors.block_name(obj)


class AttendeesSerializer(serializers.Serializer):
    public_names = serializers.ListField(child=serializers.CharField())
    private_count = serializers.IntegerField()


class ActivitySerializer(serializers.Serializer):
    """Built from selectors.activity_card()."""

    id = serializers.IntegerField()
    community = serializers.IntegerField()
    activity_type = serializers.ChoiceField(choices=ActivityType.choices)
    title = serializers.CharField()
    description = serializers.CharField()
    meeting_place = serializers.CharField(allow_null=True)
    city = CitySerializer()
    starts_at = serializers.DateTimeField()
    spots = serializers.IntegerField()
    spots_taken = serializers.IntegerField()
    signed_up = serializers.BooleanField()
    is_organiser = serializers.BooleanField()
    status = serializers.ChoiceField(choices=ActivityStatus.choices)
    attendees = AttendeesSerializer(allow_null=True)


class HelplineRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    number = serializers.CharField()
    description = serializers.CharField()


class SafetySerializer(serializers.Serializer):
    notice = serializers.CharField()
    helplines = HelplineRefSerializer(many=True)


class ContentReportResultSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    reason = serializers.ChoiceField(choices=ContentReason.choices)
    created_at = serializers.DateTimeField()
    safety = SafetySerializer(allow_null=True)


# --- admin -------------------------------------------------------------------------


class AdminApplicationQuerySerializer(
    RejectUnknownQueryKeysMixin, serializers.Serializer
):
    status = serializers.ChoiceField(choices=ApplicationStatus.choices, required=False)


class PersonRefSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    name = serializers.CharField()


def _person(profile):
    return {"user_id": profile.user_id, "name": selectors.public_name(profile)}


class AdminApplicationSerializer(serializers.ModelSerializer):
    applicant = serializers.SerializerMethodField()

    class Meta:
        model = CreatorApplication
        fields = ["id", "applicant", "status", "created_at", "reviewed_at"]
        read_only_fields = fields

    @extend_schema_field(PersonRefSerializer)
    def get_applicant(self, obj):
        return _person(obj.patient)


class AdminApplicationDetailSerializer(AdminApplicationSerializer):
    class Meta(AdminApplicationSerializer.Meta):
        fields = [
            *AdminApplicationSerializer.Meta.fields,
            "story",
            "motivation",
            "review_reason",
        ]
        read_only_fields = fields


class AdminCommunityQuerySerializer(
    RejectUnknownQueryKeysMixin, serializers.Serializer
):
    search = search_field(required=False, allow_blank=True)
    status = serializers.ChoiceField(choices=CommunityStatus.choices, required=False)


class AdminCommunitySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    description = serializers.CharField()
    topic = serializers.ChoiceField(choices=Topic.choices)
    status = serializers.ChoiceField(choices=CommunityStatus.choices)
    creator = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()

    @extend_schema_field(PersonRefSerializer)
    def get_creator(self, obj):
        return _person(obj.creator)
