"""DRF views for messaging. Thin: parse -> service/selector -> serialize.

Every conversation endpoint answers 404 to anyone who isn't allowed to open it
(admins, other psychologists, a former psychologist), and 403 when a patient
tries to write in a read-only conversation.
"""

from django.http import Http404
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.messaging import enquiries, selectors, services
from apps.messaging.api.serializers import (
    CareRequestResultSerializer,
    EnquiryDetailSerializer,
    EnquiryReplySerializer,
    EnquirySerializer,
    EnquiryStartSerializer,
    ConversationDetailSerializer,
    ConversationSerializer,
    CountSerializer,
    EmptyBodySerializer,
    MessagePageSerializer,
    MessageQuerySerializer,
    MessageSerializer,
    SendMessageSerializer,
)
from core.exceptions import DomainValidationError
from core.pagination import StandardPagination, list_response
from core.permissions import (
    IsApprovedPsychologist,
    IsPatient,
    IsPatientOrApprovedPsychologist,
    IsPsychologist,
)

NOT_FOUND = OpenApiResponse(description="Not a conversation you can open.")


class MessagingThrottle(UserRateThrottle):
    scope = "messaging"


class MessageSendThrottle(UserRateThrottle):
    """30 messages per user per 10 minutes. DRF only reads the unit's first
    letter, so "30/10m" is parsed here as a multiple of that unit."""

    scope = "messages"

    def parse_rate(self, rate):
        if rate is None:
            return (None, None)
        num, period = rate.split("/")
        digits = "".join(ch for ch in period if ch.isdigit())
        unit = period[len(digits)]
        seconds = {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]
        return (int(num), int(digits or 1) * seconds)


def _ip(request):
    return request.META.get("REMOTE_ADDR")


def _run(fn, **kwargs):
    try:
        return fn(**kwargs)
    except services.NotFound as exc:
        raise Http404 from exc
    except services.Forbidden as exc:
        raise PermissionDenied(exc.message) from exc
    except DomainValidationError as exc:
        raise ValidationError(exc.errors, code=exc.code) from exc


class MessagingView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [MessagingThrottle]


class ConversationListView(MessagingView):
    @extend_schema(
        responses={200: ConversationSerializer(many=True)},
        description="Your conversations, most recent first: the other party's "
        "name, last message time and unread count. Never any message text.",
    )
    def get(self, request):
        user = request.user
        return list_response(
            self,
            request,
            selectors.visible_conversations(user=user),
            lambda conversations: ConversationSerializer(
                selectors.conversation_summaries(
                    user=user, conversations=conversations
                ),
                many=True,
            ).data,
        )


class ConversationDetailView(MessagingView):
    @extend_schema(
        responses={200: ConversationDetailSerializer, 404: NOT_FOUND},
        description="One conversation, with the fixed `safety_notice` (messages "
        "aren't for emergencies; use SOS).",
    )
    def get(self, request, conversation_id):
        conversation = _run(
            selectors.get_conversation,
            user=request.user,
            conversation_id=conversation_id,
        )
        data = selectors.conversation_summary(
            user=request.user, conversation=conversation, detail=True
        )
        return Response(ConversationDetailSerializer(data).data)


class MessagesView(MessagingView):
    def get_throttles(self):
        if self.request.method == "POST":
            return [MessageSendThrottle(), MessagingThrottle()]
        return super().get_throttles()

    @extend_schema(
        parameters=[
            OpenApiParameter("before", int, description="Message id: older only."),
            OpenApiParameter("limit", int, description="1-50, default 30."),
        ],
        responses={200: MessagePageSerializer, 404: NOT_FOUND},
        description="Messages, newest first. Deleted ones have `body: null`.",
    )
    def get(self, request, conversation_id):
        query = MessageQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        conversation = _run(
            selectors.get_conversation,
            user=request.user,
            conversation_id=conversation_id,
        )
        rows, next_before = selectors.messages_page(
            conversation=conversation,
            before=query.validated_data.get("before"),
            limit=query.validated_data.get("limit"),
        )
        data = {
            "results": MessageSerializer(
                rows, many=True, context={"request": request}
            ).data,
            "next_before": next_before,
        }
        return Response(data)

    @extend_schema(
        request=SendMessageSerializer,
        responses={
            201: MessageSerializer,
            400: OpenApiResponse(description="Invalid message."),
            403: OpenApiResponse(description="Read-only: care has ended."),
            404: NOT_FOUND,
            429: OpenApiResponse(description="More than 30 messages in 10 minutes."),
        },
        description="Send a text message (1-2000 characters). The other side "
        "gets a notification without the text.",
    )
    def post(self, request, conversation_id):
        body = SendMessageSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        message = _run(
            services.send_message,
            user=request.user,
            conversation_id=conversation_id,
            body=body.validated_data["body"],
            ip=_ip(request),
        )
        return Response(
            MessageSerializer(message, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class MessageDetailView(MessagingView):
    @extend_schema(
        responses={
            204: None,
            400: OpenApiResponse(description="Older than 5 minutes, or deleted."),
            403: OpenApiResponse(description="Not your message."),
            404: NOT_FOUND,
        },
        description="Delete your own message within 5 minutes. It shows as "
        "'Message deleted'. Audited.",
    )
    def delete(self, request, conversation_id, message_id):
        _run(
            services.delete_message,
            user=request.user,
            conversation_id=conversation_id,
            message_id=message_id,
            ip=_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MarkReadView(MessagingView):
    @extend_schema(
        request=None,
        responses={200: CountSerializer, 404: NOT_FOUND},
        description="Mark every message from the other side as read. Returns how "
        "many were marked.",
    )
    def post(self, request, conversation_id):
        EmptyBodySerializer(data=request.data or {}).is_valid(raise_exception=True)
        count = _run(
            services.mark_read, user=request.user, conversation_id=conversation_id
        )
        return Response({"count": count})


class UnreadCountView(MessagingView):
    @extend_schema(
        responses={200: CountSerializer},
        description="Unread messages across all your conversations.",
    )
    def get(self, request):
        return Response({"count": selectors.total_unread(user=request.user)})


# --- enquiries -----------------------------------------------------------------

NO_ENQUIRY = OpenApiResponse(description="Not an enquiry you can open.")


class EnquirySendThrottle(UserRateThrottle):
    scope = "enquiry_send"


def _enquiry_run(fn, **kwargs):
    try:
        return fn(**kwargs)
    except enquiries.NotFound as exc:
        raise Http404 from exc
    except DomainValidationError as exc:
        raise ValidationError(exc.errors, code=exc.code) from exc


class EnquiryView(APIView):
    """Patients, and approved, active psychologists."""

    permission_classes = [IsAuthenticated, IsPatientOrApprovedPsychologist]
    throttle_classes = [MessagingThrottle]

    def get_throttles(self):
        if self.request.method == "POST":
            return [EnquirySendThrottle(), MessagingThrottle()]
        return super().get_throttles()

    def detail(self, enquiry, *, code=status.HTTP_200_OK):
        data = enquiries.card(user=self.request.user, enquiry=enquiry, detail=True)
        return Response(EnquiryDetailSerializer(data).data, status=code)


class EnquiriesView(EnquiryView):
    @extend_schema(
        responses={200: EnquirySerializer(many=True)},
        description="Your enquiries, most recent first. Never any message text.",
    )
    def get(self, request):
        paginator = StandardPagination()
        page = paginator.paginate_queryset(
            enquiries.enquiries_for(user=request.user), request, view=self
        )
        cards = [enquiries.card(user=request.user, enquiry=e) for e in page]
        return paginator.get_paginated_response(
            EnquirySerializer(cards, many=True).data
        )

    @extend_schema(
        request=EnquiryStartSerializer,
        responses={201: EnquiryDetailSerializer, 400: None, 403: None},
        description="Patients only: ask a psychologist with a public profile. "
        "Don't send medical details.",
    )
    def post(self, request):
        if request.user.role != Role.PATIENT:
            raise PermissionDenied("Only patients can start an enquiry.")
        body = EnquiryStartSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        enquiry = _enquiry_run(
            enquiries.start_enquiry,
            patient_user=request.user,
            psychologist_id=body.validated_data["psychologist"],
            body=body.validated_data["body"],
            ip=_ip(request),
        )
        return self.detail(enquiry, code=status.HTTP_201_CREATED)


class EnquiryDetailView(EnquiryView):
    @extend_schema(responses={200: EnquiryDetailSerializer, 404: NO_ENQUIRY})
    def get(self, request, enquiry_id):
        return self.detail(
            _enquiry_run(
                enquiries.get_enquiry, user=request.user, enquiry_id=enquiry_id
            )
        )


class EnquiryMessagesView(EnquiryView):
    @extend_schema(
        request=EnquiryReplySerializer,
        responses={201: EnquiryDetailSerializer, 400: None, 404: NO_ENQUIRY},
    )
    def post(self, request, enquiry_id):
        body = EnquiryReplySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        message = _enquiry_run(
            enquiries.send_enquiry_message,
            user=request.user,
            enquiry_id=enquiry_id,
            body=body.validated_data["body"],
            ip=_ip(request),
        )
        return self.detail(message.enquiry, code=status.HTTP_201_CREATED)


class _PsychologistEnquiryAction(EnquiryView):
    permission_classes = [IsAuthenticated, IsPsychologist, IsApprovedPsychologist]
    action_name = None  # the service function

    def act(self, request, enquiry_id):
        EmptyBodySerializer(data=request.data or {}).is_valid(raise_exception=True)
        return self.detail(
            _enquiry_run(
                getattr(enquiries, self.action_name),
                psychologist_user=request.user,
                enquiry_id=enquiry_id,
                ip=_ip(request),
            )
        )


class DeclineEnquiryView(_PsychologistEnquiryAction):
    action_name = "decline_enquiry"

    @extend_schema(
        request=None, responses={200: EnquiryDetailSerializer, 404: NO_ENQUIRY}
    )
    def post(self, request, enquiry_id):
        return self.act(request, enquiry_id)


class BlockEnquiryView(_PsychologistEnquiryAction):
    action_name = "block_enquiry"

    @extend_schema(
        request=None,
        responses={200: EnquiryDetailSerializer, 404: NO_ENQUIRY},
        description="No more enquiries or care requests from this patient.",
    )
    def post(self, request, enquiry_id):
        return self.act(request, enquiry_id)


class EnquiryCareRequestView(EnquiryView):
    permission_classes = [IsAuthenticated, IsPatient]

    @extend_schema(
        request=None,
        responses={201: CareRequestResultSerializer, 400: None, 404: NO_ENQUIRY},
        description="Send a care request to this psychologist (the same rules as "
        "POST /relationships/requests/).",
    )
    def post(self, request, enquiry_id):
        EmptyBodySerializer(data=request.data or {}).is_valid(raise_exception=True)
        rel = _enquiry_run(
            enquiries.request_care_from_enquiry,
            patient_user=request.user,
            enquiry_id=enquiry_id,
        )
        data = {
            "relationship_id": rel.pk,
            "status": rel.status,
            "expires_at": rel.expires_at,
        }
        return Response(
            CareRequestResultSerializer(data).data, status=status.HTTP_201_CREATED
        )
