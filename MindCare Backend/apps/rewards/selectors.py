"""Read-path queries for engagement and rewards (6.13).

Everything starts from the patient's own profile. Streaks and today's points
are derived from the ledger, not stored, so they can't drift.
"""

from datetime import timedelta

from django.db.models import Count, Sum
from django.utils import timezone

from apps.journals.selectors import patient_today
from apps.payments.models import PaymentStatus
from apps.recommendations.models import TaskCompletion
from apps.rewards.catalogue import (
    BADGE_RULES,
    DAILY_CAP,
    DAILY_CAPPED_EVENTS,
    LEVELS,
    MAX_LEVEL,
    Badge,
    PointEvent,
    xp_for_level,
)
from apps.rewards.models import BadgeAward, PatientProgress, PointEntry, RewardVoucher

STREAK_LOOKBACK_DAYS = 400
REST_GAP_DAYS = 7  # one rest day is forgiven in any 7 consecutive days

# A payment holding a voucher: open ones reserve it, a paid one uses it up. An
# expired, refunded or failed payment gives it back.
RESERVING = (PaymentStatus.PENDING, PaymentStatus.AWAITING_CONFIRMATION)
USING = (PaymentStatus.PAID,)


class VoucherState:
    AVAILABLE = "available"
    IN_USE = "in_use"
    USED = "used"
    EXPIRED = "expired"


def streak(days, today):
    """Consecutive active days ending today (or yesterday, if today isn't done
    yet). One missing day in any 7 is forgiven as a rest day and not counted."""
    day = today if today in days else today - timedelta(days=1)
    count = 0
    last_rest = None
    while True:
        if day in days:
            count += 1
        elif (day - timedelta(days=1)) in days and (
            last_rest is None or (last_rest - day).days >= REST_GAP_DAYS
        ):
            last_rest = day
        else:
            return count
        day -= timedelta(days=1)


def longest_streak(days):
    return max((streak(days, d) for d in days), default=0)


def active_days(patient_profile, *, today=None):
    since = (today or patient_today(patient_profile)) - timedelta(
        days=STREAK_LOOKBACK_DAYS
    )
    return set(
        PointEntry.objects.filter(patient=patient_profile, local_date__gte=since)
        .exclude(event=PointEvent.CORRECTION)
        .values_list("local_date", flat=True)
        .distinct()
    )


def current_streak(patient_profile, *, today=None):
    today = today or patient_today(patient_profile)
    return streak(active_days(patient_profile, today=today), today)


def get_progress(patient_profile):
    return PatientProgress.objects.filter(patient=patient_profile).first()


def points_today(patient_profile, today, *, capped_only=False):
    rows = PointEntry.objects.filter(patient=patient_profile, local_date=today)
    if capped_only:
        rows = rows.filter(event__in=DAILY_CAPPED_EVENTS)
    return rows.aggregate(total=Sum("points"))["total"] or 0


def level_info(progress):
    level = progress.level
    nxt = level + 1 if level < MAX_LEVEL else None
    start = xp_for_level(level)
    return {
        "level": level,
        "xp": progress.total_xp,
        "level_start_xp": start,
        "next_level": nxt,
        "next_level_xp": xp_for_level(nxt) if nxt else None,
        "xp_to_next": (xp_for_level(nxt) - progress.total_xp) if nxt else 0,
    }


def summary(patient_profile, *, now=None):
    progress = get_progress(patient_profile)
    if progress is not None and not progress.enabled:
        return {"enabled": False}
    if progress is None:
        progress = PatientProgress(patient=patient_profile)
    now = now or timezone.now()
    today = patient_today(patient_profile, now=now)
    days = active_days(patient_profile, today=today)
    info = level_info(progress)
    capped_today = points_today(patient_profile, today, capped_only=True)
    return {
        "enabled": True,
        **info,
        "current_streak": streak(days, today),
        "longest_streak": max(progress.longest_streak, longest_streak(days)),
        "active_today": today in days,
        "points_today": points_today(patient_profile, today),
        "daily_cap": DAILY_CAP,
        "daily_cap_left": max(DAILY_CAP - capped_today, 0),
        "badges_earned": BadgeAward.objects.filter(patient=patient_profile).count(),
        "badges_total": len(BADGE_RULES),
        "exercises_completed": TaskCompletion.objects.filter(
            task__goal__plan__patient=patient_profile
        ).count(),
        "vouchers_available": sum(
            1
            for v in vouchers(patient_profile, now=now)
            if v["state"] == VoucherState.AVAILABLE
        ),
    }


def levels():
    return [{"level": number, "xp_needed": needed} for number, needed in LEVELS]


def history(patient_profile):
    return PointEntry.objects.filter(patient=patient_profile).exclude(points=0)


def badges(patient_profile):
    earned = {
        b.code: b.awarded_at for b in BadgeAward.objects.filter(patient=patient_profile)
    }
    return [
        {
            "code": code,
            "title": Badge(code).label,
            "description": BADGE_RULES[code][0],
            "earned_at": earned.get(code),
        }
        for code in Badge.values
    ]


def event_counts(patient_profile):
    rows = (
        PointEntry.objects.filter(patient=patient_profile)
        .values("event")
        .annotate(n=Count("id"))
    )
    return {row["event"]: row["n"] for row in rows}


def voucher_state(voucher, *, now=None, statuses=None):
    """`statuses`: the statuses of payments holding this voucher (prefetched or
    read here)."""
    now = now or timezone.now()
    if statuses is None:
        statuses = list(voucher.payments.values_list("status", flat=True))
    if any(s in USING for s in statuses):
        return VoucherState.USED
    if any(s in RESERVING for s in statuses):
        return VoucherState.IN_USE
    if voucher.expires_at <= now:
        return VoucherState.EXPIRED
    return VoucherState.AVAILABLE


def vouchers(patient_profile, *, now=None):
    now = now or timezone.now()
    rows = RewardVoucher.objects.filter(patient=patient_profile).prefetch_related(
        "payments"
    )
    return [
        {
            "id": v.pk,
            "level": v.level,
            "percent": v.percent,
            "created_at": v.created_at,
            "expires_at": v.expires_at,
            "state": voucher_state(
                v, now=now, statuses=[p.status for p in v.payments.all()]
            ),
        }
        for v in rows
    ]
