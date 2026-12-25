"""DRF views for the AI chat API (6.7). Thin: parse -> service/selector ->
serialize. Patients only (the patient assistant, "Aida"); admins see
content-free safety flags. No psychologist or admin path to message text."""

from django.http import Http404
from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.accounts.api.admin_views import AdminAPIView
from apps.chat import selectors, services
from apps.chat.api.serializers import (
    ChatAcceptNoticeSerializer,
    AdminFlagDetailSerializer,
    AdminFlagQuerySerializer,
    AdminFlagSerializer,
    ChatSOSRequestSerializer,
    ChatConversationDetailSerializer,
    ChatConversationSerializer,
    ChatNoticeSerializer,
    ChatPreferencesSerializer,
    ChatReplySerializer,
    ChatSendMessageSerializer,
    ChatUnavailableSerializer,
)
from apps.chat.models import NOTICE_VERSION, Safety
from apps.emergency.api.serializers import SOSResponseSerializer
from apps.emergency.selectors import emergency_resources
from core.exceptions import DomainValidationError
from core.pagination import StandardPagination
from core.permissions import IsPatient


class _MultiUnitThrottle(UserRateThrottle):
    """Reads "N/<k><unit>" (e.g. "20/10m"); DRF alone only reads the unit's
    first letter."""

    def parse_rate(self, rate):
        if rate is None:
            return (None, None)
        num, period = rate.split("/")
        digits = "".join(ch for ch in period if ch.isdigit())
        unit = period[len(digits)]
        seconds = {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]
        return (int(num), int(digits or 1) * seconds)


class ChatThrottle(UserRateThrottle):
    scope = "chat"


class ChatMessageThrottle(_MultiUnitThrottle):
    scope = "chat_messages"  # 20 per 10 minutes


class ChatDailyThrottle(UserRateThrottle):
    scope = "chat_daily"  # 100 a day


NOTICE_CONFLICT = OpenApiResponse(
    description='The chat notice must be accepted first: `{"detail": "...", '
    '"code": "notice_required"}`.'
)
UNAVAILABLE = OpenApiResponse(
    response=ChatUnavailableSerializer,
    description="The AI service couldn't answer. Your message is kept "
    "(`message_id`, `answered: false`); call `retry/` to ask again.",
)


def _ip(request):
    return request.META.get("REMOTE_ADDR")


def _domain(exc):
    return ValidationError(exc.errors, code=exc.code)


def _notice_required():
    return Response(
        {"detail": services.NOTICE_REQUIRED, "code": "notice_required"},
        status=status.HTTP_409_CONFLICT,
    )


def _context(request):
    profile = request.user.patient_profile
    return {
        "patient_profile": profile,
        "relationship": selectors.current_relationship(patient_profile=profile),
    }


class PatientView(APIView):
    permission_classes = [IsAuthenticated, IsPatient]
    throttle_classes = [ChatThrottle]


class NoticeView(PatientView):
    def _payload(self, profile):
        obj = services.chat_settings_for(profile)
        accepted = obj.notice_version == NOTICE_VERSION
        return ChatNoticeSerializer(
            {
                "version": NOTICE_VERSION,
                "text": services.NOTICE_TEXT,
                "accepted": accepted,
                "accepted_at": obj.notice_accepted_at if accepted else None,
            }
        ).data

    @extend_schema(
        responses={200: ChatNoticeSerializer},
        description="The one-time notice shown before the first message. "
        "`accepted` is false again when the wording (version) changes.",
    )
    def get(self, request):
        return Response(self._payload(request.user.patient_profile))

    @extend_schema(
        request=ChatAcceptNoticeSerializer,
        responses={
            200: ChatNoticeSerializer,
            400: OpenApiResponse(description="Not the current version."),
        },
        examples=[OpenApiExample("Accept", value={"version": NOTICE_VERSION})],
        description="Accept the notice shown (send its `version`).",
    )
    def post(self, request):
        body = ChatAcceptNoticeSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            services.accept_notice(
                patient_profile=request.user.patient_profile,
                version=body.validated_data["version"],
            )
        except DomainValidationError as exc:
            raise _domain(exc) from exc
        return Response(self._payload(request.user.patient_profile))


class PreferencesView(PatientView):
    @extend_schema(responses={200: ChatPreferencesSerializer})
    def get(self, request):
        obj = services.chat_settings_for(request.user.patient_profile)
        return Response(ChatPreferencesSerializer({"tone": obj.tone}).data)

    @extend_schema(
        request=ChatPreferencesSerializer,
        responses={200: ChatPreferencesSerializer},
        description="Aida's tone. Style only: safety messages never change.",
    )
    def put(self, request):
        body = ChatPreferencesSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        obj = services.set_tone(
            patient_profile=request.user.patient_profile,
            tone=body.validated_data["tone"],
        )
        return Response(ChatPreferencesSerializer({"tone": obj.tone}).data)


class ConversationsView(PatientView):
    @extend_schema(
        responses={200: ChatConversationSerializer(many=True)},
        description="Your conversations, newest first, paginated. Each is "
        "deleted 30 days after its last message.",
    )
    def get(self, request):
        rows = selectors.conversations_for(patient_profile=request.user.patient_profile)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        return paginator.get_paginated_response(
            ChatConversationSerializer(page, many=True).data
        )

    @extend_schema(
        request=None,
        responses={
            201: ChatConversationSerializer,
            400: OpenApiResponse(description="5 conversations a day already."),
            409: NOTICE_CONFLICT,
        },
        description="Start a new conversation. Closes the open one, if any.",
    )
    def post(self, request):
        try:
            conversation = services.start_conversation(
                patient_profile=request.user.patient_profile, ip=_ip(request)
            )
        except services.NoticeRequired:
            return _notice_required()
        except DomainValidationError as exc:
            raise _domain(exc) from exc
        return Response(
            ChatConversationSerializer(conversation).data,
            status=status.HTTP_201_CREATED,
        )


class ConversationDetailView(PatientView):
    @extend_schema(responses={200: ChatConversationDetailSerializer, 404: None})
    def get(self, request, conversation_id):
        conversation = selectors.conversation_for(
            patient_profile=request.user.patient_profile,
            conversation_id=conversation_id,
        )
        if conversation is None:
            raise Http404
        return Response(
            ChatConversationDetailSerializer(
                conversation, context=_context(request)
            ).data
        )

    @extend_schema(responses={204: None, 404: None})
    def delete(self, request, conversation_id):
        try:
            services.delete_conversation(
                patient_profile=request.user.patient_profile,
                conversation_id=conversation_id,
                ip=_ip(request),
            )
        except services.NotFound as exc:
            raise Http404 from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


class CloseConversationView(PatientView):
    @extend_schema(
        request=None,
        responses={200: ChatConversationSerializer, 404: None},
        description='"End chat".',
    )
    def post(self, request, conversation_id):
        try:
            conversation = services.close_conversation(
                patient_profile=request.user.patient_profile,
                conversation_id=conversation_id,
                ip=_ip(request),
            )
        except services.NotFound as exc:
            raise Http404 from exc
        return Response(ChatConversationSerializer(conversation).data)


def _reply_response(request, conversation, message):
    payload = {
        "conversation": conversation,
        "message": message,
        "emergency": (
            emergency_resources(patient_profile=request.user.patient_profile)
            if message.safety == Safety.CRISIS
            else None
        ),
    }
    return Response(
        ChatReplySerializer(payload, context=_context(request)).data,
        status=status.HTTP_201_CREATED,
    )


def _unavailable(exc):
    return Response(
        ChatUnavailableSerializer(
            {"detail": services.AI_UNAVAILABLE, "message_id": exc.message_id}
        ).data,
        status=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


class SendMessageView(PatientView):
    throttle_classes = [ChatThrottle, ChatMessageThrottle, ChatDailyThrottle]

    @extend_schema(
        request=ChatSendMessageSerializer,
        responses={
            201: ChatReplySerializer,
            400: OpenApiResponse(
                description="Invalid text, conversation ended, or the last "
                "message is still unanswered."
            ),
            404: None,
            409: NOTICE_CONFLICT,
            429: OpenApiResponse(description="20 per 10 minutes or 100 a day."),
            503: UNAVAILABLE,
        },
        examples=[OpenApiExample("Message", value={"text": "I can't sleep."})],
        description="Send a message and get Aida's reply (can take up to a "
        "minute while the AI wakes up). On `safety: crisis` the reply is a fixed "
        "safety message and `emergency` holds the SOS resources; Aida never "
        "presses SOS for you.",
    )
    def post(self, request, conversation_id):
        body = ChatSendMessageSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            conversation, message = services.send_message(
                patient_profile=request.user.patient_profile,
                conversation_id=conversation_id,
                text=body.validated_data["text"],
                ip=_ip(request),
            )
        except services.NoticeRequired:
            return _notice_required()
        except services.NotFound as exc:
            raise Http404 from exc
        except DomainValidationError as exc:
            raise _domain(exc) from exc
        except services.AIChatUnavailable as exc:
            return _unavailable(exc)
        return _reply_response(request, conversation, message)


class RetryView(SendMessageView):
    @extend_schema(
        request=None,
        responses={
            201: ChatReplySerializer,
            400: OpenApiResponse(description="Nothing unanswered, or ended."),
            404: None,
            409: NOTICE_CONFLICT,
            503: UNAVAILABLE,
        },
        description="Ask Aida again for your unanswered message (after a 503).",
    )
    def post(self, request, conversation_id):
        try:
            conversation, message = services.retry_message(
                patient_profile=request.user.patient_profile,
                conversation_id=conversation_id,
                ip=_ip(request),
            )
        except services.NoticeRequired:
            return _notice_required()
        except services.NotFound as exc:
            raise Http404 from exc
        except DomainValidationError as exc:
            raise _domain(exc) from exc
        except services.AIChatUnavailable as exc:
            return _unavailable(exc)
        return _reply_response(request, conversation, message)


class ChatSOSView(APIView):
    """Never throttled, like the SOS button."""

    permission_classes = [IsAuthenticated, IsPatient]
    throttle_classes = []

    @extend_schema(
        request=ChatSOSRequestSerializer,
        responses={201: SOSResponseSerializer, 404: None},
        description="Press SOS from a chat safety card: exactly the normal SOS "
        "(`POST /emergency/sos/`), linked to this chat's safety flag.",
    )
    def post(self, request, conversation_id):
        body = ChatSOSRequestSerializer(data=request.data)
        data = body.validated_data if body.is_valid() else {}
        try:
            event, resources = services.press_sos_from_chat(
                patient_profile=request.user.patient_profile,
                conversation_id=conversation_id,
                latitude=data.get("latitude"),
                longitude=data.get("longitude"),
            )
        except services.NotFound as exc:
            raise Http404 from exc
        return Response(
            SOSResponseSerializer({**resources, "alert": event}).data,
            status=status.HTTP_201_CREATED,
        )


class AdminFlagsView(AdminAPIView):
    @extend_schema(
        parameters=[AdminFlagQuerySerializer],
        responses={200: AdminFlagSerializer(many=True)},
        description="Chat safety flags (crisis by default), paginated, no "
        "message text. `status=open` lists the oldest first. Private patients "
        "appear by pseudonym.",
    )
    def get(self, request):
        query = AdminFlagQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        flags = selectors.flags_for_admin(**query.validated_data)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(flags, request, view=self)
        return paginator.get_paginated_response(
            AdminFlagSerializer(page, many=True).data
        )


class AdminFlagDetailView(AdminAPIView):
    @extend_schema(
        responses={200: AdminFlagDetailSerializer, 404: None},
        description="Opening a flag is audited, and so is revealing a private "
        "patient's identity.",
    )
    def get(self, request, flag_id):
        try:
            flag = services.read_flag_for_admin(
                admin=request.user, flag_id=flag_id, ip=_ip(request)
            )
        except services.NotFound as exc:
            raise Http404 from exc
        return Response(
            AdminFlagDetailSerializer(flag, context={"request": request}).data
        )


class AdminFlagReviewView(AdminAPIView):
    @extend_schema(
        request=None,
        responses={200: AdminFlagDetailSerializer, 404: None},
        description="Mark a flag as followed up.",
    )
    def post(self, request, flag_id):
        try:
            flag = services.review_flag(admin=request.user, flag_id=flag_id)
        except services.NotFound as exc:
            raise Http404 from exc
        return Response(
            AdminFlagDetailSerializer(flag, context={"request": request}).data
        )
