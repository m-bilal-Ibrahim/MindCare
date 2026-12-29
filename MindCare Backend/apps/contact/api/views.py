from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from apps.contact import services
from apps.contact.api.serializers import (
    ContactMessageSerializer,
    ContactReplySerializer,
)
from core.exceptions import DomainValidationError

THANKS = "Thanks, we got your message."


class ContactRateThrottle(AnonRateThrottle):
    scope = "contact"


class ContactView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ContactRateThrottle]

    @extend_schema(
        request=ContactMessageSerializer,
        responses={201: ContactReplySerializer, 429: OpenApiResponse()},
        description="The public contact form. 5 an hour per IP.",
    )
    def post(self, request):
        body = ContactMessageSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = dict(body.validated_data)
        # A bot that filled the honeypot gets the same answer, and nothing kept.
        if not data.pop("website", ""):
            try:
                services.submit_contact_message(**data)
            except DomainValidationError as exc:
                raise ValidationError(exc.errors, code=exc.code) from exc
        return Response({"detail": THANKS}, status=status.HTTP_201_CREATED)
