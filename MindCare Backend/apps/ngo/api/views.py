"""DRF views for the ngo API.

Views stay thin: parse the request, delegate to services.py (writes) or
selectors.py (reads), then serialize the result. No business logic here.
"""

from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.admin_views import AdminAPIView
from apps.ngo import selectors, services
from apps.ngo.api.serializers import (
    AdminNGOQuerySerializer,
    AdminNGOSerializer,
    AdminNGOUpdateSerializer,
    NGOProfileOwnerSerializer,
    NGORegistrationProfileSerializer,
)
from core.exceptions import DomainValidationError
from core.pagination import StandardPagination
from core.permissions import IsNGO


class MyNGOProfileView(APIView):
    permission_classes = [IsAuthenticated, IsNGO]

    def _profile(self, request):
        profile = selectors.get_ngo_profile_for_user(user=request.user)
        if profile is None:
            raise NotFound("Profile not found.")
        return profile

    @extend_schema(responses=NGOProfileOwnerSerializer)
    def get(self, request):
        return Response(NGOProfileOwnerSerializer(self._profile(request)).data)

    @extend_schema(
        request=NGORegistrationProfileSerializer,
        responses=NGOProfileOwnerSerializer,
    )
    def patch(self, request):
        profile = self._profile(request)
        serializer = NGORegistrationProfileSerializer(
            profile, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        try:
            services.update_ngo_profile(profile=profile, **serializer.validated_data)
        except DomainValidationError as exc:
            raise ValidationError(exc.errors, code=exc.code) from exc
        profile = selectors.get_ngo_profile_for_user(user=request.user)
        return Response(NGOProfileOwnerSerializer(profile).data)


class AdminNGOListView(AdminAPIView):
    @extend_schema(
        parameters=[AdminNGOQuerySerializer],
        responses={200: AdminNGOSerializer(many=True)},
        description="Every NGO, paginated. `missing=true`: only those without a "
        "contact phone or coverage.",
    )
    def get(self, request):
        query = AdminNGOQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        rows = selectors.admin_ngo_profiles(missing=query.validated_data.get("missing"))
        paginator = StandardPagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        return paginator.get_paginated_response(
            AdminNGOSerializer(page, many=True).data
        )


class AdminNGODetailView(AdminAPIView):
    def _profile(self, user_id):
        profile = selectors.admin_ngo_profile(user_id=user_id)
        if profile is None:
            raise NotFound("NGO not found.")
        return profile

    @extend_schema(responses={200: AdminNGOSerializer})
    def get(self, request, user_id):
        return Response(AdminNGOSerializer(self._profile(user_id)).data)

    @extend_schema(
        request=AdminNGOUpdateSerializer,
        responses={200: AdminNGOSerializer},
        description="Fill in or correct an NGO's contact phone and coverage.",
    )
    def patch(self, request, user_id):
        body = AdminNGOUpdateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            services.admin_fill_ngo_details(
                admin=request.user, user_id=user_id, **body.validated_data
            )
        except services.NGONotFound as exc:
            raise NotFound("NGO not found.") from exc
        except DomainValidationError as exc:
            raise ValidationError(exc.errors, code=exc.code) from exc
        return Response(AdminNGOSerializer(self._profile(user_id)).data)
