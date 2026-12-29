"""DRF views for the accounts API.

Views stay thin: parse the request, delegate to services.py (writes) or
selectors.py (reads), then serialize the result. No business logic here.
"""

import json

from django.conf import settings
from django.http import Http404
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.exceptions import ParseError, Throttled, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.accounts import selectors, services
from apps.accounts.api.serializers import (
    ActivateAdminSerializer,
    MindCareTokenObtainPairSerializer,
    PasswordResetMessageSerializer,
    PasswordChangeSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    TokenPairSerializer,
    RegisterMultipartDoc,
    RegisterRequestDoc,
    RegisterResponseDoc,
    RegisterSerializer,
    SignupCodeRequestSerializer,
    SignupCodeVerifySerializer,
    registration_response_data,
    token_pair,
)
from apps.accounts.models import ApprovalStatus, Role
from apps.psychologists.api.serializers import CredentialDocumentsSerializer
from core.exceptions import DomainValidationError


class RegisterRateThrottle(AnonRateThrottle):
    scope = "register"


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [RegisterRateThrottle]

    @extend_schema(
        request={
            "application/json": RegisterRequestDoc,
            "multipart/form-data": RegisterMultipartDoc,
        },
        responses={201: RegisterResponseDoc},
        description=(
            "JSON for every role. A psychologist may instead send "
            "multipart/form-data: a `data` part holding the same JSON body, plus "
            "`license_document`, `degree_document` and up to 3 `other_documents` "
            "(PDF, JPG or PNG, 5 MB each, checked by content). The license and "
            "degree become required when the server sets REQUIRE_CREDENTIAL_DOCS."
        ),
    )
    def post(self, request):
        payload, files = _split_register_request(request)
        serializer = RegisterSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        documents = _validated_documents(data["role"], files)
        try:
            signup_code = (
                services.check_signup_code(
                    email=data["email"], code=data.get("email_code", "")
                )
                if settings.REQUIRE_SIGNUP_EMAIL_CODE
                else None
            )
            user = services.register_user(
                email=data["email"],
                password=data["password"],
                full_name=data["full_name"],
                role=data["role"],
                is_adult_confirmed=data["is_adult_confirmed"],
                profile_data=data["profile"],
                credential_documents=documents,
                signup_code=signup_code,
            )
        except services.InvalidSignupCode as exc:
            raise ValidationError({"email_code": [VERIFY_AGAIN]}) from exc
        except services.DuplicateEmailError as exc:
            raise ValidationError({"email": str(exc)}) from exc
        except DomainValidationError as exc:
            errors = (
                exc.errors
                if "is_adult_confirmed" in exc.errors
                else {"profile": exc.errors}
            )
            raise ValidationError(errors, code=exc.code) from exc
        return Response(
            registration_response_data(user), status=status.HTTP_201_CREATED
        )


VERIFY_AGAIN = "Verify your email again."


class SignupCodeThrottle(AnonRateThrottle):
    scope = "email_code"


class SignupCodeVerifyThrottle(AnonRateThrottle):
    scope = "email_code_verify"


class _SignupCodeView(APIView):
    """404 while the code is switched off: the Web then skips its code step."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def initial(self, request, *args, **kwargs):
        if not settings.REQUIRE_SIGNUP_EMAIL_CODE:
            raise Http404
        super().initial(request, *args, **kwargs)


class SignupCodeView(_SignupCodeView):
    throttle_classes = [SignupCodeThrottle]

    @extend_schema(
        request=SignupCodeRequestSerializer,
        responses={
            200: inline_serializer(
                "SignupCodeSent",
                {
                    "detail": serializers.CharField(),
                    "resend_in": serializers.IntegerField(),
                },
            ),
            400: OpenApiResponse(description="Invalid or refused email."),
            404: OpenApiResponse(description="The code is switched off."),
            429: OpenApiResponse(description="3 codes an hour per email."),
        },
    )
    def post(self, request):
        body = SignupCodeRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            services.request_signup_code(email=body.validated_data["email"])
        except services.TooManySignupCodes as exc:
            raise Throttled(wait=3600) from exc
        return Response(
            {
                "detail": "We sent a code to your email.",
                "resend_in": services.SIGNUP_CODE_RESEND_SECONDS,
            }
        )


class SignupCodeVerifyView(_SignupCodeView):
    throttle_classes = [SignupCodeVerifyThrottle]

    @extend_schema(
        request=SignupCodeVerifySerializer,
        responses={
            200: inline_serializer(
                "SignupCodeVerified", {"verified": serializers.BooleanField()}
            ),
            400: OpenApiResponse(description="Wrong or expired code."),
            404: OpenApiResponse(description="The code is switched off."),
        },
        description="Check a code without using it up.",
    )
    def post(self, request):
        body = SignupCodeVerifySerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            services.check_signup_code(**body.validated_data)
        except services.InvalidSignupCode as exc:
            raise ValidationError({"code": [services.INVALID_SIGNUP_CODE]}) from exc
        return Response({"verified": True})


MALFORMED_DATA_PART = "Send the registration details as JSON in the 'data' field."


def _split_register_request(request):
    """JSON body as-is; multipart: the JSON `data` part plus the uploaded files."""
    if not request.content_type.startswith("multipart/form-data"):
        return request.data, {}
    try:
        payload = json.loads(request.data.get("data", ""))
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise ValidationError({"data": [MALFORMED_DATA_PART]})
    return payload, request.FILES


def _validated_documents(role, files):
    """Psychologists may send their credential files (required only when
    REQUIRE_CREDENTIAL_DOCS is on); other roles may not send any. Returns
    DocumentKind -> [CheckedUpload] or None."""
    if role != Role.PSYCHOLOGIST:
        if files:
            raise ValidationError({key: ["This field can't be set."] for key in files})
        return None
    documents = CredentialDocumentsSerializer(data=files)
    documents.is_valid(raise_exception=True)
    return documents.to_documents()


class LoginRateThrottle(AnonRateThrottle):
    scope = "login"


class LoginView(TokenObtainPairView):
    serializer_class = MindCareTokenObtainPairSerializer
    throttle_classes = [LoginRateThrottle]
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(responses={200: TokenPairSerializer})
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class RefreshView(TokenRefreshView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request, *args, **kwargs):
        refresh_token = request.data.get("refresh")
        user = (
            selectors.get_user_from_refresh_token(refresh_token)
            if refresh_token
            else None
        )

        if user is not None and (
            not user.is_active or user.approval_status != ApprovalStatus.APPROVED
        ):
            return Response(
                {"detail": "This account is no longer authorized to refresh tokens."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        response = super().post(request, *args, **kwargs)

        if response.status_code == status.HTTP_200_OK and user is not None:
            services.record_token_refresh(user=user, ip=request.META.get("REMOTE_ADDR"))
        return response


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=inline_serializer(
            "LogoutRequest", {"refresh": serializers.CharField()}
        ),
        responses={205: None},
    )
    def post(self, request):
        refresh_token = request.data.get("refresh")
        if not refresh_token:
            raise ParseError("refresh token is required")
        try:
            token = RefreshToken(refresh_token)
        except TokenError as exc:
            raise ParseError("invalid or already-blacklisted token") from exc

        try:
            token_user_id = int(token["user_id"])
        except (KeyError, ValueError, TypeError) as exc:
            raise ParseError("invalid token format") from exc

        if token_user_id != request.user.id:
            raise ParseError("refresh token does not belong to the authenticated user")

        token.blacklist()
        services.record_logout(user=request.user, ip=request.META.get("REMOTE_ADDR"))
        return Response(status=status.HTTP_205_RESET_CONTENT)


class PasswordChangeRateThrottle(UserRateThrottle):
    scope = "password_change"


class PasswordChangeView(APIView):
    """Any signed-in user changes their own password. Every other session is
    signed out; this device gets a fresh token pair."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [PasswordChangeRateThrottle]

    @extend_schema(
        request=PasswordChangeSerializer,
        responses={200: TokenPairSerializer},
        description=(
            "Checks the current password and Django's password rules for the new "
            "one. On success every refresh token is revoked (all devices) and a "
            "new pair is returned for this device; must_change_password is "
            "cleared."
        ),
    )
    def post(self, request):
        body = PasswordChangeSerializer(data=request.data, context={"request": request})
        body.is_valid(raise_exception=True)
        try:
            user = services.change_password(
                user=request.user,
                current_password=body.validated_data["current_password"],
                new_password=body.validated_data["new_password"],
                ip=request.META.get("REMOTE_ADDR"),
            )
        except services.WrongCurrentPassword as exc:
            raise ValidationError(
                {"current_password": ["Your current password is incorrect."]}
            ) from exc
        except DomainValidationError as exc:
            raise ValidationError(exc.errors, code=exc.code) from exc
        return Response(token_pair(user))


class PasswordResetRateThrottle(AnonRateThrottle):
    scope = "password_reset"


class PasswordResetConfirmRateThrottle(AnonRateThrottle):
    scope = "password_reset_confirm"


class AdminActivateRateThrottle(AnonRateThrottle):
    scope = "admin_activate"


class ActivateAdminView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AdminActivateRateThrottle]

    @extend_schema(
        request=ActivateAdminSerializer,
        responses={200: PasswordResetMessageSerializer},
        description=(
            "A new admin sets their password with the token from the invite link "
            "(one use, 48 hours). Then they sign in as usual."
        ),
    )
    def post(self, request):
        body = ActivateAdminSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            services.activate_admin_account(
                ip=request.META.get("REMOTE_ADDR"), **body.validated_data
            )
        except services.InvalidInvite as exc:
            raise ValidationError({"token": [services.INVALID_INVITE]}) from exc
        except DomainValidationError as exc:
            raise ValidationError(exc.errors, code=exc.code) from exc
        return Response({"detail": "Your password is set. You can sign in now."})


RESET_REQUESTED_MESSAGE = (
    "If an account exists for that email, we've sent a 6-digit code to it. "
    "It works for 15 minutes."
)


class PasswordResetRequestView(APIView):
    """Always the same 200, whether or not the email has an account."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordResetRateThrottle]

    @extend_schema(
        request=PasswordResetRequestSerializer,
        responses={200: PasswordResetMessageSerializer},
        description=(
            "Emails a 6-digit code (15 minutes, 5 tries) to an active account. "
            "The answer is the same for unknown, deactivated or rejected emails. "
            "5 requests an hour per address; 3 codes an hour per account (a new "
            "code replaces the previous one)."
        ),
    )
    def post(self, request):
        body = PasswordResetRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        services.request_password_reset(
            email=body.validated_data["email"], ip=request.META.get("REMOTE_ADDR")
        )
        return Response({"detail": RESET_REQUESTED_MESSAGE})


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordResetConfirmRateThrottle]

    @extend_schema(
        request=PasswordResetConfirmSerializer,
        responses={200: PasswordResetMessageSerializer},
        description=(
            "Sets the new password. Every session on every device is signed out, "
            "so the client sends the person to sign in again. A wrong, expired or "
            "used code, or an unknown email, all get the same `code` error."
        ),
    )
    def post(self, request):
        body = PasswordResetConfirmSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            services.confirm_password_reset(
                email=body.validated_data["email"],
                code=body.validated_data["code"],
                new_password=body.validated_data["new_password"],
                ip=request.META.get("REMOTE_ADDR"),
            )
        except services.InvalidResetCode as exc:
            raise ValidationError({"code": [services.INVALID_RESET_CODE]}) from exc
        except DomainValidationError as exc:
            raise ValidationError(exc.errors, code=exc.code) from exc
        return Response({"detail": "Your password was changed. Sign in again."})
