"""Read-path query logic for appointments (Phase 2 module 4).

Slots are generated from the psychologist's weekly windows in THEIR timezone,
stepped by session length + the 10-minute gap, minus days off and minus every
blocking session's [start, end + gap) range. Only slots between now + 12 h and
now + 30 days are offered. Every psychologist-facing query is scoped to that
psychologist's own sessions; every patient-facing one to the patient's own.
"""

from calendar import monthrange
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
    Leave,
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


def leaves_for(psychologist_profile, first, last):
    """Time off touching the local dates `first`..`last`."""
    return Leave.objects.filter(
        psychologist=psychologist_profile, start_date__lte=last, end_date__gte=first
    )


def upcoming_leaves(psychologist_profile):
    """Current and future time off."""
    today = timezone.now().astimezone(_tz(psychologist_profile.timezone)).date()
    return Leave.objects.filter(psychologist=psychologist_profile, end_date__gte=today)


def on_leave(psychologist_profile, moment):
    """Whether `moment` (aware) falls on a day of time off."""
    day = moment.astimezone(_tz(psychologist_profile.timezone)).date()
    return leaves_for(psychologist_profile, day, day).exists()


def leave_days(psychologist_profile, first, last):
    """{date: Leave} for the days of time off within `first`..`last`."""
    days = {}
    for leave in leaves_for(psychologist_profile, first, last):
        day = max(leave.start_date, first)
        while day <= min(leave.end_date, last):
            days[day] = leave
            day += timedelta(days=1)
    return days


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

    first, last = earliest.astimezone(tz).date(), latest.astimezone(tz).date()
    days = open_intervals(psychologist_profile, first, last)
    away = leave_days(psychologist_profile, first, last)
    slots = []
    for day, (_, intervals) in days.items():
        if day in away:
            continue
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


CALENDAR_MONTHS_BACK = 13
CALENDAR_MONTHS_AHEAD = 6

# Sessions that show as "booked": live ones and ones that took place.
BOOKED_STATUSES = (
    *BLOCKING_STATUSES,
    SessionStatus.COMPLETED,
    SessionStatus.NO_SHOW,
)


class SlotStatus:
    OPEN = "open"
    CLOSED = "closed"
    BREAK = "break"
    BOOKED = "booked"
    SETTABLE = [OPEN, CLOSED, BREAK]
    CHOICES = [*SETTABLE, BOOKED]


DAY_MINUTES = 24 * 60


def add_months(date, months):
    year, month = divmod(date.year * 12 + date.month - 1 + months, 12)
    day = min(date.day, monthrange(year, month + 1)[1])
    return date.replace(year=year, month=month + 1, day=day)


def calendar_bounds(psychologist_profile):
    """The earliest and latest date the calendar can be asked for."""
    today = timezone.now().astimezone(_tz(psychologist_profile.timezone)).date()
    return (
        add_months(today, -CALENDAR_MONTHS_BACK),
        add_months(today, CALENDAR_MONTHS_AHEAD),
    )


def day_minutes(start, end, day, tz):
    """The part of [start, end) on the local `day`, as minutes after midnight."""
    local_start, local_end = start.astimezone(tz), end.astimezone(tz)

    def minute(moment):
        if moment.date() < day:
            return 0
        if moment.date() > day:
            return DAY_MINUTES
        return moment.hour * 60 + moment.minute

    return minute(local_start), minute(local_end)


def _clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def day_timeline(open_ranges, blocks, booked):
    """The day as [{start_time, end_time, status, session_id}], in order.
    `open_ranges` and `booked` are (start, end[, session id]) in minutes;
    `blocks` are (start, end, kind). Booked wins over break, break over closed,
    closed over open. Time not listed is closed."""
    edges = sorted(
        {edge for row in (*open_ranges, *blocks, *booked) for edge in row[:2]}
    )
    segments = []
    for start, end in zip(edges, edges[1:], strict=False):

        def covering(rows, start=start, end=end):
            return [row for row in rows if row[0] <= start and end <= row[1]]

        session_id = None
        if found := covering(booked):
            status, session_id = SlotStatus.BOOKED, found[0][2]
        elif found := covering(blocks):
            kinds = {row[2] for row in found}
            status = SlotStatus.BREAK if "break" in kinds else SlotStatus.CLOSED
        elif covering(open_ranges):
            status = SlotStatus.OPEN
        else:
            continue
        last = segments[-1] if segments else None
        if last and last[1] == start and last[2:] == [status, session_id]:
            last[1] = end
        else:
            segments.append([start, end, status, session_id])
    return [
        {
            "start_time": _clock(a),
            "end_time": _clock(b),
            "status": status,
            "session_id": session_id,
        }
        for a, b, status, session_id in segments
    ]


def calendar_for(*, psychologist_profile, first, last):
    """Each local day from `first` to `last`: its timeline of slot statuses,
    open hours, blocked slots, time off and this psychologist's own sessions."""
    tz = _tz(psychologist_profile.timezone)
    start = datetime.combine(first, time.min, tzinfo=tz)
    end = datetime.combine(last + timedelta(days=1), time.min, tzinfo=tz)
    hours = open_intervals(psychologist_profile, first, last)
    away = leave_days(psychologist_profile, first, last)

    blocks = {}
    for block in BlockedSlot.objects.filter(
        psychologist=psychologist_profile, starts_at__lt=end, ends_at__gt=start
    ):
        day = max(block.starts_at.astimezone(tz).date(), first)
        final = min(
            (block.ends_at - timedelta(microseconds=1)).astimezone(tz).date(), last
        )
        while day <= final:
            blocks.setdefault(day, []).append(block)
            day += timedelta(days=1)

    sessions = {}
    for session in (
        Session.objects.filter(
            psychologist=psychologist_profile,
            starts_at__gte=start,
            starts_at__lt=end,
        )
        .select_related("patient__user")
        .order_by("starts_at", "id")
    ):
        sessions.setdefault(session.starts_at.astimezone(tz).date(), []).append(session)

    days = []
    for day, (source, intervals) in hours.items():
        leave = away.get(day)
        ranges = [
            (a.hour * 60 + a.minute, b.hour * 60 + b.minute) for a, b in intervals
        ]
        day_blocks = [
            (*day_minutes(b.starts_at, b.ends_at, day, tz), b.kind)
            for b in blocks.get(day, [])
        ]
        if leave:
            day_blocks += [(a, b, SlotStatus.CLOSED) for a, b in ranges]
        booked = [
            (*day_minutes(s.starts_at, s.ends_at, day, tz), s.pk)
            for s in sessions.get(day, [])
            if s.effective_status in BOOKED_STATUSES
        ]
        days.append(
            {
                "date": day,
                "source": source,
                "leave": leave,
                "intervals": day_timeline(ranges, day_blocks, booked),
                "open": []
                if leave
                else [{"start_time": a, "end_time": b} for a, b in intervals],
                "blocked": blocks.get(day, []),
                "sessions": sessions.get(day, []),
            }
        )
    return {"timezone": tz.key, "days": days}
