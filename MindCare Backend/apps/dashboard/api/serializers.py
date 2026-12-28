from rest_framework import serializers

from apps.accounts.api.admin_serializers import OverviewSerializer
from apps.accounts.models import Role
from apps.appointments.api.serializers import (
    PatientSessionSerializer,
    PsychologistSessionSerializer,
)
from apps.journals.api.serializers import CheckInSerializer
from apps.recommendations.api.serializers import CarePlanListSerializer
from apps.rewards.api.serializers import RewardsSummarySerializer


class _CurrentPsychologist(serializers.Serializer):
    id = serializers.IntegerField()
    full_name = serializers.CharField()
    status = serializers.CharField(help_text="`pending` or `accepted`.")


class PatientHomeSerializer(serializers.Serializer):
    local_date = serializers.DateField()
    check_in = CheckInSerializer(allow_null=True)
    psychologist = _CurrentPsychologist(allow_null=True)
    upcoming_sessions = PatientSessionSerializer(many=True)
    care_plans = CarePlanListSerializer(many=True)
    rewards = serializers.SerializerMethodField()
    unread_messages = serializers.IntegerField()
    unread_notifications = serializers.IntegerField()

    def get_rewards(self, obj) -> RewardsSummarySerializer:
        """Only `{"enabled": false}` while the patient has rewards switched off."""
        data = obj["rewards"]
        if not data["enabled"]:
            return {"enabled": False}
        return RewardsSummarySerializer(data).data


class PsychologistTodaySerializer(serializers.Serializer):
    local_date = serializers.DateField()
    sessions = PsychologistSessionSerializer(many=True)
    session_requests = serializers.IntegerField()
    care_requests = serializers.IntegerField()
    current_patients = serializers.IntegerField()
    unread_messages = serializers.IntegerField()
    unread_notifications = serializers.IntegerField()


class _PendingApplication(serializers.Serializer):
    id = serializers.IntegerField()
    role = serializers.ChoiceField(choices=[Role.PSYCHOLOGIST, Role.NGO])
    full_name = serializers.CharField()
    organization_name = serializers.CharField(allow_null=True)
    submitted_at = serializers.DateTimeField()


class AdminDashboardSerializer(serializers.Serializer):
    overview = OverviewSerializer()
    pending_applications = _PendingApplication(many=True)
    open_content_cases = serializers.IntegerField()
