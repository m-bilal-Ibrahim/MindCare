"""DRF views for AI drafts (6.6; docs/decisions.md, 2026-12-08). Thin: parse ->
service -> serialize. Psychologist endpoints take the relationship id of a
CURRENT patient (404 otherwise). The patient never sees a draft: only the
consent switch is theirs."""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.response import Response

from apps.ai.api.serializers import DetailSerializer
from apps.ai.api.views import WAKING_UP, AIPredictionRateThrottle
from apps.recommendations import selectors, services
from apps.recommendations.api.serializers import (
    DraftCreateSerializer,
    DraftDetailSerializer,
    DraftItemsSerializer,
    DraftRejectSerializer,
    DraftSummarySerializer,
    TrainingConsentSerializer,
    TrainingConsentUpdateSerializer,
)
from apps.recommendations.api.views import (
    INVALID,
    NOT_FOUND,
    PatientView,
    PsychologistView,
    _ip,
    _run,
)
from core.pagination import list_response

DRAFT_THROTTLES_NOTE = "Throttled with the AI endpoint (20 a minute)."


class DraftsView(PsychologistView):
    def get_throttles(self):
        if self.request.method == "POST":
            return [AIPredictionRateThrottle()]
        return []

    @extend_schema(
        responses={200: DraftSummarySerializer(many=True), 404: NOT_FOUND},
        description="Every AI draft for this patient, newest first. Audited.",
    )
    def get(self, request, relationship_id):
        rows = _run(
            services.list_drafts,
            psychologist_user=request.user,
            relationship_id=relationship_id,
            ip=_ip(request),
        )
        return list_response(
            self,
            request,
            rows,
            lambda page: DraftSummarySerializer(page, many=True).data,
        )

    @extend_schema(
        request=DraftCreateSerializer,
        responses={
            201: DraftDetailSerializer,
            400: OpenApiResponse(
                description="Invalid form; the patient has no date of birth or is "
                "outside 18-49 (`non_field_errors`, write the plan manually); an "
                "open draft already exists; or the AI refused the input "
                "(`detail`)."
            ),
            404: NOT_FOUND,
            503: OpenApiResponse(
                DetailSerializer,
                description="The AI service is asleep or unreachable; retry shortly.",
            ),
        },
        description="Ask the AI for a recommendation for a CURRENT patient. The "
        "age comes from the patient's date of birth (do not send `Age`), checked "
        "before the AI is called. The draft is for you only: the patient sees "
        "nothing until you approve. " + DRAFT_THROTTLES_NOTE,
    )
    def post(self, request, relationship_id):
        body = DraftCreateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        try:
            draft = _run(
                services.create_draft,
                psychologist_user=request.user,
                relationship_id=relationship_id,
                features=body.validated_data,
                ip=_ip(request),
            )
        except services.AIPredictionRejected as exc:
            return Response({"detail": exc.message}, status=status.HTTP_400_BAD_REQUEST)
        except services.AIServiceUnavailable:
            return Response(
                {"detail": WAKING_UP}, status=status.HTTP_503_SERVICE_UNAVAILABLE
            )
        return Response(
            DraftDetailSerializer(draft).data, status=status.HTTP_201_CREATED
        )


class DraftDetailView(PsychologistView):
    def get_throttles(self):
        from apps.recommendations.api.views import CarePlanWriteThrottle

        if self.request.method in ("PATCH", "DELETE"):
            return [CarePlanWriteThrottle()]
        return []

    @extend_schema(
        responses={200: DraftDetailSerializer, 404: NOT_FOUND},
        description="One draft with the AI's answer, the form, the proposed items "
        "and your edit. Audited.",
    )
    def get(self, request, relationship_id, draft_id):
        draft = _run(
            services.get_draft,
            psychologist_user=request.user,
            relationship_id=relationship_id,
            draft_id=draft_id,
            ip=_ip(request),
        )
        return Response(DraftDetailSerializer(draft).data)

    @extend_schema(
        request=DraftItemsSerializer,
        responses={200: DraftDetailSerializer, 400: INVALID, 404: NOT_FOUND},
        description="Replace the proposed items with your edits (edit, drop or add; "
        "at most 10 per category, 30 in total). Open drafts only. Audited.",
    )
    def patch(self, request, relationship_id, draft_id):
        body = DraftItemsSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        draft = _run(
            services.update_draft_items,
            psychologist_user=request.user,
            relationship_id=relationship_id,
            draft_id=draft_id,
            items=body.validated_data["items"],
            ip=_ip(request),
        )
        return Response(DraftDetailSerializer(draft).data)

    @extend_schema(
        responses={204: None, 400: INVALID, 404: NOT_FOUND},
        description="Discard an open draft without feedback. It is never used for "
        "training.",
    )
    def delete(self, request, relationship_id, draft_id):
        _run(
            services.discard_draft,
            psychologist_user=request.user,
            relationship_id=relationship_id,
            draft_id=draft_id,
            ip=_ip(request),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class DraftApproveView(PsychologistView):
    def get_throttles(self):
        from apps.recommendations.api.views import CarePlanWriteThrottle

        return [CarePlanWriteThrottle()]

    @extend_schema(
        request=None,
        responses={200: DraftDetailSerializer, 400: INVALID, 404: NOT_FOUND},
        description="Approve the current items: one care-plan goal per category and "
        "one task per item land in the patient's plan (one plan version, one "
        "content-free notification). Keeps the triple for learning. Audited.",
    )
    def post(self, request, relationship_id, draft_id):
        draft = _run(
            services.approve_draft,
            psychologist_user=request.user,
            relationship_id=relationship_id,
            draft_id=draft_id,
            ip=_ip(request),
        )
        return Response(DraftDetailSerializer(draft).data)


class DraftRejectView(PsychologistView):
    def get_throttles(self):
        from apps.recommendations.api.views import CarePlanWriteThrottle

        return [CarePlanWriteThrottle()]

    @extend_schema(
        request=DraftRejectSerializer,
        responses={200: DraftDetailSerializer, 400: INVALID, 404: NOT_FOUND},
        description="Reject the draft with a reason. Nothing reaches the patient; "
        "the reason is kept as feedback. Audited.",
    )
    def post(self, request, relationship_id, draft_id):
        body = DraftRejectSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        draft = _run(
            services.reject_draft,
            psychologist_user=request.user,
            relationship_id=relationship_id,
            draft_id=draft_id,
            reason=body.validated_data["reason"],
            note=body.validated_data["note"],
            ip=_ip(request),
        )
        return Response(DraftDetailSerializer(draft).data)


class TrainingConsentView(PatientView):
    def get_throttles(self):
        from apps.recommendations.api.views import CarePlanTrackingThrottle

        if self.request.method == "PUT":
            return [CarePlanTrackingThrottle()]
        return []

    @extend_schema(
        responses={200: TrainingConsentSerializer},
        description="Whether you allow your AI recommendations to help improve the "
        "AI (off by default), with the wording to show. Separate from receiving "
        "recommendations.",
    )
    def get(self, request):
        return Response(
            TrainingConsentSerializer(
                selectors.training_consent(request.user.patient_profile)
            ).data
        )

    @extend_schema(
        request=TrainingConsentUpdateSerializer,
        responses={200: TrainingConsentSerializer},
        description="Grant or withdraw. Withdrawing leaves all your recommendations "
        "out of any future use. Nothing else changes.",
    )
    def put(self, request):
        body = TrainingConsentUpdateSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        data = _run(
            services.set_training_consent,
            patient_profile=request.user.patient_profile,
            granted=body.validated_data["granted"],
            ip=_ip(request),
        )
        return Response(TrainingConsentSerializer(data).data)
