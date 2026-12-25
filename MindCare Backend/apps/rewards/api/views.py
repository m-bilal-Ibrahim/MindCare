"""DRF views for the rewards API (6.13).

Views stay thin: parse the request, delegate to services.py (writes) or
selectors.py (reads), then serialize the result. No business logic here.
Patients only: psychologists and admins have no access to engagement data.
"""

from django.http import Http404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.payments.services import payments_enabled
from apps.rewards import selectors, services
from apps.rewards.api.serializers import (
    BadgeSerializer,
    LevelSerializer,
    PointEntrySerializer,
    SettingsSerializer,
    RewardsSummarySerializer,
    VouchersSerializer,
    WellnessDoneSerializer,
)
from core.pagination import StandardPagination
from core.permissions import IsPatient, PasswordChangeNotRequired

NOT_FOUND = {404: OpenApiResponse(description="Not found.")}


class RewardsThrottle(UserRateThrottle):
    scope = "rewards"


class RewardsReadThrottle(UserRateThrottle):
    scope = "rewards_read"


class PatientView(APIView):
    permission_classes = [IsAuthenticated, IsPatient, PasswordChangeNotRequired]

    def get_throttles(self):
        return [
            RewardsReadThrottle() if self.request.method == "GET" else RewardsThrottle()
        ]

    def profile(self):
        return self.request.user.patient_profile


class SummaryView(PatientView):
    @extend_schema(
        responses=RewardsSummarySerializer,
        description="Level, XP, streaks, today's points and counts. Only `enabled` "
        "(false) is returned while the patient has switched engagement off.",
    )
    def get(self, request):
        data = selectors.summary(self.profile())
        if not data["enabled"]:
            return Response({"enabled": False})
        return Response(RewardsSummarySerializer(data).data)


class LevelsView(PatientView):
    @extend_schema(
        responses=LevelSerializer(many=True),
        description="The level ladder: total XP needed for each level.",
    )
    def get(self, request):
        return Response(LevelSerializer(selectors.levels(), many=True).data)


class HistoryView(PatientView):
    @extend_schema(
        responses=PointEntrySerializer(many=True),
        description="Points earned, newest first (paginated).",
    )
    def get(self, request):
        paginator = StandardPagination()
        page = paginator.paginate_queryset(
            selectors.history(self.profile()), request, view=self
        )
        return paginator.get_paginated_response(
            PointEntrySerializer(page, many=True).data
        )


class BadgesView(PatientView):
    @extend_schema(
        responses=BadgeSerializer(many=True),
        description="Every badge, with `earned_at` set for those earned.",
    )
    def get(self, request):
        return Response(
            BadgeSerializer(selectors.badges(self.profile()), many=True).data
        )


class VouchersView(PatientView):
    @extend_schema(
        responses=VouchersSerializer,
        description="Reward discounts unlocked by levels. Use one by sending its id "
        "as `voucher_id` when starting a payment.",
    )
    def get(self, request):
        data = {
            "payments_available": payments_enabled(),
            "vouchers": selectors.vouchers(self.profile()),
        }
        return Response(VouchersSerializer(data).data)


class SettingsView(PatientView):
    @extend_schema(
        request=SettingsSerializer,
        responses=SettingsSerializer,
        description="Switch engagement on or off. Off: nothing is shown, earned or "
        "notified. Points already earned are kept.",
    )
    def patch(self, request):
        body = SettingsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        progress = services.set_enabled(
            patient_profile=self.profile(), enabled=body.validated_data["enabled"]
        )
        return Response(SettingsSerializer({"enabled": progress.enabled}).data)


class WellnessDoneView(PatientView):
    @extend_schema(
        request=None,
        responses={200: WellnessDoneSerializer, **NOT_FOUND},
        description="The patient finished this practice or routine today: points "
        "once per item per day, within the daily cap.",
    )
    def post(self, request, item_id):
        try:
            points = services.wellness_done(
                patient_profile=self.profile(), item_id=item_id
            )
        except services.NotFound as exc:
            raise Http404 from exc
        return Response(WellnessDoneSerializer({"points_awarded": points}).data)
