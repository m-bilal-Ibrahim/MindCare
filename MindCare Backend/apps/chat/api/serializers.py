"""DRF serializers for the AI chat API (6.7)."""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.api.admin_serializers import PartySerializer, party_summary
from apps.chat import selectors
from apps.chat.models import (
    MESSAGE_MAX,
    ChatMessage,
    ChatSafetyFlag,
    Conversation,
    FlagStatus,
    Safety,
    Tone,
)
from apps.emergency.api.serializers import (
    EmergencyResourcesSerializer,
    SOSRequestSerializer,
)
from core.serializers import (
    NormalizedCharField,
    RejectUnknownFieldsMixin,
    RejectUnknownQueryKeysMixin,
)
from core.validators import MessageTextValidator, normalize_multiline_text


class ChatNoticeSerializer(serializers.Serializer):
    version = serializers.CharField()
    text = serializers.CharField()
    accepted = serializers.BooleanField()
    accepted_at = serializers.DateTimeField(allow_null=True)


class ChatAcceptNoticeSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    version = serializers.CharField(max_length=20)


class ChatPreferencesSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    tone = serializers.ChoiceField(choices=Tone.choices)


class ChatWellnessLinkItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    title = serializers.CharField()
    kind = serializers.CharField()


class ChatActionSerializer(serializers.Serializer):
    """`type`: wellness, message_psychologist, find_psychologist, check_in,
    journal or sos. `category`/`note`/`items` only for wellness,
    `relationship_id` only for message_psychologist."""

    type = serializers.CharField()
    label = serializers.CharField()
    category = serializers.CharField(required=False)
    note = serializers.CharField(required=False)
    items = ChatWellnessLinkItemSerializer(many=True, required=False)
    relationship_id = serializers.IntegerField(required=False)


class ChatMessageSerializer(serializers.ModelSerializer):
    actions = serializers.SerializerMethodField()

    class Meta:
        model = ChatMessage
        fields = ["id", "role", "text", "safety", "actions", "answered", "created_at"]
        read_only_fields = fields

    @extend_schema_field(ChatActionSerializer(many=True))
    def get_actions(self, obj):
        if not obj.suggestions:
            return []
        actions = selectors.resolve_actions(
            patient_profile=self.context["patient_profile"],
            codes=obj.suggestions,
            relationship=self.context.get("relationship"),
        )
        return ChatActionSerializer(actions, many=True).data


class ChatConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Conversation
        fields = [
            "id",
            "status",
            "message_count",
            "created_at",
            "updated_at",
            "closed_at",
        ]
        read_only_fields = fields


class ChatConversationDetailSerializer(ChatConversationSerializer):
    messages = ChatMessageSerializer(many=True, read_only=True)

    class Meta(ChatConversationSerializer.Meta):
        fields = [*ChatConversationSerializer.Meta.fields, "messages"]
        read_only_fields = fields


class ChatSendMessageSerializer(RejectUnknownFieldsMixin, serializers.Serializer):
    text = NormalizedCharField(
        normaliser=normalize_multiline_text,
        validators=[MessageTextValidator("Message", MESSAGE_MAX)],
        error_messages={
            "blank": f"Message must be between 1 and {MESSAGE_MAX} characters.",
            "required": "Write a message.",
        },
    )


class ChatReplySerializer(serializers.Serializer):
    """The assistant's answer. `emergency` (the SOS screen's resources) only
    when `message.safety` is crisis."""

    conversation = ChatConversationSerializer()
    message = ChatMessageSerializer()
    emergency = EmergencyResourcesSerializer(allow_null=True)


class ChatUnavailableSerializer(serializers.Serializer):
    detail = serializers.CharField()
    message_id = serializers.IntegerField(allow_null=True)


class ChatSOSRequestSerializer(SOSRequestSerializer):
    pass


class AdminFlagQuerySerializer(RejectUnknownQueryKeysMixin, serializers.Serializer):
    level = serializers.ChoiceField(
        choices=[Safety.CONCERN, Safety.CRISIS], required=False, default=Safety.CRISIS
    )
    status = serializers.ChoiceField(choices=FlagStatus.choices, required=False)


class AdminFlagSerializer(serializers.ModelSerializer):
    """Content-free: no message text ever."""

    patient = serializers.SerializerMethodField()
    sos_event_id = serializers.IntegerField(allow_null=True)
    reviewed_by_id = serializers.IntegerField(allow_null=True)

    class Meta:
        model = ChatSafetyFlag
        fields = [
            "id",
            "level",
            "status",
            "created_at",
            "patient",
            "psychologist_notified",
            "sos_event_id",
            "reviewed_by_id",
            "reviewed_at",
        ]
        read_only_fields = fields

    def get_patient(self, obj) -> PartySerializer:
        return party_summary(obj.patient.user)


class AdminFlagDetailSerializer(AdminFlagSerializer):
    """Opening a flag reveals the patient (audited), for follow-up."""

    patient_email = serializers.EmailField(source="patient.user.email")
    patient_phone = serializers.CharField(
        source="patient.phone_number", allow_null=True
    )

    class Meta(AdminFlagSerializer.Meta):
        fields = [*AdminFlagSerializer.Meta.fields, "patient_email", "patient_phone"]
        read_only_fields = fields

    def get_patient(self, obj) -> PartySerializer:
        return party_summary(obj.patient.user, reveal_for=self.context["request"].user)
