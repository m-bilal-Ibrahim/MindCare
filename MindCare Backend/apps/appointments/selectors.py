"""Read-path query logic for appointments (Phase 2 module 4).

Slots are generated from the psychologist's weekly windows in THEIR timezone,
stepped by session length + the 10-minute gap, minus days off and minus every
blocking session's [start, end + gap) range. Only slots between now + 12 h and
now + 30 days are offered. Every psychologist-facing query is scoped to that
psychologist's own sessions; every patient-facing one to the patient's own.
"""

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.appointments import meetings
from apps.appointments.models import (
    AWAITING_STATUSES,
    BLOCKING_STATUSES,
    GAP_MINUTES,
    BlockedSlot,
    BookingSettings,
    DateOverride,
    DayOff,
    Session,
    SessionStatus,
    WorkingWindow,
)

MIN_NOTICE = timedelta(hours=12)
HORIZON = timedelta(days=30)
FREE_CANCELLATION = timedelta(hours=24)
MAX_UPCOMING_PER_PATIENT = 2
DEFAULT_TZ = "Asia/Karachi"


def _tz(name):
    try:
        return ZoneInfo(name or DEFAULT_TZ)
    except (ValueError, KeyError):
        return ZoneInfo(DEFAULT_TZ)


def booking_settings_for(psychologist_profile):
    """The psychologist's settings, or an unsaved default row."""
    return BookingSettings.objects.filter(
        psychologist=psychologist_profile
    ).first() or BookingSettings(psychologist=psychologist_profile)


def windows_for(psychologist_profile):
    return WorkingWindow.objects.filter(psychologist=psychologist_profile)


def days_off_for(psychologist_profile, *, upcoming_only=True):
    rows = DayOff.objects.filter(psychologist=psychologist_profile)
    if upcoming_only:
        today = timezone.now().astimezone(_tz(psychologist_profile.timezone)).date()
        rows = rows.filter(date__gte=today)
    return rows


def has_hours(psychologist_profile):
    """Weekly windows, or opened hours on some date from today on."""
    today = timezone.now().astimezone(_tz(psychologist_profile.timezone)).date()
    return (
        windows_for(psychologist_profile).exists()
        or DateOverride.objects.filter(
            psychologist=psychologist_profile, date__gte=today
        ).exists()
    )


def open_intervals(psychologist_profile, first, last):
    """{date: (source, [(start_time, end_time)])} for every local date from
    `first` to `last`. source: weekly / override / day_off."""
    weekly = {}
    for w in windows_for(psychologist_profile):
        weekly.setdefault(w.weekday, []).append((w.start_time, w.end_time))
    in_range = {"psychologist": psychologist_profile, "date__range": (first, last)}
    overrides = {
        row.date: [
            (
                time.fromisoformat(i["start_time"]),
                time.fromisoformat(i["end_time"]),
            )
            for i in row.intervals
        ]
        for row in DateOverride.objects.filter(**in_range)
    }
    off = set(DayOff.objects.filter(**in_range).values_list("date", flat=True))
    days = {}
    day = first
    while day <= last:
        if day in off:
            days[day] = ("day_off", [])
        elif day in overrides:
            days[day] = ("override", overrides[day])
        else:
            days[day] = ("weekly", weekly.get(day.weekday(), []))
        day += timedelta(days=1)
    return days


def not_bookable_reason(settings, has_windows):
    """None when bookable, else a short machine code."""
    if settings.pk is None or not settings.fee_pkr:
        return "no_fee"
    if not meetings.can_provide(settings, settings.default_provider):
        return "no_video_link"
    if not has_windows:
        return "no_working_hours"
    return None


def free_slots(psychologist_profile, *, now=None, exclude_session_id=None):
    """Free slot starts (aware datetimes, UTC) for the psychologist, oldest
    first. `exclude_session_id` ignores one session's own range (a proposal)."""
    now = now or timezone.now()
    settings = booking_settings_for(psychologist_profile)
    if not_bookable_reason(settings, has_hours(psychologist_profile)):
        return []
    tz = _tz(psychologist_profile.timezone)
    duration = timedelta(minutes=settings.session_minutes)
    step = duration + timedelta(minutes=GAP_MINUTES)
    earliest, latest = now + MIN_NOTICE, now + HORIZON

    busy = Session.objects.filter(
        psychologist=psychologist_profile,
        status__in=BLOCKING_STATUSES,
        blocked_until__gt=earliest,
        starts_at__lt=latest + step,
    )
    if exclude_session_id is not None:
        busy = busy.exclude(pk=exclude_session_id)
    busy = list(busy.values_list("starts_at", "blocked_until"))

    blocked = list(
        BlockedSlot.objects.filter(
            psychologist=psychologist_profile,
            ends_at__gt=earliest,
            starts_at__lt=latest + step,
        ).values_list("starts_at", "ends_at")
    )

    days = open_intervals(
        psychologist_profile,
        earliest.astimezone(tz).date(),
        latest.astimezone(tz).date(),
    )
    slots = []
    for day, (_, intervals) in days.items():
        for start_time, end_time in intervals:
            start = datetime.combine(day, start_time, tzinfo=tz)
            window_end = datetime.combine(day, end_time, tzinfo=tz)
            while start + duration <= window_end:
                if (
                    earliest <= start <= latest
                    and not any(
                        start < b_end and b_start < start + step
                        for b_start, b_end in busy
                    )
                    and not any(
                        start < b_end and b_start < start + duration
                        for b_start, b_end in blocked
                    )
                ):
                    slots.append(start.astimezone(UTC))
                start += step
    return sorted(slots)


def slots_for_patient(*, patient_profile, now=None):
    """What the patient's booking screen needs, or None without an accepted
    psychologist."""
    from apps.relationships.selectors import get_active_relationship

    rel = get_active_relationship(patient=patient_profile)
    if rel is None:
        return None
    psych = rel.psychologist
    settings = booking_settings_for(psych)
    reason = not_bookable_reason(settings, has_hours(psych))
    return {
        "bookable": reason is None,
        "not_bookable_reason": reason,
        "psychologist_timezone": psych.timezone,
        "session_minutes": settings.session_minutes if reason is None else None,
        "fee_pkr": settings.fee_pkr,
        "upcoming_sessions": patient_upcoming_count(
            patient_profile=patient_profile, now=now
        ),
        "max_upcoming_sessions": MAX_UPCOMING_PER_PATIENT,
        "slots": free_slots(psych, now=now),
    }


def _psych_related(qs):
    return qs.select_related("psychologist__user", "patient__user").prefetch_related(
        "payments"
    )


def patient_sessions(*, patient_profile):
    return _psych_related(Session.objects.filter(patient=patient_profile)).order_by(
        "-starts_at", "-id"
    )


def patient_next_sessions(*, patient_profile, limit=3, now=None):
    """The next sessions still ahead (requested, proposed or confirmed)."""
    return _psych_related(
        Session.objects.filter(
            patient=patient_profile,
            status__in=BLOCKING_STATUSES,
            ends_at__gt=now or timezone.now(),
        )
    ).order_by("starts_at", "id")[:limit]


def psychologist_sessions_on(*, psychologist_profile, start, end):
    """Confirmed sessions starting in [start, end), earliest first."""
    return _psych_related(
        Session.objects.filter(
            psychologist=psychologist_profile,
            status=SessionStatus.CONFIRMED,
            starts_at__gte=start,
            starts_at__lt=end,
        )
    ).order_by("starts_at", "id")


def patient_upcoming_count(*, patient_profile, now=None):
    return Session.objects.filter(
        patient=patient_profile,
        status__in=BLOCKING_STATUSES,
        starts_at__gt=now or timezone.now(),
    ).count()


PSYCHOLOGIST_VIEWS = ("requests", "upcoming", "past")


def psychologist_sessions(*, psychologist_profile, view="upcoming", now=None):
    """`requests`: awaiting an answer (requested or proposed, not yet started);
    `upcoming`: confirmed and not yet ended; `past`: everything else."""
    now = now or timezone.now()
    qs = _psych_related(Session.objects.filter(psychologist=psychologist_profile))
    if view == "requests":
        return qs.filter(status__in=AWAITING_STATUSES, starts_at__gt=now)
    if view == "upcoming":
        return qs.filter(status=SessionStatus.CONFIRMED, ends_at__gt=now)
    awaiting_past = qs.filter(status__in=AWAITING_STATUSES, starts_at__lte=now)
    confirmed_past = qs.filter(status=SessionStatus.CONFIRMED, ends_at__lte=now)
    closed = qs.exclude(status__in=BLOCKING_STATUSES)
    return (awaiting_past | confirmed_past | closed).order_by("-starts_at", "-id")


CALENDAR_MAX_DAYS = 62


def calendar_for(*, psychologist_profile, first, last):
    """Each local day from `first` to `last`: open intervals, blocked slots and
    this psychologist's own sessions."""
    tz = _tz(psychologist_profile.timezone)
    start = datetime.combine(first, time.min, tzinfo=tz)
    end = datetime.combine(last + timedelta(days=1), time.min, tzinfo=tz)
    days = {
        day: {
            "date": day,
            "source": source,
            "open": [{"start_time": a, "end_time": b} for a, b in intervals],
            "blocked": [],
            "sessions": [],
        }
        for day, (source, intervals) in open_intervals(
            psychologist_profile, first, last
        ).items()
    }
    for block in BlockedSlot.objects.filter(
        psychologist=psychologist_profile, starts_at__gte=start, starts_at__lt=end
    ):
        days[block.starts_at.astimezone(tz).date()]["blocked"].append(block)
    sessions = (
        Session.objects.filter(
            psychologist=psychologist_profile,
            starts_at__gte=start,
            starts_at__lt=end,
        )
        .select_related("patient__user")
        .order_by("starts_at", "id")
    )
    for session in sessions:
        days[session.starts_at.astimezone(tz).date()]["sessions"].append(session)
    return {"timezone": tz.key, "days": list(days.values())}
