"""DRF serializers for the moderation API (6.3 reports and complaints)."""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.api.admin_serializers import PartySerializer, party_summary
from apps.communities.models import ActivityStatus, CommunityStatus
from apps.communities.selectors import public_name
from apps.moderation.models import (
    BAN_DAYS,
    CaseStatus,
    ContentKind,
    ContentReason,
    Report,
    ReportReason,
    ReportStatus,
)
from core.serializers import (
    RejectUnknownFieldsMixin,
    RejectUnknownQueryKeysMixin,
    free_text_field,
)


class ReportCreateSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    """A patient sends `psychologist` (the directory id); a psychologist sends
    `relationship` (the patient's relationship id)."""

    psychologist = serializers.IntegerField(min_value=1, required=False)
    relationship = serializers.IntegerField(min_value=1, required=False)
    reason = serializers.ChoiceField(choices=ReportReason.choices)
    description = free_text_field(
        "Description",
        10,
        1000,
        required=False,
        allow_blank=True,
        help_text="Optional. Encrypted; only admins read it.",
    )


class MyReportSerializer(serializers.ModelSerializer):
    """What a reporter sees back: never the other person's details or the outcome
    beyond the status."""

    class Meta:
        model = Report
        fields = ["id", "reason", "status", "created_at", "resolved_at"]
        read_only_fields = fields


class AdminReportListItemSerializer(serializers.ModelSerializer):
    reporter = serializers.SerializerMethodField()
    reported_user = serializers.SerializerMethodField()
    has_description = serializers.SerializerMethodField()

    class Meta:
        model = Report
        fields = [
            "id",
            "reason",
            "status",
            "created_at",
            "resolved_at",
            "reporter",
            "reported_user",
            "has_description",
        ]
        read_only_fields = fields

    def get_reporter(self, obj) -> PartySerializer:
        return party_summary(obj.reporter)

    def get_reported_user(self, obj) -> PartySerializer:
        return party_summary(obj.reported_user)

    def get_has_description(self, obj) -> bool:
        return bool(obj.description)


class AdminReportDetailSerializer(AdminReportListItemSerializer):
    """Opening a report: the description (audited read) and both people's real
    identities (a private patient's reveal is audited)."""

    description = serializers.CharField(read_only=True)
    relationship_id = serializers.IntegerField(read_only=True)
    resolved_by_id = serializers.IntegerField(read_only=True, allow_null=True)
    reported_user_is_active = serializers.BooleanField(
        source="reported_user.is_active", read_only=True
    )

    class Meta(AdminReportListItemSerializer.Meta):
        fields = [
            *AdminReportListItemSerializer.Meta.fields,
            "description",
            "relationship_id",
            "resolved_by_id",
            "reported_user_is_active",
        ]
        read_only_fields = fields

    def get_reporter(self, obj) -> PartySerializer:
        return party_summary(obj.reporter, reveal_for=self.context["request"].user)

    def get_reported_user(self, obj) -> PartySerializer:
        return party_summary(obj.reported_user, reveal_for=self.context["request"].user)


class AdminReportsQuerySerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ReportStatus.choices, required=False)


# --- community content cases and bans (6.8) ---------------------------------------


class ContentCaseQuerySerializer(RejectUnknownQueryKeysMixin, serializers.Serializer):
    status = serializers.ChoiceField(choices=CaseStatus.choices, required=False)


class CaseCommunitySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    description = serializers.CharField()
    status = serializers.ChoiceField(choices=CommunityStatus.choices)


class ContentCaseSerializer(serializers.Serializer):
    """A case in the queue: never any of the reported content."""

    id = serializers.IntegerField()
    kind = serializers.ChoiceField(choices=ContentKind.choices)
    status = serializers.ChoiceField(choices=CaseStatus.choices)
    is_priority = serializers.BooleanField()
    community = serializers.SerializerMethodField()
    report_count = serializers.IntegerField()
    reasons = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()
    resolved_at = serializers.DateTimeField(allow_null=True)

    @extend_schema_field(CaseCommunitySerializer)
    def get_community(self, obj):
        return CaseCommunitySerializer(obj.community).data

    def get_reasons(self, obj) -> list[str]:
        return sorted({r.reason for r in obj.report_rows})


class CaseStateSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    kind = serializers.ChoiceField(choices=ContentKind.choices)
    status = serializers.ChoiceField(choices=CaseStatus.choices)
    is_priority = serializers.BooleanField()
    created_at = serializers.DateTimeField()
    resolved_at = serializers.DateTimeField(allow_null=True)


class CaseAuthorSerializer(serializers.Serializer):
    user_id = serializers.IntegerField(
        help_text="Open /accounts/admin/users/{id}/ to see who (audited)."
    )
    name = serializers.CharField()
    is_anonymous = serializers.BooleanField()
    is_creator = serializers.BooleanField()
    is_psychologist = serializers.BooleanField()


class CaseEntrySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    body = serializers.CharField()
    created_at = serializers.DateTimeField()
    deleted = serializers.BooleanField()
    removed_by = serializers.CharField(allow_blank=True)
    author = CaseAuthorSerializer()


class CaseActivitySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    description = serializers.CharField()
    meeting_place = serializers.CharField()
    city = serializers.CharField(source="city.name")
    starts_at = serializers.DateTimeField()
    status = serializers.ChoiceField(choices=ActivityStatus.choices)


class CaseContentSerializer(serializers.Serializer):
    post = CaseEntrySerializer(allow_null=True)
    comments = CaseEntrySerializer(many=True)
    activity = CaseActivitySerializer(allow_null=True)
    community = CaseCommunitySerializer()


class CaseTargetSerializer(CaseAuthorSerializer):
    removed_before = serializers.IntegerField()
    bans_before = serializers.IntegerField()


class CaseReportSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    reporter_user_id = serializers.IntegerField()
    reason = serializers.ChoiceField(choices=ContentReason.choices)
    description = serializers.CharField(allow_blank=True)
    created_at = serializers.DateTimeField()


class ContentCaseDetailSerializer(serializers.Serializer):
    case = CaseStateSerializer()
    content = CaseContentSerializer()
    author = CaseTargetSerializer()
    reports = CaseReportSerializer(many=True)


class BanWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    days = serializers.ChoiceField(
        choices=BAN_DAYS, error_messages={"invalid_choice": "Choose 7, 15 or 30 days."}
    )
    reason = serializers.ChoiceField(
        choices=ContentReason.choices, help_text="Shown to the banned member."
    )


class CommunityBanSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    user_id = serializers.IntegerField()
    name = serializers.SerializerMethodField()
    reason = serializers.ChoiceField(choices=ContentReason.choices)
    days = serializers.IntegerField()
    ends_at = serializers.DateTimeField()
    lifted_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()

    def get_name(self, obj) -> str:
        if getattr(obj.user, "psychologist_profile", None) is not None:
            return obj.user.full_name
        return public_name(obj.user.patient_profile)
