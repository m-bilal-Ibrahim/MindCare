"""DRF views for the patients API.

Views stay thin: parse the request, delegate to services.py (writes) or
selectors.py (reads), then serialize the result. No business logic here.
"""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.accounts.api.admin_views import AdminAPIView
from apps.patients import privacy, selectors, services
from apps.patients.api.serializers import (
    AdminDeletionQuerySerializer,
    AdminDeletionRequestSerializer,
    CompleteDeletionSerializer,
    DeletionRequestSerializer,
    MyDeletionRequestSerializer,
    PasswordConfirmSerializer,
    MentalHealthHistoryInputSerializer,
    MentalHealthHistorySerializer,
    PatientProfileOwnerSerializer,
    PatientProfileUpdateSerializer,
)
from core.exceptions import DomainValidationError
from core.pagination import StandardPagination
from core.permissions import IsPatient
from core.serializers import PhotoUploadSerializer


class MyPatientProfileView(APIView):
    permission_classes = [IsAuthenticated, IsPatient]

    def _profile(self, request):
        profile = selectors.get_patient_profile_for_user(user=request.user)
        if profile is None:
            raise NotFound("Profile not found.")
        return profile

    @extend_schema(responses=PatientProfileOwnerSerializer)
    def get(self, request):
        return Response(PatientProfileOwnerSerializer(self._profile(request)).data)

    @extend_schema(
        request=PatientProfileUpdateSerializer,
        responses=PatientProfileOwnerSerializer,
    )
    def patch(self, request):
        profile = self._profile(request)
        serializer = PatientProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            profile = services.update_patient_profile(
                profile=profile, **serializer.validated_data
            )
        except DomainValidationError as exc:
            raise ValidationError(exc.errors, code=exc.code) from exc
        return Response(PatientProfileOwnerSerializer(profile).data)


class UploadRateThrottle(UserRateThrottle):
    scope = "uploads"


class MyPatientPhotoView(MyPatientProfileView):
    """PUT a profile photo (multipart, field `photo`), or DELETE it."""

    http_method_names = ["put", "delete", "options"]
    parser_classes = [MultiPartParser]
    throttle_classes = [UploadRateThrottle]

    def get_throttles(self):
        return super().get_throttles() if self.request.method == "PUT" else []

    @extend_schema(
        request={"multipart/form-data": PhotoUploadSerializer},
        responses={200: PatientProfileOwnerSerializer},
        description=(
            "JPG, PNG or WEBP, max 5 MB. Re-encoded on the server (EXIF such as GPS "
            "location removed) and shrunk to at most 1024 px."
        ),
    )
    def put(self, request):
        profile = self._profile(request)
        body = PhotoUploadSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        profile = services.set_patient_photo(
            profile=profile, checked=body.validated_data["photo"]
        )
        return Response(PatientProfileOwnerSerializer(profile).data)

    @extend_schema(request=None, responses={200: PatientProfileOwnerSerializer})
    def delete(self, request):
        profile = services.remove_patient_photo(profile=self._profile(request))
        return Response(PatientProfileOwnerSerializer(profile).data)


class MyMentalHealthHistoryView(MyPatientProfileView):
    """The patient's optional mental health history (6.1). Encrypted at rest;
    writes are audited; only the patient and their current psychologist read it."""

    http_method_names = ["get", "put", "delete", "options"]

    @extend_schema(responses={200: MentalHealthHistorySerializer})
    def get(self, request):
        history = selectors.get_mental_health_history(
            patient_profile=self._profile(request)
        )
        return Response(MentalHealthHistorySerializer.data_for(history))

    @extend_schema(
        request=MentalHealthHistoryInputSerializer,
        responses={200: MentalHealthHistorySerializer},
        description="Replaces the whole history; anything not sent is cleared.",
    )
    def put(self, request):
        profile = self._profile(request)
        body = MentalHealthHistoryInputSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = body.validated_data
        try:
            history = services.save_mental_health_history(
                profile=profile,
                actor=request.user,
                concerns=data.get("concerns", []),
                previous_diagnosis=data.get("previous_diagnosis") or "",
                current_medication=data.get("current_medication") or "",
                previous_therapy=data.get("previous_therapy") or "",
                notes=data.get("notes") or "",
                ip=request.META.get("REMOTE_ADDR"),
            )
        except DomainValidationError as exc:
            raise ValidationError(exc.errors, code=exc.code) from exc
        return Response(MentalHealthHistorySerializer.data_for(history))

    @extend_schema(request=None, responses={204: None})
    def delete(self, request):
        services.delete_mental_health_history(
            profile=self._profile(request),
            actor=request.user,
            ip=request.META.get("REMOTE_ADDR"),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class DataExportThrottle(UserRateThrottle):
    scope = "data_export"


class _PatientPrivacyView(APIView):
    permission_classes = [IsAuthenticated, IsPatient]

    def _confirm_password(self, request):
        body = PasswordConfirmSerializer(
            data=request.data, context={"request": request}
        )
        body.is_valid(raise_exception=True)


class DataExportView(_PatientPrivacyView):
    throttle_classes = [DataExportThrottle]

    @extend_schema(
        request=PasswordConfirmSerializer,
        responses={200: OpenApiResponse(description="A JSON file of your data.")},
        description="Download your own data. Confirm your password. POST, so "
        "that the password is never in a URL.",
    )
    def post(self, request):
        self._confirm_password(request)
        data = privacy.export_data(user=request.user, ip=_ip(request))
        response = Response(data)
        response["Content-Disposition"] = 'attachment; filename="mindcare-data.json"'
        response["Cache-Control"] = "no-store"
        return response


class MyDeletionRequestView(_PatientPrivacyView):
    def get_throttles(self):
        # Only POST checks a password.
        return [DataExportThrottle()] if self.request.method == "POST" else []

    @extend_schema(responses={200: MyDeletionRequestSerializer})
    def get(self, request):
        row = privacy.open_request(profile=request.user.patient_profile)
        return Response(MyDeletionRequestSerializer({"request": row}).data)

    @extend_schema(
        request=PasswordConfirmSerializer,
        responses={201: DeletionRequestSerializer},
        description="Ask for your account to be deleted. An admin completes it.",
    )
    def post(self, request):
        self._confirm_password(request)
        try:
            row = privacy.request_deletion(user=request.user, ip=_ip(request))
        except DomainValidationError as exc:
            raise ValidationError(exc.errors, code=exc.code) from exc
        return Response(
            DeletionRequestSerializer(row).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(responses={204: None, 404: OpenApiResponse()})
    def delete(self, request):
        try:
            privacy.withdraw_request(user=request.user, ip=_ip(request))
        except privacy.NotFound as exc:
            raise NotFound() from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


class AdminDeletionRequestsView(AdminAPIView):
    @extend_schema(
        parameters=[AdminDeletionQuerySerializer],
        responses={200: AdminDeletionRequestSerializer(many=True)},
        description="Account deletion requests, oldest first. Admins only.",
    )
    def get(self, request):
        query = AdminDeletionQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(
            privacy.requests_for_admin(**query.validated_data), request, view=self
        )
        return paginator.get_paginated_response(
            AdminDeletionRequestSerializer(page, many=True).data
        )


class _DeletionDecisionView(AdminAPIView):
    def _decide(self, request, request_id, action):
        try:
            row = action(admin=request.user, request_id=request_id, ip=_ip(request))
        except privacy.NotFound as exc:
            raise NotFound() from exc
        except DomainValidationError as exc:
            raise ValidationError(exc.errors, code=exc.code) from exc
        return Response(AdminDeletionRequestSerializer(row).data)


class CompleteDeletionView(_DeletionDecisionView):
    @extend_schema(
        request=CompleteDeletionSerializer,
        responses={200: AdminDeletionRequestSerializer},
        description="Anonymise the account. **Cannot be undone.**",
    )
    def post(self, request, request_id):
        CompleteDeletionSerializer(data=request.data).is_valid(raise_exception=True)
        return self._decide(request, request_id, privacy.complete_request)


class DeclineDeletionView(_DeletionDecisionView):
    @extend_schema(request=None, responses={200: AdminDeletionRequestSerializer})
    def post(self, request, request_id):
        return self._decide(request, request_id, privacy.decline_request)


def _ip(request):
    return request.META.get("REMOTE_ADDR")
