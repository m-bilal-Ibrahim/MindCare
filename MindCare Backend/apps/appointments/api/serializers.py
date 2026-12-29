"""DRF serializers for the appointments API (Phase 2 module 4)."""

from datetime import timedelta

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.appointments import meetings
from apps.appointments.models import (
    GOOGLE_MEET_DOMAINS,
    MAX_FEE_PKR,
    MIN_FEE_PKR,
    TEAMS_DOMAINS,
    TEAMS_LINK_MAX,
    VIDEO_DOMAINS,
    ZOOM_DOMAINS,
    BlockedSlot,
    BookingSettings,
    DayOff,
    Leave,
    LeaveLabel,
    MeetingProvider,
    Session,
    SessionLength,
    SessionStatus,
    Weekday,
    WorkingWindow,
)
from apps.appointments.selectors import (
    CALENDAR_MONTHS_AHEAD,
    CALENDAR_MONTHS_BACK,
    FREE_CANCELLATION,
    PSYCHOLOGIST_VIEWS,
    SlotStatus,
    calendar_bounds,
)
from apps.appointments.services import OUTCOMES
from apps.patients.selectors import get_patient_display_identity
from apps.payments.selectors import SessionPaymentStatus, session_payment_status
from apps.relationships.selectors import assigned_patient_ids
from core.serializers import (
    RejectUnknownFieldsMixin,
    free_text_field,
    https_url_field,
    whole_number_field,
)

MAX_WINDOWS = 21
TOO_MANY_WINDOWS = f"You can set at most {MAX_WINDOWS} windows."
JOIN_EARLY = timedelta(minutes=10)


def _provider_field(**kwargs):
    return serializers.ChoiceField(choices=MeetingProvider.choices, **kwargs)


class BookingSettingsWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    session_minutes = serializers.ChoiceField(
        choices=SessionLength.choices, required=False
    )
    fee_pkr = whole_number_field(
        "Session fee", MIN_FEE_PKR, MAX_FEE_PKR, required=False
    )
    video_link = https_url_field(
        "Video link",
        VIDEO_DOMAINS,
        required=False,
        allow_blank=True,
        help_text="Older single field: a Zoom or Google Meet link, saved under "
        "that provider, which becomes your default.",
    )
    default_provider = _provider_field(required=False)
    zoom_link = https_url_field(
        "Zoom link", ZOOM_DOMAINS, required=False, allow_blank=True
    )
    google_meet_link = https_url_field(
        "Google Meet link", GOOGLE_MEET_DOMAINS, required=False, allow_blank=True
    )
    teams_link = https_url_field(
        "Teams link",
        TEAMS_DOMAINS,
        url_max_length=TEAMS_LINK_MAX,
        required=False,
        allow_blank=True,
    )


class BookingSettingsSerializer(serializers.ModelSerializer):
    is_bookable = serializers.SerializerMethodField()
    not_bookable_reason = serializers.SerializerMethodField(
        help_text="null when bookable, else no_fee / no_video_link / no_working_hours."
    )
    video_link = serializers.SerializerMethodField(
        help_text='The saved link of your default provider ("" for Jitsi).'
    )
    zoom_link = serializers.CharField(read_only=True)
    google_meet_link = serializers.CharField(read_only=True)
    teams_link = serializers.CharField(read_only=True)
    zoom_automatic = serializers.SerializerMethodField(
        help_text="True when the server creates Zoom meetings itself."
    )

    class Meta:
        model = BookingSettings
        fields = [
            "session_minutes",
            "fee_pkr",
            "video_link",
            "default_provider",
            "zoom_link",
            "google_meet_link",
            "teams_link",
            "zoom_automatic",
            "is_bookable",
            "not_bookable_reason",
        ]
        read_only_fields = fields

    def get_video_link(self, obj) -> str:
        return meetings.saved_link(obj, obj.default_provider)

    def get_zoom_automatic(self, obj) -> bool:
        return meetings.zoom.is_configured()

    def get_not_bookable_reason(self, obj) -> str | None:
        return self.context["reason"]

    def get_is_bookable(self, obj) -> bool:
        return self.context["reason"] is None


class WindowSerializer(RejectUnknownFieldsMixin, serializers.ModelSerializer):
    weekday = serializers.ChoiceField(
        choices=Weekday.choices, help_text="0 = Monday … 6 = Sunday."
    )
    start_time = serializers.TimeField(format="%H:%M")
    end_time = serializers.TimeField(format="%H:%M")

    class Meta:
        model = WorkingWindow
        fields = ["weekday", "start_time", "end_time"]


class WorkingHoursSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    windows = serializers.ListField(
        child=WindowSerializer(),
        allow_empty=True,
        max_length=MAX_WINDOWS,
        error_messages={"max_length": TOO_MANY_WINDOWS},
        help_text="Wall-clock times in your profile timezone, quarter hours.",
    )
    timezone = serializers.CharField(read_only=True)


class DayOffWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    date = serializers.DateField(help_text="A day in your timezone.")


class DayOffSerializer(serializers.ModelSerializer):
    class Meta:
        model = DayOff
        fields = ["id", "date"]
        read_only_fields = fields


class StartsAtSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    starts_at = serializers.DateTimeField(
        help_text="One of the slot times from GET /slots/ (ISO 8601 with offset)."
    )


class ProposeSerializer(StartsAtSerializer):
    provider = _provider_field(required=False)


class SessionConfirmSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    provider = _provider_field(
        required=False, help_text="Default: your default_provider."
    )


class OutcomeSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    outcome = serializers.ChoiceField(choices=[(o.value, o.label) for o in OUTCOMES])


class FreeSlotsSerializer(serializers.Serializer):
    slots = serializers.ListField(child=serializers.DateTimeField())


class SlotsSerializer(serializers.Serializer):
    bookable = serializers.BooleanField()
    not_bookable_reason = serializers.CharField(allow_null=True)
    psychologist_timezone = serializers.CharField()
    session_minutes = serializers.IntegerField(allow_null=True)
    fee_pkr = serializers.IntegerField(allow_null=True)
    upcoming_sessions = serializers.IntegerField()
    max_upcoming_sessions = serializers.IntegerField()
    slots = serializers.ListField(child=serializers.DateTimeField())


_SESSION_FIELDS = [
    "id",
    "status",
    "starts_at",
    "ends_at",
    "duration_minutes",
    "fee_pkr",
    "requested_starts_at",
    "confirmed_at",
    "cancelled_at",
    "cancelled_by",
    "is_late_cancellation",
    "cancel_note",
    "created_at",
]


class _SessionBase(serializers.ModelSerializer):
    status = serializers.ChoiceField(
        choices=SessionStatus.choices,
        source="effective_status",
        read_only=True,
        help_text="A request or proposal past its start reads as expired.",
    )
    payment_status = serializers.SerializerMethodField()
    meeting_provider = serializers.SerializerMethodField(
        help_text="zoom / google_meet / teams / jitsi, null until chosen."
    )
    joinable_from = serializers.SerializerMethodField(
        help_text="10 minutes before the start; null unless confirmed."
    )

    def get_meeting_provider(self, obj) -> str | None:
        return obj.meeting_provider or None

    def get_joinable_from(self, obj) -> str | None:
        if obj.effective_status != SessionStatus.CONFIRMED:
            return None
        return serializers.DateTimeField().to_representation(obj.starts_at - JOIN_EARLY)

    @extend_schema_field(serializers.ChoiceField(choices=SessionPaymentStatus.CHOICES))
    def get_payment_status(self, obj):
        return session_payment_status(obj)


class PatientSessionSerializer(_SessionBase):
    psychologist = serializers.SerializerMethodField()
    video_link = serializers.SerializerMethodField(
        help_text="Only on confirmed sessions that are paid or need no online "
        "payment; null otherwise."
    )
    free_cancellation_until = serializers.SerializerMethodField()

    class Meta:
        model = Session
        fields = [
            *_SESSION_FIELDS,
            "payment_status",
            "psychologist",
            "video_link",
            "meeting_provider",
            "joinable_from",
            "free_cancellation_until",
        ]
        read_only_fields = fields

    @extend_schema_field(
        {
            "type": "object",
            "properties": {"id": {"type": "integer"}, "full_name": {"type": "string"}},
        }
    )
    def get_psychologist(self, obj):
        return {"id": obj.psychologist_id, "full_name": obj.psychologist.user.full_name}

    def get_video_link(self, obj) -> str | None:
        if obj.effective_status != SessionStatus.CONFIRMED:
            return None
        if obj.payment_required and (
            session_payment_status(obj) != SessionPaymentStatus.PAID
        ):
            return None
        return obj.meeting_link or None

    def get_free_cancellation_until(self, obj) -> str | None:
        if obj.effective_status != SessionStatus.CONFIRMED:
            return None
        return serializers.DateTimeField().to_representation(
            obj.starts_at - FREE_CANCELLATION
        )


class PsychologistSessionSerializer(_SessionBase):
    relationship_id = serializers.IntegerField(read_only=True)
    video_link = serializers.SerializerMethodField(
        help_text="The meeting link; only on confirmed sessions."
    )
    patient = serializers.SerializerMethodField(
        help_text="Real name while the patient is yours, else the pseudonym."
    )

    class Meta:
        model = Session
        fields = [
            *_SESSION_FIELDS,
            "payment_status",
            "relationship_id",
            "patient",
            "video_link",
            "meeting_provider",
            "joinable_from",
            "outcome_marked_at",
        ]
        read_only_fields = fields

    @extend_schema_field(
        {
            "type": "object",
            "properties": {
                "display_name": {"type": "string"},
                "is_real_name": {"type": "boolean"},
            },
        }
    )
    def get_patient(self, obj):
        viewer = self.context["request"].user
        # Once per response: every row of a list at once. A nested list has no
        # instance here; its caller passes `assigned_ids` in the context.
        rows = self.parent.instance if self.parent else [obj]
        if "assigned_ids" not in self.context and rows is not None:
            self.context["assigned_ids"] = assigned_patient_ids(
                viewer=viewer, patient_ids=[row.patient_id for row in rows]
            )
        return get_patient_display_identity(
            patient_profile=obj.patient,
            viewer=viewer,
            assigned_ids=self.context.get("assigned_ids"),
        )

    def get_video_link(self, obj) -> str | None:
        if obj.effective_status != SessionStatus.CONFIRMED:
            return None
        return obj.meeting_link or None


class PsychologistSessionQuerySerializer(serializers.Serializer):
    view = serializers.ChoiceField(
        choices=PSYCHOLOGIST_VIEWS, required=False, default="upcoming"
    )


class CancelSessionSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    note = free_text_field("Note", 2, 500, required=False, allow_blank=True)


# --- calendar -------------------------------------------------------------


class IntervalSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    start_time = serializers.TimeField(format="%H:%M")
    end_time = serializers.TimeField(format="%H:%M")


class DateOverrideSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    closed = serializers.BooleanField(required=False, default=False)
    intervals = serializers.ListField(
        child=IntervalSerializer(), required=False, allow_empty=True, max_length=3
    )

    def validate(self, attrs):
        if attrs["closed"] == bool(attrs.get("intervals")):
            raise serializers.ValidationError(
                {"intervals": ["Send either closed: true or at least one interval."]}
            )
        return attrs


class BlockedSlotWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField(
        required=False, help_text="Default: one session length after starts_at."
    )


class BlockedSlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = BlockedSlot
        fields = ["id", "starts_at", "ends_at", "kind"]
        read_only_fields = ["id", "starts_at", "ends_at", "kind"]


MAX_PATTERN_SLOTS = 112
MAX_PATTERN_WEEKS = 26


class SlotStatusSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    date = serializers.DateField()
    start_time = serializers.TimeField(format="%H:%M")
    end_time = serializers.TimeField(format="%H:%M")
    status = serializers.ChoiceField(choices=SlotStatus.SETTABLE)


class PatternSlotSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    weekday = serializers.ChoiceField(
        choices=Weekday.choices, help_text="0 = Monday … 6 = Sunday."
    )
    start_time = serializers.TimeField(format="%H:%M")
    end_time = serializers.TimeField(format="%H:%M")
    status = serializers.ChoiceField(choices=SlotStatus.SETTABLE)


class PatternSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    start_date = serializers.DateField()
    weeks = whole_number_field("Weeks", 1, MAX_PATTERN_WEEKS)
    slots = serializers.ListField(
        child=PatternSlotSerializer(),
        allow_empty=False,
        max_length=MAX_PATTERN_SLOTS,
        error_messages={
            "max_length": f"A pattern can have at most {MAX_PATTERN_SLOTS} ranges."
        },
    )


class PatternResultSerializer(serializers.Serializer):
    dates = serializers.ListField(child=serializers.DateField())


class LeaveWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    label = serializers.ChoiceField(choices=LeaveLabel.choices)


class LeaveSerializer(serializers.ModelSerializer):
    class Meta:
        model = Leave
        fields = ["id", "start_date", "end_date", "label"]
        read_only_fields = fields


class CalendarQuerySerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    def get_fields(self):
        # `from` is a Python keyword, so it can't be a class attribute.
        return {"from": serializers.DateField(), "to": serializers.DateField()}

    def validate(self, attrs):
        if attrs["to"] < attrs["from"]:
            raise serializers.ValidationError(
                {"to": ["The end date can't be before the start date."]}
            )
        earliest, latest = calendar_bounds(self.context["psychologist"])
        if attrs["from"] < earliest:
            raise serializers.ValidationError(
                {"from": [f"You can look back {CALENDAR_MONTHS_BACK} months."]}
            )
        if attrs["to"] > latest:
            raise serializers.ValidationError(
                {"to": [f"You can look {CALENDAR_MONTHS_AHEAD} months ahead."]}
            )
        return attrs


class CalendarSessionSerializer(serializers.ModelSerializer):
    status = serializers.CharField(source="effective_status")
    patient = serializers.SerializerMethodField()

    class Meta:
        model = Session
        fields = [
            "id",
            "status",
            "starts_at",
            "ends_at",
            "meeting_provider",
            "patient",
        ]

    @extend_schema_field(
        {
            "type": "object",
            "properties": {
                "display_name": {"type": "string"},
                "is_real_name": {"type": "boolean"},
            },
        }
    )
    def get_patient(self, obj):
        viewer = self.context["request"].user
        return get_patient_display_identity(
            patient_profile=obj.patient,
            viewer=viewer,
            assigned_ids=self.context.get("assigned_ids"),
        )


class CalendarIntervalSerializer(serializers.Serializer):
    start_time = serializers.CharField(help_text="HH:MM")
    end_time = serializers.CharField(help_text="HH:MM; 24:00 is midnight.")
    status = serializers.ChoiceField(choices=SlotStatus.CHOICES)
    session_id = serializers.IntegerField(allow_null=True, help_text="Set when booked.")


class CalendarLeaveSerializer(serializers.ModelSerializer):
    class Meta:
        model = Leave
        fields = ["id", "start_date", "end_date", "label"]


class CalendarDaySerializer(serializers.Serializer):
    date = serializers.DateField()
    source = serializers.ChoiceField(choices=["weekly", "override", "day_off"])
    leave = CalendarLeaveSerializer(allow_null=True)
    intervals = CalendarIntervalSerializer(many=True)
    open = IntervalSerializer(many=True)
    blocked = BlockedSlotSerializer(many=True)
    sessions = CalendarSessionSerializer(many=True)


class CalendarSerializer(serializers.Serializer):
    timezone = serializers.CharField()
    days = CalendarDaySerializer(many=True)
