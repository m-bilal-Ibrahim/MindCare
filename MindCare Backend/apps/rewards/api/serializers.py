"""Serializers for the rewards API (6.13). Output only, plus the settings body."""

from rest_framework import serializers

from apps.rewards.catalogue import Badge, PointEvent
from apps.rewards.selectors import VoucherState
from core.serializers import RejectUnknownFieldsMixin


class RewardsSummarySerializer(serializers.Serializer):
    enabled = serializers.BooleanField(
        help_text="False when the patient switched engagement off: show nothing else."
    )
    level = serializers.IntegerField(required=False)
    xp = serializers.IntegerField(required=False)
    level_start_xp = serializers.IntegerField(required=False)
    next_level = serializers.IntegerField(required=False, allow_null=True)
    next_level_xp = serializers.IntegerField(required=False, allow_null=True)
    xp_to_next = serializers.IntegerField(required=False)
    current_streak = serializers.IntegerField(required=False)
    longest_streak = serializers.IntegerField(required=False)
    active_today = serializers.BooleanField(required=False)
    points_today = serializers.IntegerField(required=False)
    daily_cap = serializers.IntegerField(
        required=False, help_text="Most points tasks and practices give per day."
    )
    daily_cap_left = serializers.IntegerField(required=False)
    badges_earned = serializers.IntegerField(required=False)
    badges_total = serializers.IntegerField(required=False)
    exercises_completed = serializers.IntegerField(
        required=False, help_text="Care-plan tasks marked done, all time."
    )
    vouchers_available = serializers.IntegerField(required=False)


class LevelSerializer(serializers.Serializer):
    level = serializers.IntegerField()
    xp_needed = serializers.IntegerField()


class PointEntrySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    event = serializers.ChoiceField(choices=PointEvent.choices)
    points = serializers.IntegerField()
    local_date = serializers.DateField()
    created_at = serializers.DateTimeField()


class BadgeSerializer(serializers.Serializer):
    code = serializers.ChoiceField(choices=Badge.choices)
    title = serializers.CharField()
    description = serializers.CharField()
    earned_at = serializers.DateTimeField(allow_null=True)


class VoucherSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    level = serializers.IntegerField(help_text="The level that unlocked it.")
    percent = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    expires_at = serializers.DateTimeField()
    state = serializers.ChoiceField(
        choices=[
            (VoucherState.AVAILABLE, "Can be used"),
            (VoucherState.IN_USE, "On a payment that is waiting"),
            (VoucherState.USED, "Used on a paid session"),
            (VoucherState.EXPIRED, "Expired"),
        ]
    )


class VouchersSerializer(serializers.Serializer):
    payments_available = serializers.BooleanField(
        help_text="False while online and manual payments are both off: vouchers "
        "can't be used yet."
    )
    vouchers = VoucherSerializer(many=True)


class SettingsSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    enabled = serializers.BooleanField()


class WellnessDoneSerializer(serializers.Serializer):
    points_awarded = serializers.IntegerField(
        help_text="0 when already done today, the daily cap is used up, or "
        "engagement is switched off."
    )
