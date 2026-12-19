"""DRF views for the wearables API (6.5). Thin: parse -> service/selector ->
serialize. Patients act on their own profile; psychologists go through
services.read_for_psychologist (current patient only, consent, care start,
audit). Admins have no route."""

from datetime import date, timedelta

from django.http import Http404
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.journals.selectors import patient_today
from apps.wearables import selectors, services
from apps.wearables.api import serializers as s
from core.exceptions import DomainValidationError
from core.permissions import IsApprovedPsychologist, IsPatient, IsPsychologist

CONFLICT = OpenApiResponse(
    description='`{"detail": "...", "code": "consent_required" | "band_not_paired"}`.'
)
NOT_FOUND = OpenApiResponse(description="Not your current patient.")


class SensorReadThrottle(UserRateThrottle):
    scope = "sensor_reads"


class SensorWriteThrottle(UserRateThrottle):
    scope = "sensor_writes"


class SensorUploadThrottle(UserRateThrottle):
    scope = "sensor_uploads"


def _ip(request):
    return request.META.get("REMOTE_ADDR")


def _run(function, **kwargs):
    """Call a service and turn its exceptions into HTTP answers."""
    try:
        return function(**kwargs)
    except services.NotYourPatient as exc:
        raise Http404 from exc
    except DomainValidationError as exc:
        raise ValidationError(exc.errors, code=exc.code) from exc


def _conflict(exc):
    return Response(
        {"detail": exc.message, "code": exc.code}, status=status.HTTP_409_CONFLICT
    )


def _day(value):
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise Http404 from exc


def _body(serializer_class, request):
    body = serializer_class(data=request.data)
    body.is_valid(raise_exception=True)
    return body.validated_data


def _window(request, today, first_day=None):
    query = s.SensorSummaryQuerySerializer(data=request.query_params)
    query.is_valid(raise_exception=True)
    start = today - timedelta(days=int(query.validated_data["days"]) - 1)
    return (max(start, first_day) if first_day else start), today


def _summary(profile, start, end, shared=True):
    days, nights = [], []
    if shared:
        days = selectors.day_summaries(patient_profile=profile, start=start, end=end)
        nights = selectors.sleep_logs(patient_profile=profile, start=start, end=end)
    return {
        "shared": shared,
        "start": start,
        "end": end,
        "days": days,
        "sleep": nights,
        "totals": selectors.totals(days, nights),
    }


class PatientView(APIView):
    permission_classes = [IsAuthenticated, IsPatient]

    def get_throttles(self):
        if self.request.method == "GET":
            return [SensorReadThrottle()]
        return [SensorWriteThrottle()]

    @property
    def profile(self):
        return self.request.user.patient_profile


class ConsentView(PatientView):
    def _current(self):
        row = selectors.consent_for(patient_profile=self.profile)
        granted = bool(row and row.granted)
        return Response(
            s.SensorConsentSerializer(
                {
                    "granted": granted,
                    "version": row.version if granted else "",
                    "granted_at": row.granted_at if granted else None,
                    "current_version": services.CONSENT_VERSION,
                    "text": services.CONSENT_TEXT,
                }
            ).data
        )

    @extend_schema(responses={200: s.SensorConsentSerializer})
    def get(self, request):
        return self._current()

    @extend_schema(
        request=s.SensorConsentWriteSerializer,
        responses={200: s.SensorConsentSerializer},
        description="Turn sensor collection and sharing with your current "
        "psychologist on or off. Off keeps what is stored; use DELETE data/.",
    )
    def put(self, request):
        data = _body(s.SensorConsentWriteSerializer, request)
        if data["granted"]:
            _run(
                services.give_consent,
                patient_profile=self.profile,
                version=data.get("version", ""),
                ip=_ip(request),
            )
        else:
            _run(
                services.withdraw_consent,
                patient_profile=self.profile,
                ip=_ip(request),
            )
        return self._current()


class DeviceView(PatientView):
    @extend_schema(
        responses={200: s.DeviceSerializer, 404: OpenApiResponse(description="None.")}
    )
    def get(self, request):
        device = selectors.active_device(patient_profile=self.profile)
        if device is None:
            raise Http404
        return Response(s.DeviceSerializer(device).data)

    @extend_schema(
        request=s.DeviceWriteSerializer,
        responses={201: s.DeviceSerializer, 409: CONFLICT},
        description="Pair a band. Replaces any band already paired.",
    )
    def post(self, request):
        data = _body(s.DeviceWriteSerializer, request)
        try:
            device = _run(
                services.pair_device,
                patient_profile=self.profile,
                identifier=data.pop("device_id"),
                ip=_ip(request),
                **data,
            )
        except services.ConsentRequired as exc:
            return _conflict(exc)
        return Response(s.DeviceSerializer(device).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={204: None, 404: OpenApiResponse()})
    def delete(self, request):
        if not services.unpair_device(patient_profile=self.profile, ip=_ip(request)):
            raise Http404
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReadingsView(PatientView):
    def get_throttles(self):
        return [SensorUploadThrottle()]

    @extend_schema(
        request=s.ReadingsSerializer,
        responses={200: s.IngestResultSerializer, 409: CONFLICT},
        description="Upload minute samples from the paired band. Safe to resend: "
        "minutes already stored are counted as duplicates. A bad sample is listed "
        "in `rejected` and the rest are stored.",
    )
    def post(self, request):
        data = _body(s.ReadingsSerializer, request)
        try:
            result = _run(
                services.ingest_readings,
                patient_profile=self.profile,
                ip=_ip(request),
                **data,
            )
        except (services.ConsentRequired, services.BandNotPaired) as exc:
            return _conflict(exc)
        return Response(s.IngestResultSerializer(result).data)


class DataView(PatientView):
    @extend_schema(
        responses={204: None},
        description="Delete all your readings, summaries and sleep entries.",
    )
    def delete(self, request):
        services.delete_sensor_data(patient_profile=self.profile, ip=_ip(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


class LatestView(PatientView):
    @extend_schema(responses={200: s.SensorLatestSerializer})
    def get(self, request):
        today = patient_today(self.profile)
        return Response(
            s.SensorLatestSerializer(
                {
                    "sample": selectors.latest_sample(patient_profile=self.profile),
                    "steps_today": selectors.steps_on(
                        patient_profile=self.profile, on=today
                    ),
                    "device": selectors.active_device(patient_profile=self.profile),
                }
            ).data
        )


class DayView(PatientView):
    @extend_schema(
        responses={200: s.DaySamplesSerializer},
        description="Minute samples of one of your local days (YYYY-MM-DD).",
    )
    def get(self, request, day):
        on = _day(day)
        samples = selectors.day_samples(patient_profile=self.profile, on=on)
        return Response(s.DaySamplesSerializer({"date": on, "samples": samples}).data)


class SummaryView(PatientView):
    @extend_schema(
        parameters=[s.SensorSummaryQuerySerializer],
        responses={200: s.SensorSummarySerializer},
        description="Daily summaries and sleep entries for the last `days`.",
    )
    def get(self, request):
        start, end = _window(request, patient_today(self.profile))
        data = _summary(self.profile, start, end)
        data.pop("shared")
        return Response(s.SensorSummarySerializer(data).data)


class SleepView(PatientView):
    @extend_schema(
        request=s.SleepWriteSerializer,
        responses={200: s.SleepSerializer, 409: CONFLICT},
        description="Hours you slept. Saving the same date again replaces it.",
    )
    def post(self, request):
        data = _body(s.SleepWriteSerializer, request)
        try:
            row = _run(
                services.log_sleep,
                patient_profile=self.profile,
                hours=data["hours"],
                on=data.get("date"),
                ip=_ip(request),
            )
        except services.ConsentRequired as exc:
            return _conflict(exc)
        return Response(s.SleepSerializer(row).data)


class GoalsView(PatientView):
    @extend_schema(responses={200: s.SensorGoalsSerializer})
    def get(self, request):
        goals = selectors.effective_goals(patient_profile=self.profile)
        return Response(s.SensorGoalsSerializer(goals).data)

    @extend_schema(
        request=s.SensorGoalsWriteSerializer,
        responses={200: s.SensorGoalsSerializer},
        description="Set your own goals (null clears). Your psychologist's goal, "
        "if set, is the one that counts.",
    )
    def put(self, request):
        data = _body(s.SensorGoalsWriteSerializer, request)
        goals = _run(services.set_patient_goals, patient_profile=self.profile, **data)
        return Response(s.SensorGoalsSerializer(goals).data)


class SuggestionsView(PatientView):
    @extend_schema(
        responses={200: s.SensorSuggestionsSerializer},
        description="Library items for a goal not yet met. Rules, not AI.",
    )
    def get(self, request):
        return Response(
            s.SensorSuggestionsSerializer(
                {
                    "note": selectors.SUGGESTION_NOTE,
                    "suggestions": selectors.suggestions(patient_profile=self.profile),
                }
            ).data
        )


class PsychologistView(APIView):
    permission_classes = [IsAuthenticated, IsPsychologist, IsApprovedPsychologist]

    def get_throttles(self):
        if self.request.method == "GET":
            return [SensorReadThrottle()]
        return [SensorWriteThrottle()]

    def read(self, request, relationship_id, function):
        return _run(
            services.read_for_psychologist,
            psychologist_user=request.user,
            relationship_id=relationship_id,
            read=function,
            ip=_ip(request),
        )


class PsychologistLatestView(PsychologistView):
    @extend_schema(
        responses={200: s.SensorPsychologistLatestSerializer, 404: NOT_FOUND},
        description="The newest uploaded reading (poll every 60 s). Audited.",
    )
    def get(self, request, relationship_id):
        def latest(profile, shared, first_day, today):
            data = {
                "shared": shared,
                "sample": None,
                "steps_today": None,
                "last_synced_at": None,
            }
            if shared:
                since = selectors.local_bounds(profile, first_day, first_day)[0]
                device = selectors.active_device(patient_profile=profile)
                data.update(
                    sample=selectors.latest_sample(
                        patient_profile=profile, since=since
                    ),
                    steps_today=selectors.steps_on(patient_profile=profile, on=today),
                    last_synced_at=device.last_synced_at if device else None,
                )
            return data

        data = self.read(request, relationship_id, latest)
        return Response(s.SensorPsychologistLatestSerializer(data).data)


class PsychologistDayView(PsychologistView):
    @extend_schema(
        responses={200: s.DaySamplesSerializer, 404: NOT_FOUND},
        description="Minute samples of one of the patient's local days. Audited.",
    )
    def get(self, request, relationship_id, day):
        on = _day(day)

        def samples(profile, shared, first_day, today):
            rows = []
            if shared and on >= first_day:
                rows = selectors.day_samples(patient_profile=profile, on=on)
            return {"shared": shared, "date": on, "samples": rows}

        data = self.read(request, relationship_id, samples)
        return Response(s.DaySamplesSerializer(data).data)


class PsychologistSummaryView(PsychologistView):
    @extend_schema(
        parameters=[s.SensorSummaryQuerySerializer],
        responses={200: s.SensorSummarySerializer, 404: NOT_FOUND},
        description="Daily summaries and sleep, never before care started. Audited.",
    )
    def get(self, request, relationship_id):
        def summary(profile, shared, first_day, today):
            start, end = _window(request, today, first_day)
            return _summary(profile, start, end, shared)

        data = self.read(request, relationship_id, summary)
        return Response(s.SensorSummarySerializer(data).data)


class PsychologistGoalsView(PsychologistView):
    @extend_schema(responses={200: s.SensorGoalsSerializer, 404: NOT_FOUND})
    def get(self, request, relationship_id):
        def goals(profile, shared, first_day, today):
            return selectors.effective_goals(patient_profile=profile)

        data = self.read(request, relationship_id, goals)
        return Response(s.SensorGoalsSerializer(data).data)

    @extend_schema(
        request=s.SensorGoalsWriteSerializer,
        responses={200: s.SensorGoalsSerializer, 404: NOT_FOUND},
        description="Set this patient's goals (null clears). Audited.",
    )
    def put(self, request, relationship_id):
        data = _body(s.SensorGoalsWriteSerializer, request)
        goals = _run(
            services.set_psychologist_goals,
            psychologist_user=request.user,
            relationship_id=relationship_id,
            ip=_ip(request),
            **data,
        )
        return Response(s.SensorGoalsSerializer(goals).data)


class PsychologistAiPrefillView(PsychologistView):
    @extend_schema(
        responses={200: s.AiPrefillSerializer, 404: NOT_FOUND},
        description="Last 7 days' resting averages and sleep, to prefill the "
        "AI-draft form. Null where there is no data. Audited.",
    )
    def get(self, request, relationship_id):
        def prefill(profile, shared, first_day, today):
            start = max(today - timedelta(days=selectors.PREFILL_DAYS - 1), first_day)
            if not shared:
                start = today + timedelta(days=1)  # an empty range
            return {
                "shared": shared,
                **selectors.ai_prefill(patient_profile=profile, start=start, end=today),
            }

        data = self.read(request, relationship_id, prefill)
        return Response(s.AiPrefillSerializer(data).data)
