"""Write-path business logic for appointments (Phase 2 module 4: booking and fees).

docs/decisions.md, 2026-10-28 (Q27-Q34):
- Only a patient with an accepted relationship books, and only with that
  psychologist. A booking is a request; the psychologist confirms it or
  proposes another free slot, which the patient accepts. Unanswered requests
  and proposals expire when their slot starts.
- At least 12 h notice, at most 30 days ahead, at most 2 upcoming sessions per
  patient. A patient's cancellation of a confirmed session less than 24 h
  before it starts is recorded as late (for 6.11; nothing is charged yet).
- The psychologist marks a confirmed session completed or no-show after it ends.
- The exclusion constraint is the final word on double booking; the slot
  check before it only gives a clearer message. Writes that set a session's
  time first lock the psychologist's row, so racing requests queue instead of
  deadlocking inside the constraint.
- Every session write is audited in its own transaction (fail closed). Emails
  go out after commit and never name the patient to the psychologist.
"""

from datetime import datetime, time, timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.appointments import meetings, selectors
from apps.appointments.models import (
    AWAITING_STATUSES,
    BLOCKING_STATUSES,
    GAP_MINUTES,
    BlockedSlot,
    BlockKind,
    CancelledBy,
    DateOverride,
    DayOff,
    Leave,
    MeetingProvider,
    Session,
    SessionStatus,
    WorkingWindow,
)
from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.notifications import emails
from apps.notifications.models import NotificationType
from apps.notifications.services import notify, send_email_after_commit
from apps.patients.models import PatientProfile
from apps.payments import services as payments
from apps.payments.models import PaymentStatus
from apps.psychologists.models import PsychologistProfile
from apps.relationships.selectors import get_active_relationship
from apps.rewards import services as rewards
from apps.rewards.catalogue import PointEvent
from core.exceptions import DomainValidationError

NO_PSYCHOLOGIST = "You need an accepted psychologist before booking a session."
NOT_OPEN = "Your psychologist hasn't opened bookings yet."
NOTICE = "Book at least 12 hours ahead."
HORIZON = "You can book up to 30 days ahead."
LIMIT = "You can have at most 2 upcoming sessions."
SLOT_UNAVAILABLE = "That time isn't available any more. Pick another slot."
SAME_TIME = "Choose a different time from the current one."
NEED_LINK = "Add your {provider} link before confirming sessions, or choose Jitsi."
NOT_REQUESTED = "This session isn't waiting for your answer."
NOT_PROPOSED = "There's no new time to accept for this session."
NOT_MOVABLE = "This session can't be rescheduled any more."
TOO_LATE_TO_MOVE = "A confirmed session can only be moved 24 hours or more ahead."
PAID_CANT_MOVE = (
    "This session has a payment. Cancel it (it's refunded) and book a new time."
)
NOT_CANCELLABLE = "This session can't be cancelled any more."
NOT_ENDED = "You can mark the outcome once a confirmed session has ended."
WINDOW_ORDER = "End time must be after the start time."
WINDOW_QUARTER = "Times must be on the quarter hour (e.g. 09:00, 09:15)."
WINDOW_OVERLAP = "Working hours on the same day can't overlap."
WINDOW_TOO_SHORT = "Each window must fit at least one session."
WINDOWS_PER_DAY = "You can set at most 3 windows per day."
DAY_OFF_PAST = "A day off can't be in the past."
DAY_OFF_HORIZON = "Choose a day within the next 365 days."
DAY_OFF_EXISTS = "That day is already a day off."
DAY_OFF_BUSY = "You have sessions on that day. Cancel or move them first."

DATE_PAST = "That date is in the past."
BLOCK_PAST = "You can only block a future time."
BLOCK_HORIZON = "Choose a time within the next 365 days."
BLOCK_LENGTH = "A blocked slot must be between 15 minutes and 12 hours."
BLOCK_BUSY = "You have a session at that time. Cancel or move it first."
BLOCK_EXISTS = "That time is already blocked."
LEAVE_ORDER = "The last day can't be before the first day."
LEAVE_OVERLAP = "You already have time off on some of those days."
LEAVE_BUSY = "You have sessions on those days. Cancel or move them first."
AWAY = "Your psychologist is away on that date. Pick another slot."
PAINT_BUSY = "You have a session on {date} at that time. Cancel or move it first."
RANGE_QUARTER = "Times must be on the quarter hour (e.g. 09:00, 09:15)."
PATTERN_HORIZON = "The pattern must end within the next 365 days."

BLOCK_MIN, BLOCK_MAX = timedelta(minutes=15), timedelta(hours=12)
MAX_WINDOWS_PER_DAY = 3
DAY_OFF_MAX_AHEAD = timedelta(days=365)


CONFIRM_FIELDS = [
    "status",
    "confirmed_at",
    "payment_required",
    "meeting_provider",
    "meeting_link",
    "updated_at",
]


class NotFound(Exception):
    pass


def _audit(actor, action, session, ip):
    record_access(
        actor=actor,
        action=action,
        resource_type=AuditResource.APPOINTMENT,
        resource_id=session.pk,
        patient_user_id=session.patient.user_id,
        ip=ip,
    )


def _when(dt, tz_name):
    try:
        tz = ZoneInfo(tz_name or selectors.DEFAULT_TZ)
    except (ValueError, KeyError):
        tz = ZoneInfo(selectors.DEFAULT_TZ)
    return f"{dt.astimezone(tz):%a %d %b %Y, %H:%M} ({tz.key})"


def _email_psychologist(template, builder, session):
    psych = session.psychologist
    send_email_after_commit(
        template=template,
        to=psych.user.email,
        message=builder(
            psychologist_name=psych.user.full_name,
            when=_when(session.starts_at, psych.timezone),
        ),
    )


def _email_patient(template, builder, session):
    patient = session.patient
    send_email_after_commit(
        template=template,
        to=patient.user.email,
        message=builder(
            patient_name=patient.user.full_name,
            psychologist_name=session.psychologist.user.full_name,
            when=_when(session.starts_at, patient.timezone),
        ),
    )


def _notify_psychologist(type, session):
    psych = session.psychologist
    notify(
        recipients=[psych.user_id],
        type=type,
        target_id=session.pk,
        when=_when(session.starts_at, psych.timezone),
    )


def _notify_patient(type, session):
    patient = session.patient
    notify(
        recipients=[patient.user_id],
        type=type,
        target_id=session.pk,
        when=_when(session.starts_at, patient.timezone),
    )


def _set_times(session, starts_at, minutes):
    session.starts_at = starts_at
    session.duration_minutes = minutes
    session.ends_at = starts_at + timedelta(minutes=minutes)
    session.blocked_until = session.ends_at + timedelta(minutes=GAP_MINUTES)


def _expire_if_stale(session, now):
    if session.status in AWAITING_STATUSES and session.starts_at <= now:
        session.status = SessionStatus.EXPIRED
        session.save(update_fields=["status", "updated_at"])
    return session


def _lock(now, **filters):
    session = (
        Session.objects.select_for_update(of=("self",))
        .select_related("patient__user", "psychologist__user")
        .filter(**filters)
        .first()
    )
    if session is None:
        raise NotFound()
    return _expire_if_stale(session, now)


def _act(now, filters, apply):
    """Lock the session (expiring it if stale), then apply(session). The expiry
    commits even when apply() refuses: apply validates before it writes."""
    error = None
    with transaction.atomic():
        session = _lock(now, **filters)
        try:
            apply(session)
        except DomainValidationError as exc:
            error = exc
    if error is not None:
        raise error
    return session


def _lock_psychologist(psychologist_profile):
    """Serialise every write that sets a session's time for one psychologist.

    Without it two inserts into the same slot each wait for the other inside the
    exclusion constraint and Postgres aborts one with "deadlock detected". With
    it the second request waits here, then sees the slot taken. Lock order:
    patient (booking) or session (proposal) first, psychologist second."""
    PsychologistProfile.objects.select_for_update().get(pk=psychologist_profile.pk)


def _need_link(provider):
    message = NEED_LINK.format(provider=MeetingProvider(provider).label)
    return DomainValidationError({"provider": [message]})


def _require_provider(settings, provider):
    """The provider to use (the one asked for, else the default), refusing one
    that can't produce a link."""
    provider = provider or settings.default_provider
    if not meetings.can_provide(settings, provider):
        raise _need_link(provider)
    return provider


def _set_meeting(session, *, by_patient=False):
    """Fill the session's provider and link; the caller saves. A patient
    accepting a proposed time is never stopped by the psychologist's set-up:
    they get a Jitsi room instead."""
    settings = selectors.booking_settings_for(session.psychologist)
    provider = session.meeting_provider or settings.default_provider
    kwargs = {
        "starts_at": session.starts_at,
        "duration_minutes": session.duration_minutes,
    }
    try:
        link = meetings.create_link(settings, provider, **kwargs)
    except meetings.MeetingUnavailable:
        if not by_patient:
            raise _need_link(provider) from None
        provider = MeetingProvider.JITSI
        link = meetings.create_link(settings, provider, **kwargs)
    session.meeting_provider = provider
    session.meeting_link = link


# --- psychologist set-up -------------------------------------------------


def update_booking_settings(*, psychologist_profile, **changes):
    settings = selectors.booking_settings_for(psychologist_profile)
    if "video_link" in changes:
        # The old single field: filed under its provider, which becomes the
        # default. Empty clears the current default's link.
        link = changes["video_link"]
        if link:
            host = (urlsplit(link).hostname or "").lower()
            provider = (
                MeetingProvider.GOOGLE_MEET
                if host.endswith("meet.google.com")
                else MeetingProvider.ZOOM
            )
            setattr(settings, meetings.SAVED_LINK_FIELDS[provider], link)
            settings.default_provider = provider
        elif settings.default_provider in meetings.SAVED_LINK_FIELDS:
            setattr(settings, meetings.SAVED_LINK_FIELDS[settings.default_provider], "")
    for field in ("session_minutes", "fee_pkr", "default_provider"):
        if field in changes:
            setattr(settings, field, changes[field])
    for field in meetings.SAVED_LINK_FIELDS.values():
        if field in changes:
            setattr(settings, field, changes[field] or "")
    settings.save()
    return settings


def _check_windows(windows, session_minutes):
    by_day = {}
    for w in windows:
        start, end = w["start_time"], w["end_time"]
        for t in (start, end):
            if t.minute % 15 or t.second or t.microsecond:
                raise DomainValidationError({"windows": [WINDOW_QUARTER]})
        if start >= end:
            raise DomainValidationError({"windows": [WINDOW_ORDER]})
        minutes = (end.hour * 60 + end.minute) - (start.hour * 60 + start.minute)
        if minutes < session_minutes:
            raise DomainValidationError({"windows": [WINDOW_TOO_SHORT]})
        by_day.setdefault(w["weekday"], []).append((start, end))
    for spans in by_day.values():
        if len(spans) > MAX_WINDOWS_PER_DAY:
            raise DomainValidationError({"windows": [WINDOWS_PER_DAY]})
        spans.sort()
        for (_, prev_end), (next_start, _) in zip(spans, spans[1:], strict=False):
            if next_start < prev_end:
                raise DomainValidationError({"windows": [WINDOW_OVERLAP]})


def replace_working_windows(*, psychologist_profile, windows):
    """Replace every weekly window. Existing sessions are kept as they are."""
    settings = selectors.booking_settings_for(psychologist_profile)
    _check_windows(windows, settings.session_minutes)
    with transaction.atomic():
        WorkingWindow.objects.filter(psychologist=psychologist_profile).delete()
        for w in windows:
            WorkingWindow.objects.create(psychologist=psychologist_profile, **w)
    return list(selectors.windows_for(psychologist_profile))


def add_day_off(*, psychologist_profile, date):
    tz = selectors._tz(psychologist_profile.timezone)
    now = timezone.now()
    today = now.astimezone(tz).date()
    if date < today:
        raise DomainValidationError({"date": [DAY_OFF_PAST]})
    if date > today + DAY_OFF_MAX_AHEAD:
        raise DomainValidationError({"date": [DAY_OFF_HORIZON]})
    with transaction.atomic():
        busy = [
            s
            for s in Session.objects.select_for_update().filter(
                psychologist=psychologist_profile,
                status__in=BLOCKING_STATUSES,
                starts_at__gt=now,
                starts_at__date__gte=date - timedelta(days=1),
                starts_at__date__lte=date + timedelta(days=1),
            )
            if s.starts_at.astimezone(tz).date() == date
        ]
        if busy:
            raise DomainValidationError({"date": [DAY_OFF_BUSY]})
        try:
            with transaction.atomic():
                day_off = DayOff.objects.create(
                    psychologist=psychologist_profile, date=date
                )
        except IntegrityError as exc:
            raise DomainValidationError({"date": [DAY_OFF_EXISTS]}) from exc
        DateOverride.objects.filter(
            psychologist=psychologist_profile, date=date
        ).delete()
        return day_off


def remove_day_off(*, psychologist_profile, day_off_id):
    deleted, _ = DayOff.objects.filter(
        pk=day_off_id, psychologist=psychologist_profile
    ).delete()
    if not deleted:
        raise NotFound()


# --- calendar -------------------------------------------------------------


def _check_date(psychologist_profile, date):
    today = timezone.now().astimezone(selectors._tz(psychologist_profile.timezone))
    if date < today.date():
        raise DomainValidationError({"date": [DATE_PAST]})
    if date > today.date() + DAY_OFF_MAX_AHEAD:
        raise DomainValidationError({"date": [DAY_OFF_HORIZON]})


def set_date_override(*, psychologist_profile, date, closed=False, intervals=None):
    """Set one date: closed (a day off), or open only during `intervals`.
    Existing sessions are kept, but a date with sessions can't be closed."""
    _check_date(psychologist_profile, date)
    if closed:
        with transaction.atomic():
            _lock_psychologist(psychologist_profile)
            if not DayOff.objects.filter(
                psychologist=psychologist_profile, date=date
            ).exists():
                add_day_off(psychologist_profile=psychologist_profile, date=date)
        return
    settings = selectors.booking_settings_for(psychologist_profile)
    try:
        _check_windows(
            [{"weekday": date.weekday(), **i} for i in intervals],
            settings.session_minutes,
        )
    except DomainValidationError as exc:
        raise DomainValidationError({"intervals": exc.errors["windows"]}) from exc
    stored = [
        {
            "start_time": f"{i['start_time']:%H:%M}",
            "end_time": f"{i['end_time']:%H:%M}",
        }
        for i in sorted(intervals, key=lambda i: i["start_time"])
    ]
    with transaction.atomic():
        _lock_psychologist(psychologist_profile)
        DayOff.objects.filter(psychologist=psychologist_profile, date=date).delete()
        DateOverride.objects.update_or_create(
            psychologist=psychologist_profile,
            date=date,
            defaults={"intervals": stored},
        )


def clear_date_override(*, psychologist_profile, date):
    """Back to the weekly hours."""
    with transaction.atomic():
        removed = sum(
            model.objects.filter(psychologist=psychologist_profile, date=date).delete()[
                0
            ]
            for model in (DayOff, DateOverride)
        )
    if not removed:
        raise NotFound()


def block_slot(*, psychologist_profile, starts_at, ends_at=None):
    """Close a stretch of time (default: one session from `starts_at`)."""
    now = timezone.now()
    if ends_at is None:
        minutes = selectors.booking_settings_for(psychologist_profile).session_minutes
        ends_at = starts_at + timedelta(minutes=minutes)
    if starts_at <= now:
        raise DomainValidationError({"starts_at": [BLOCK_PAST]})
    if starts_at > now + DAY_OFF_MAX_AHEAD:
        raise DomainValidationError({"starts_at": [BLOCK_HORIZON]})
    if not BLOCK_MIN <= ends_at - starts_at <= BLOCK_MAX:
        raise DomainValidationError({"ends_at": [BLOCK_LENGTH]})
    overlap = {"starts_at__lt": ends_at, "ends_at__gt": starts_at}
    with transaction.atomic():
        _lock_psychologist(psychologist_profile)
        if Session.objects.filter(
            psychologist=psychologist_profile,
            status__in=BLOCKING_STATUSES,
            **overlap,
        ).exclude(status__in=AWAITING_STATUSES, starts_at__lte=now):
            raise DomainValidationError({"starts_at": [BLOCK_BUSY]})
        if BlockedSlot.objects.filter(
            psychologist=psychologist_profile, **overlap
        ).exists():
            raise DomainValidationError({"starts_at": [BLOCK_EXISTS]})
        return BlockedSlot.objects.create(
            psychologist=psychologist_profile, starts_at=starts_at, ends_at=ends_at
        )


def unblock_slot(*, psychologist_profile, block_id):
    deleted, _ = BlockedSlot.objects.filter(
        pk=block_id, psychologist=psychologist_profile
    ).delete()
    if not deleted:
        raise NotFound()


# --- slot statuses and time off ------------------------------------------


def _minutes(value):
    return value.hour * 60 + value.minute


def _check_range(start_time, end_time, field):
    for value in (start_time, end_time):
        if value.minute % 15 or value.second or value.microsecond:
            raise DomainValidationError({field: [RANGE_QUARTER]})
    if start_time >= end_time:
        raise DomainValidationError({field: [WINDOW_ORDER]})


def _merge(ranges):
    merged = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [tuple(r) for r in merged]


def _subtract(ranges, start, end):
    """`ranges` with [start, end) cut out."""
    pieces = []
    for a, b in ranges:
        if a < min(b, start):
            pieces.append((a, min(b, start)))
        if max(a, end) < b:
            pieces.append((max(a, end), b))
    return pieces


def _day_bounds(date, tz):
    start = datetime.combine(date, time.min, tzinfo=tz)
    return start, datetime.combine(date + timedelta(days=1), time.min, tzinfo=tz)


def _live_sessions(psychologist_profile, start, end):
    """Sessions still holding a time within [start, end)."""
    now = timezone.now()
    return [
        s
        for s in Session.objects.filter(
            psychologist=psychologist_profile,
            status__in=BLOCKING_STATUSES,
            starts_at__lt=end,
            ends_at__gt=max(start, now),
        )
        if s.effective_status in BLOCKING_STATUSES
    ]


def _busy_error(date, field):
    return DomainValidationError({field: [PAINT_BUSY.format(date=date.isoformat())]})


def _clear_blocks(psychologist_profile, start, end):
    """Remove blocks from [start, end), keeping what sticks out either side."""
    for block in BlockedSlot.objects.filter(
        psychologist=psychologist_profile, starts_at__lt=end, ends_at__gt=start
    ):
        for a, b in ((block.starts_at, start), (end, block.ends_at)):
            if a < b:
                BlockedSlot.objects.create(
                    psychologist=psychologist_profile,
                    starts_at=a,
                    ends_at=b,
                    kind=block.kind,
                )
        block.delete()


def _day_hours(psychologist_profile, date):
    """The date's open hours in minutes, after any override or day off."""
    _, intervals = selectors.open_intervals(psychologist_profile, date, date)[date]
    return [(_minutes(a), _minutes(b)) for a, b in intervals]


def _store_hours(psychologist_profile, date, hours):
    """Save the date's open hours as an override, or as a day off if none."""
    where = {"psychologist": psychologist_profile, "date": date}
    if not hours:
        DateOverride.objects.filter(**where).delete()
        DayOff.objects.get_or_create(**where)
        return
    DayOff.objects.filter(**where).delete()
    DateOverride.objects.update_or_create(
        **where,
        defaults={
            "intervals": [
                {
                    "start_time": f"{a // 60:02d}:{a % 60:02d}",
                    "end_time": f"{b // 60:02d}:{b % 60:02d}",
                }
                for a, b in hours
            ]
        },
    )


def _block(psychologist_profile, date, tz, start, end, kind):
    midnight = datetime.combine(date, time.min, tzinfo=tz)
    BlockedSlot.objects.create(
        psychologist=psychologist_profile,
        starts_at=midnight + timedelta(minutes=start),
        ends_at=midnight + timedelta(minutes=end),
        kind=kind,
    )


def set_slot_status(*, psychologist_profile, date, start_time, end_time, status):
    """Set one time range on one date to open, closed or break. The rest of
    the date is left as it was. Closed and break are blocks laid over the
    hours, so the other slot times don't move; open removes blocks and, outside
    the working hours, adds the range to that date's hours."""
    _check_date(psychologist_profile, date)
    _check_range(start_time, end_time, "end_time")
    tz = selectors._tz(psychologist_profile.timezone)
    start = datetime.combine(date, start_time, tzinfo=tz)
    end = datetime.combine(date, end_time, tzinfo=tz)
    a, b = _minutes(start_time), _minutes(end_time)
    with transaction.atomic():
        _lock_psychologist(psychologist_profile)
        if status != selectors.SlotStatus.OPEN and _live_sessions(
            psychologist_profile, start, end
        ):
            raise _busy_error(date, "status")
        _clear_blocks(psychologist_profile, start, end)
        if status == selectors.SlotStatus.OPEN:
            hours = _day_hours(psychologist_profile, date)
            if any(x <= a and b <= y for x, y in hours):
                return  # already within the hours: removing blocks was enough
            _store_hours(psychologist_profile, date, _merge([*hours, (a, b)]))
        else:
            _block(psychologist_profile, date, tz, a, b, status)


def apply_pattern(*, psychologist_profile, first, weeks, slots):
    """Set every listed weekday, in each of `weeks` weeks from `first`, to the
    pattern: what isn't listed on that day becomes closed. Weekdays not listed
    are untouched. All or nothing: refused if it would close a session."""
    _check_date(psychologist_profile, first)
    last = first + timedelta(days=weeks * 7 - 1)
    tz = selectors._tz(psychologist_profile.timezone)
    today = timezone.now().astimezone(tz).date()
    if last > today + DAY_OFF_MAX_AHEAD:
        raise DomainValidationError({"weeks": [PATTERN_HORIZON]})
    by_weekday = {}
    for slot in slots:
        _check_range(slot["start_time"], slot["end_time"], "slots")
        by_weekday.setdefault(slot["weekday"], []).append(
            (_minutes(slot["start_time"]), _minutes(slot["end_time"]), slot["status"])
        )
    for rows in by_weekday.values():
        rows.sort()
        for (_, prev_end, _), (next_start, _, _) in zip(rows, rows[1:], strict=False):
            if next_start < prev_end:
                raise DomainValidationError({"slots": [WINDOW_OVERLAP]})

    dates = [
        first + timedelta(days=n)
        for n in range(weeks * 7)
        if (first + timedelta(days=n)).weekday() in by_weekday
    ]
    with transaction.atomic():
        _lock_psychologist(psychologist_profile)
        for date in dates:
            rows = by_weekday[date.weekday()]
            hours = _merge(
                [(a, b) for a, b, s in rows if s != selectors.SlotStatus.CLOSED]
            )
            breaks = [(a, b) for a, b, s in rows if s == selectors.SlotStatus.BREAK]
            day_start, day_end = _day_bounds(date, tz)
            bookable = hours
            for a, b in breaks:
                bookable = _subtract(bookable, a, b)
            for session in _live_sessions(psychologist_profile, day_start, day_end):
                a, b = selectors.day_minutes(
                    session.starts_at, session.ends_at, date, tz
                )
                if not any(x <= a and b <= y for x, y in bookable):
                    raise _busy_error(date, "slots")
            _clear_blocks(psychologist_profile, day_start, day_end)
            _store_hours(psychologist_profile, date, hours)
            for a, b in breaks:
                _block(psychologist_profile, date, tz, a, b, BlockKind.BREAK)
    return dates


def add_leave(*, psychologist_profile, start_date, end_date, label):
    """Time off over a range of local dates. Refused while live sessions fall
    in it; afterwards no new booking is taken there."""
    tz = selectors._tz(psychologist_profile.timezone)
    today = timezone.now().astimezone(tz).date()
    if start_date < today:
        raise DomainValidationError({"start_date": [DATE_PAST]})
    if end_date < start_date:
        raise DomainValidationError({"end_date": [LEAVE_ORDER]})
    if end_date > today + DAY_OFF_MAX_AHEAD:
        raise DomainValidationError({"end_date": [DAY_OFF_HORIZON]})
    with transaction.atomic():
        _lock_psychologist(psychologist_profile)
        if selectors.leaves_for(psychologist_profile, start_date, end_date).exists():
            raise DomainValidationError({"start_date": [LEAVE_OVERLAP]})
        start, _ = _day_bounds(start_date, tz)
        _, end = _day_bounds(end_date, tz)
        if _live_sessions(psychologist_profile, start, end):
            raise DomainValidationError({"start_date": [LEAVE_BUSY]})
        return Leave.objects.create(
            psychologist=psychologist_profile,
            start_date=start_date,
            end_date=end_date,
            label=label,
        )


def remove_leave(*, psychologist_profile, leave_id):
    deleted, _ = Leave.objects.filter(
        pk=leave_id, psychologist=psychologist_profile
    ).delete()
    if not deleted:
        raise NotFound()


# --- patient --------------------------------------------------------------


def book_session(*, patient_user, starts_at, ip=None, now=None):
    now = now or timezone.now()
    with transaction.atomic():
        # Locking the patient makes the "at most 2 upcoming" rule race-free.
        profile = PatientProfile.objects.select_for_update().get(user=patient_user)
        rel = get_active_relationship(patient=profile)
        if rel is None:
            raise DomainValidationError({"relationship": [NO_PSYCHOLOGIST]})
        psych = rel.psychologist
        _lock_psychologist(psych)
        settings = selectors.booking_settings_for(psych)
        has_windows = selectors.has_hours(psych)
        if selectors.not_bookable_reason(settings, has_windows):
            raise DomainValidationError({"psychologist": [NOT_OPEN]})
        if starts_at < now + selectors.MIN_NOTICE:
            raise DomainValidationError({"starts_at": [NOTICE]})
        if starts_at > now + selectors.HORIZON:
            raise DomainValidationError({"starts_at": [HORIZON]})
        if (
            selectors.patient_upcoming_count(patient_profile=profile, now=now)
            >= selectors.MAX_UPCOMING_PER_PATIENT
        ):
            raise DomainValidationError({"non_field_errors": [LIMIT]})
        if selectors.on_leave(psych, starts_at):
            raise DomainValidationError({"starts_at": [AWAY]})
        if starts_at not in selectors.free_slots(psych, now=now):
            raise DomainValidationError({"starts_at": [SLOT_UNAVAILABLE]})
        session = Session(
            relationship=rel,
            patient=profile,
            psychologist=psych,
            fee_pkr=settings.fee_pkr,
            requested_starts_at=starts_at,
        )
        _set_times(session, starts_at, settings.session_minutes)
        try:
            with transaction.atomic():
                session.save()
        except IntegrityError as exc:  # the exclusion constraint: a race lost
            raise DomainValidationError({"starts_at": [SLOT_UNAVAILABLE]}) from exc
        _audit(patient_user, AuditAction.CREATE, session, ip)
        _email_psychologist("session_requested", emails.session_requested, session)
        _notify_psychologist(NotificationType.SESSION_REQUESTED, session)
    return session


def accept_proposal(*, patient_user, session_id, ip=None):
    now = timezone.now()

    def apply(session):
        if session.status != SessionStatus.PROPOSED:
            raise DomainValidationError({"session": [NOT_PROPOSED]})
        session.status = SessionStatus.CONFIRMED
        session.confirmed_at = now
        session.payment_required = payments.payments_enabled()
        _set_meeting(session, by_patient=True)
        session.save(update_fields=CONFIRM_FIELDS)
        _audit(patient_user, AuditAction.UPDATE, session, ip)
        _email_psychologist(
            "session_proposal_accepted", emails.session_proposal_accepted, session
        )
        _notify_psychologist(NotificationType.SESSION_PROPOSAL_ACCEPTED, session)

    return _act(now, {"pk": session_id, "patient__user": patient_user}, apply)


def reschedule_session(*, patient_user, session_id, starts_at, ip=None):
    """The patient asks for another free time: the session becomes a request
    again for the psychologist to answer (docs/decisions.md, 2026-12-27). The
    fee stays as booked. Not with money in play (an unanswered request expires
    without a refund), and not inside the late-cancellation window (moving, then
    cancelling, would dodge it)."""
    now = timezone.now()

    def apply(session):
        if session.status not in BLOCKING_STATUSES or session.starts_at <= now:
            raise DomainValidationError({"session": [NOT_MOVABLE]})
        if (
            session.status == SessionStatus.CONFIRMED
            and session.starts_at - now < selectors.FREE_CANCELLATION
        ):
            raise DomainValidationError({"session": [TOO_LATE_TO_MOVE]})
        if session.payments.exclude(
            status__in=(PaymentStatus.EXPIRED, PaymentStatus.REFUNDED)
        ).exists():
            raise DomainValidationError({"session": [PAID_CANT_MOVE]})
        psych = session.psychologist
        rel = get_active_relationship(patient=session.patient)
        if rel is None or rel.pk != session.relationship_id:
            raise DomainValidationError({"relationship": [NO_PSYCHOLOGIST]})
        _lock_psychologist(psych)
        settings = selectors.booking_settings_for(psych)
        has_windows = selectors.has_hours(psych)
        if selectors.not_bookable_reason(settings, has_windows):
            raise DomainValidationError({"psychologist": [NOT_OPEN]})
        if starts_at == session.starts_at:
            raise DomainValidationError({"starts_at": [SAME_TIME]})
        if starts_at < now + selectors.MIN_NOTICE:
            raise DomainValidationError({"starts_at": [NOTICE]})
        if starts_at > now + selectors.HORIZON:
            raise DomainValidationError({"starts_at": [HORIZON]})
        if selectors.on_leave(psych, starts_at):
            raise DomainValidationError({"starts_at": [AWAY]})
        if starts_at not in selectors.free_slots(
            psych, now=now, exclude_session_id=session.pk
        ):
            raise DomainValidationError({"starts_at": [SLOT_UNAVAILABLE]})
        _set_times(session, starts_at, settings.session_minutes)
        session.requested_starts_at = starts_at
        session.status = SessionStatus.REQUESTED
        session.confirmed_at = None
        session.payment_required = False
        session.meeting_link = ""
        try:
            with transaction.atomic():
                session.save()
        except IntegrityError as exc:
            raise DomainValidationError({"starts_at": [SLOT_UNAVAILABLE]}) from exc
        _audit(patient_user, AuditAction.UPDATE, session, ip)
        _email_psychologist("session_requested", emails.session_requested, session)
        _notify_psychologist(NotificationType.SESSION_REQUESTED, session)

    return _act(now, {"pk": session_id, "patient__user": patient_user}, apply)


def _cancel(session, by, now, note=""):
    if session.status not in BLOCKING_STATUSES or session.starts_at <= now:
        raise DomainValidationError({"session": [NOT_CANCELLABLE]})
    session.is_late_cancellation = (
        by == CancelledBy.PATIENT
        and session.status == SessionStatus.CONFIRMED
        and session.starts_at - now < selectors.FREE_CANCELLATION
    )
    session.status = SessionStatus.CANCELLED
    session.cancelled_by = by
    session.cancelled_at = now
    session.cancel_note = note
    session.meeting_link = ""
    session.save(
        update_fields=[
            "meeting_link",
            "cancel_note",
            "status",
            "cancelled_by",
            "cancelled_at",
            "is_late_cancellation",
            "updated_at",
        ]
    )
    # Refunds a paid session unless the patient cancelled late.
    payments.on_session_cancelled(session=session)


def patient_cancel_session(*, patient_user, session_id, note="", ip=None):
    now = timezone.now()

    def apply(session):
        _cancel(session, CancelledBy.PATIENT, now, note)
        _audit(patient_user, AuditAction.UPDATE, session, ip)
        _email_psychologist(
            "session_cancelled_by_patient", emails.session_cancelled_by_patient, session
        )
        _notify_psychologist(NotificationType.SESSION_CANCELLED, session)

    return _act(now, {"pk": session_id, "patient__user": patient_user}, apply)


# --- psychologist ---------------------------------------------------------


def confirm_session(*, psychologist_profile, session_id, provider=None, ip=None):
    now = timezone.now()

    def apply(session):
        if session.status != SessionStatus.REQUESTED:
            raise DomainValidationError({"session": [NOT_REQUESTED]})
        session.meeting_provider = provider or session.meeting_provider
        _set_meeting(session)
        session.status = SessionStatus.CONFIRMED
        session.confirmed_at = now
        session.payment_required = payments.payments_enabled()
        session.save(update_fields=CONFIRM_FIELDS)
        _audit(psychologist_profile.user, AuditAction.UPDATE, session, ip)
        _email_patient("session_confirmed", emails.session_confirmed, session)
        _notify_patient(NotificationType.SESSION_CONFIRMED, session)

    return _act(now, {"pk": session_id, "psychologist": psychologist_profile}, apply)


def propose_time(
    *, psychologist_profile, session_id, starts_at, provider=None, ip=None
):
    """Move a request (or an earlier proposal) to another free slot; the
    patient then accepts it or cancels."""
    now = timezone.now()

    def apply(session):
        if session.status not in AWAITING_STATUSES:
            raise DomainValidationError({"session": [NOT_REQUESTED]})
        _require_provider(
            selectors.booking_settings_for(psychologist_profile),
            provider or session.meeting_provider,
        )
        _lock_psychologist(psychologist_profile)
        if starts_at == session.starts_at:
            raise DomainValidationError({"starts_at": [SAME_TIME]})
        free = selectors.free_slots(
            psychologist_profile, now=now, exclude_session_id=session.pk
        )
        if starts_at not in free:
            raise DomainValidationError({"starts_at": [SLOT_UNAVAILABLE]})
        settings = selectors.booking_settings_for(psychologist_profile)
        _set_times(session, starts_at, settings.session_minutes)
        session.status = SessionStatus.PROPOSED
        session.meeting_provider = provider or session.meeting_provider
        try:
            with transaction.atomic():
                session.save()
        except IntegrityError as exc:
            raise DomainValidationError({"starts_at": [SLOT_UNAVAILABLE]}) from exc
        _audit(psychologist_profile.user, AuditAction.UPDATE, session, ip)
        _email_patient("session_proposed", emails.session_proposed, session)
        _notify_patient(NotificationType.SESSION_PROPOSED, session)

    return _act(now, {"pk": session_id, "psychologist": psychologist_profile}, apply)


def psychologist_cancel_session(*, psychologist_profile, session_id, ip=None):
    now = timezone.now()

    def apply(session):
        # Cancelling a request or proposal answers it: the patient sees "declined".
        was_awaiting = session.status in AWAITING_STATUSES
        _cancel(session, CancelledBy.PSYCHOLOGIST, now)
        _audit(psychologist_profile.user, AuditAction.UPDATE, session, ip)
        _email_patient(
            "session_cancelled_by_psychologist",
            emails.session_cancelled_by_psychologist,
            session,
        )
        _notify_patient(
            NotificationType.SESSION_DECLINED
            if was_awaiting
            else NotificationType.SESSION_CANCELLED,
            session,
        )

    return _act(now, {"pk": session_id, "psychologist": psychologist_profile}, apply)


OUTCOMES = (SessionStatus.COMPLETED, SessionStatus.NO_SHOW)


def mark_outcome(*, psychologist_profile, session_id, outcome, ip=None):
    now = timezone.now()

    def apply(session):
        if session.status != SessionStatus.CONFIRMED or session.ends_at > now:
            raise DomainValidationError({"session": [NOT_ENDED]})
        session.status = outcome
        session.outcome_marked_at = now
        session.save(update_fields=["status", "outcome_marked_at", "updated_at"])
        _audit(psychologist_profile.user, AuditAction.UPDATE, session, ip)
        if outcome == SessionStatus.COMPLETED:
            rewards.earn(
                patient_profile=session.patient,
                event=PointEvent.SESSION,
                source_id=session.pk,
                now=now,
            )
        _notify_patient(
            NotificationType.SESSION_COMPLETED
            if outcome == SessionStatus.COMPLETED
            else NotificationType.SESSION_NO_SHOW,
            session,
        )

    return _act(now, {"pk": session_id, "psychologist": psychologist_profile}, apply)


# --- system -------------------------------------------------------------------


def cancel_for_ended_relationship(*, relationship):
    """Called by relationships.services.end_relationship() inside its
    transaction: future sessions of that relationship are cancelled (no emails:
    the relationship ending is the news) and stale requests expire."""
    now = timezone.now()
    rows = (
        Session.objects.select_for_update(of=("self",))
        .filter(relationship=relationship, status__in=BLOCKING_STATUSES)
        .select_related("patient")
    )
    for session in rows:
        _expire_if_stale(session, now)
        if session.status in BLOCKING_STATUSES and session.starts_at > now:
            _cancel(session, CancelledBy.SYSTEM, now)
            _audit(None, AuditAction.UPDATE, session, None)
