from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.dashboard import selectors
from apps.dashboard.api.serializers import (
    AdminDashboardSerializer,
    PatientHomeSerializer,
    PsychologistTodaySerializer,
)
from core.permissions import (
    IsAdmin,
    IsApprovedPsychologist,
    IsPatient,
    IsPsychologist,
    PasswordChangeNotRequired,
)


class DashboardThrottle(UserRateThrottle):
    scope = "dashboard"


class DashboardView(APIView):
    throttle_classes = [DashboardThrottle]

    def respond(self, serializer_class, data, **context):
        context["request"] = self.request
        return Response(serializer_class(data, context=context).data)


class PatientHomeView(DashboardView):
    permission_classes = [IsAuthenticated, IsPatient]

    @extend_schema(
        responses=PatientHomeSerializer,
        description="Everything the patient home screen shows, in one call.",
    )
    def get(self, request):
        return self.respond(
            PatientHomeSerializer, selectors.patient_home(user=request.user)
        )


class PsychologistTodayView(DashboardView):
    permission_classes = [IsAuthenticated, IsPsychologist, IsApprovedPsychologist]

    @extend_schema(
        responses=PsychologistTodaySerializer,
        description="Today's confirmed sessions (your timezone) and what is waiting.",
    )
    def get(self, request):
        data = selectors.psychologist_today(user=request.user)
        return self.respond(
            PsychologistTodaySerializer, data, assigned_ids=data["assigned_ids"]
        )


class AdminOverviewDashboardView(DashboardView):
    permission_classes = [IsAuthenticated, IsAdmin, PasswordChangeNotRequired]

    @extend_schema(
        responses=AdminDashboardSerializer,
        description="Overview counts, the oldest pending applications and open "
        "moderation cases.",
    )
    def get(self, request):
        return self.respond(AdminDashboardSerializer, selectors.admin_overview())
