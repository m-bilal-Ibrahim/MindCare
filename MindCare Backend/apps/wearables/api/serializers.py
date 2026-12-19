"""DRF serializers for the wearables API (6.5)."""

from rest_framework import serializers

from apps.wearables.models import (
    SLEEP_GOAL_MAX,
    SLEEP_GOAL_MIN,
    STEPS_GOAL_MAX,
    STEPS_GOAL_MIN,
    GoalSource,
)
from apps.wearables.selectors import SUMMARY_WINDOWS
from apps.wearables.services import MAX_SAMPLES, SLEEP_HOURS_MAX
from core.serializers import (
    RejectUnknownFieldsMixin,
    number_field,
    whole_number_field,
)

SAMPLES_MESSAGE = f"Send between 1 and {MAX_SAMPLES} samples."


class SensorConsentSerializer(serializers.Serializer):
    granted = serializers.BooleanField()
    version = serializers.CharField(
        allow_blank=True, help_text="The version you agreed to, if any."
    )
    granted_at = serializers.DateTimeField(allow_null=True)
    current_version = serializers.CharField()
    text = serializers.CharField()


class SensorConsentWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    granted = serializers.BooleanField()
    version = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True,
        help_text="Required when granting: `current_version` from GET.",
    )


class DeviceSerializer(serializers.Serializer):
    device_id = serializers.CharField(source="identifier")
    name = serializers.CharField()
    firmware_version = serializers.CharField()
    battery_percent = serializers.IntegerField(allow_null=True)
    paired_at = serializers.DateTimeField()
    last_synced_at = serializers.DateTimeField(allow_null=True)


class DeviceWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    device_id = serializers.CharField(
        max_length=64, help_text="The band's Bluetooth address or serial number."
    )
    name = serializers.CharField(max_length=40, required=False, allow_blank=True)
    firmware_version = serializers.CharField(
        max_length=20, required=False, allow_blank=True
    )


class ReadingsSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    device_id = serializers.CharField(max_length=64)
    battery_percent = whole_number_field("Battery", 0, 100, required=False)
    firmware_version = serializers.CharField(
        max_length=20, required=False, allow_blank=True
    )
    samples = serializers.ListField(
        child=serializers.JSONField(),
        allow_empty=False,
        max_length=MAX_SAMPLES,
        error_messages={"empty": SAMPLES_MESSAGE, "max_length": SAMPLES_MESSAGE},
        help_text='One per minute: {"at": ISO date-time with offset, '
        '"heart_rate": 30-220, "breathing_rate": 5-60, "steps": 0-300 in that '
        "minute}. `at` and at least one value are required.",
    )


class RejectedSampleSerializer(serializers.Serializer):
    index = serializers.IntegerField()
    errors = serializers.DictField(child=serializers.ListField())


class IngestResultSerializer(serializers.Serializer):
    accepted = serializers.IntegerField()
    duplicates = serializers.IntegerField()
    rejected = RejectedSampleSerializer(many=True)


class SensorSampleSerializer(serializers.Serializer):
    at = serializers.DateTimeField()
    heart_rate = serializers.IntegerField(allow_null=True)
    breathing_rate = serializers.IntegerField(allow_null=True)
    steps = serializers.IntegerField(allow_null=True)


class SensorLatestSerializer(serializers.Serializer):
    sample = SensorSampleSerializer(allow_null=True)
    steps_today = serializers.IntegerField(allow_null=True)
    device = DeviceSerializer(allow_null=True)


class SensorPsychologistLatestSerializer(serializers.Serializer):
    shared = serializers.BooleanField(
        help_text="false: the patient hasn't turned sharing on; no data."
    )
    sample = SensorSampleSerializer(allow_null=True)
    steps_today = serializers.IntegerField(allow_null=True)
    last_synced_at = serializers.DateTimeField(allow_null=True)


class DaySamplesSerializer(serializers.Serializer):
    shared = serializers.BooleanField(required=False)
    date = serializers.DateField()
    samples = SensorSampleSerializer(many=True)


class SensorRangeSerializer(serializers.Serializer):
    average = serializers.IntegerField()
    min = serializers.IntegerField()
    max = serializers.IntegerField()


class SensorDaySummarySerializer(serializers.Serializer):
    date = serializers.DateField()
    worn_minutes = serializers.IntegerField()
    steps = serializers.IntegerField()
    heart_rate = SensorRangeSerializer(allow_null=True)
    breathing_rate = SensorRangeSerializer(allow_null=True)
    resting_heart_rate = serializers.IntegerField(
        allow_null=True, help_text="Average over minutes with no steps."
    )
    resting_breathing_rate = serializers.IntegerField(allow_null=True)


class SleepSerializer(serializers.Serializer):
    date = serializers.DateField()
    hours = serializers.FloatField()


class SensorTotalsSerializer(serializers.Serializer):
    days_with_data = serializers.IntegerField()
    worn_minutes = serializers.IntegerField()
    steps_total = serializers.IntegerField()
    average_daily_steps = serializers.IntegerField(allow_null=True)
    resting_heart_rate = serializers.IntegerField(allow_null=True)
    resting_breathing_rate = serializers.IntegerField(allow_null=True)
    nights_logged = serializers.IntegerField()
    average_sleep_hours = serializers.FloatField(allow_null=True)


class SensorSummarySerializer(serializers.Serializer):
    shared = serializers.BooleanField(required=False)
    start = serializers.DateField()
    end = serializers.DateField()
    days = SensorDaySummarySerializer(many=True)
    sleep = SleepSerializer(many=True)
    totals = SensorTotalsSerializer()


class SensorSummaryQuerySerializer(serializers.Serializer):
    days = serializers.ChoiceField(
        choices=list(SUMMARY_WINDOWS), required=False, default=30
    )


class SleepWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    hours = number_field("Sleep hours", 0, SLEEP_HOURS_MAX)
    date = serializers.DateField(
        required=False,
        help_text="The morning you woke up; default today, up to 7 days back.",
    )


class SensorGoalValueSerializer(serializers.Serializer):
    value = serializers.FloatField()
    set_by = serializers.ChoiceField(choices=GoalSource.choices)


class SensorGoalsSerializer(serializers.Serializer):
    daily_steps = SensorGoalValueSerializer(allow_null=True)
    sleep_hours = SensorGoalValueSerializer(allow_null=True)


class SensorGoalsWriteSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    daily_steps = whole_number_field(
        "Daily step goal",
        STEPS_GOAL_MIN,
        STEPS_GOAL_MAX,
        required=False,
        allow_null=True,
    )
    sleep_hours = number_field(
        "Sleep goal", SLEEP_GOAL_MIN, SLEEP_GOAL_MAX, required=False, allow_null=True
    )

    def validate_sleep_hours(self, value):
        return None if value is None else round(value, 1)


class SuggestedItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    summary = serializers.CharField()
    kind = serializers.CharField()
    category = serializers.CharField()
    duration_minutes = serializers.IntegerField(allow_null=True)


class SensorSuggestionSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=["activity", "sleep"])
    items = SuggestedItemSerializer(many=True)


class SensorSuggestionsSerializer(serializers.Serializer):
    note = serializers.CharField()
    suggestions = SensorSuggestionSerializer(many=True)


class AiPrefillSerializer(serializers.Serializer):
    """Keys match the AI-draft form (POST .../ai-drafts/)."""

    shared = serializers.BooleanField()
    days_with_data = serializers.IntegerField()
    nights_logged = serializers.IntegerField()

    def get_fields(self):
        fields = super().get_fields()
        fields["Heart Rate (bpm)"] = serializers.IntegerField(allow_null=True)
        fields["Breathing Rate (breaths/min)"] = serializers.IntegerField(
            allow_null=True
        )
        fields["Sleep Hours"] = serializers.FloatField(allow_null=True)
        return fields
