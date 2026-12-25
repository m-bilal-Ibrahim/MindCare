"""Write-path business logic for engagement and rewards (6.13).

docs/decisions.md, 2026-12-07:
- Other modules call `earn()` right after their own write succeeds. It runs in a
  savepoint and never raises: a rewards problem can't block a check-in, a task
  or a session. Nothing about the activity is logged, only the error class.
- One award per event (a unique key on the ledger). Tasks and practices share a
  daily cap. Only today's activity counts (no backdating). Points are never taken
  back automatically; an admin can add a correction.
- Levels never go down. Reaching a voucher level grants one single-use discount.
- A patient can switch engagement off: nothing is earned or shown meanwhile.
- Lock order: patient progress row first, then voucher.
"""

import logging
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.journals.selectors import patient_today
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.rewards import selectors
from apps.rewards.catalogue import (
    BADGE_RULES,
    DAILY_CAP,
    DAILY_CAPPED_EVENTS,
    MIN_PAYABLE_PKR,
    POINTS,
    VOUCHER_DAYS,
    VOUCHER_LEVELS,
    PointEvent,
    level_for,
)
from apps.rewards.models import (
    BadgeAward,
    PatientProgress,
    PointEntry,
    RewardVoucher,
)
from apps.wellness.models import WellnessItem, WellnessKind
from core.exceptions import DomainValidationError

logger = logging.getLogger(__name__)

VOUCHER_UNAVAILABLE = "This reward can't be used."
CORRECTION_LIMIT = 1000


class NotFound(Exception):
    pass


def _locked_progress(patient_profile):
    PatientProgress.objects.get_or_create(patient=patient_profile)
    return PatientProgress.objects.select_for_update().get(patient=patient_profile)


# --- earning ---------------------------------------------------------------


def earn(*, patient_profile, event, source_id=0, local_date=None, now=None):
    """Award points for something the patient just did. Never raises."""
    try:
        with transaction.atomic():
            return award(
                patient_profile=patient_profile,
                event=event,
                source_id=source_id,
                local_date=local_date,
                now=now,
            )
    except Exception as exc:  # rewards must never block the main action
        logger.warning("rewards award failed: %s", type(exc).__name__)
        return None


def award(*, patient_profile, event, source_id=0, local_date=None, now=None):
    """The points row, or None when nothing was paid (switched off, already
    awarded, or the daily cap is used up)."""
    if event not in POINTS:
        raise ValueError("Not an earning event.")
    now = now or timezone.now()
    today = local_date or patient_today(patient_profile, now=now)
    with transaction.atomic():
        progress = _locked_progress(patient_profile)
        if not progress.enabled:
            return None
        points = POINTS[event]
        if event in DAILY_CAPPED_EVENTS:
            used = selectors.points_today(patient_profile, today, capped_only=True)
            points = min(points, DAILY_CAP - used)
            if points <= 0:
                return None
        try:
            with transaction.atomic():
                entry = PointEntry.objects.create(
                    patient=patient_profile,
                    event=event,
                    source_id=source_id,
                    local_date=today,
                    points=points,
                    created_at=now,
                )
        except IntegrityError:
            return None  # already awarded for this event
        _apply(progress, progress.total_xp + points, now, announce=True)
    return entry


def _apply(progress, new_xp, now, *, announce):
    """Store the new total, then level-ups, vouchers, badges and the longest
    streak that follow from it (progress row locked)."""
    old_level = progress.level
    progress.total_xp = max(new_xp, 0)
    progress.level = max(old_level, level_for(progress.total_xp))
    patient = progress.patient
    # The streak is measured from the patient's real today, whatever day the
    # award is for (demo and repair data are older).
    current = selectors.current_streak(patient)
    progress.longest_streak = max(progress.longest_streak, current)
    progress.save()
    for level, percent in VOUCHER_LEVELS.items():
        if level <= progress.level:
            RewardVoucher.objects.get_or_create(
                patient=patient,
                level=level,
                defaults={
                    "percent": percent,
                    "created_at": now,
                    "expires_at": now + timedelta(days=VOUCHER_DAYS),
                },
            )
    new_badges = _award_badges(progress, current, now)
    if announce:
        user_id = patient.user_id
        if progress.level > old_level:
            notify(recipients=[user_id], type=NotificationType.LEVEL_UP)
        if new_badges:
            notify(recipients=[user_id], type=NotificationType.BADGE_EARNED)


def _award_badges(progress, streak_now, now):
    patient = progress.patient
    counts = selectors.event_counts(patient)
    have = set(
        BadgeAward.objects.filter(patient=patient).values_list("code", flat=True)
    )
    earned = []
    for code, (_, kind, threshold) in BADGE_RULES.items():
        if code in have:
            continue
        if kind == "streak":
            value = max(streak_now, progress.longest_streak)
        elif kind == "level":
            value = progress.level
        else:
            value = counts.get(kind.removeprefix("count_"), 0)
        if value >= threshold:
            BadgeAward.objects.get_or_create(
                patient=patient, code=code, defaults={"awarded_at": now}
            )
            earned.append(code)
    return earned


def rebuild_progress(*, patient_profile, now=None):
    """Recompute total, level, vouchers and badges from the ledger, without
    notifications. Used for demo data and after repairs."""
    now = now or timezone.now()
    today = patient_today(patient_profile, now=now)
    with transaction.atomic():
        progress = _locked_progress(patient_profile)
        total = sum(
            PointEntry.objects.filter(patient=patient_profile).values_list(
                "points", flat=True
            )
        )
        progress.level = 1
        progress.longest_streak = selectors.longest_streak(
            selectors.active_days(patient_profile, today=today)
        )
        _apply(progress, total, now, announce=False)
    return progress


def wellness_done(*, patient_profile, item_id, now=None):
    """The patient finished a practice or routine today. Points once per item per
    day; asking again or past the daily cap pays nothing. Returns the points."""
    item = WellnessItem.objects.filter(
        pk=item_id,
        is_published=True,
        kind__in=(WellnessKind.PRACTICE, WellnessKind.ROUTINE),
    ).first()
    if item is None:
        raise NotFound()
    entry = earn(
        patient_profile=patient_profile,
        event=PointEvent.WELLNESS,
        source_id=item.pk,
        now=now,
    )
    return entry.points if entry else 0


# --- settings --------------------------------------------------------------


def set_enabled(*, patient_profile, enabled):
    with transaction.atomic():
        progress = _locked_progress(patient_profile)
        progress.enabled = bool(enabled)
        progress.save(update_fields=["enabled", "updated_at"])
    return progress


# --- admin correction ------------------------------------------------------


def add_correction(*, admin, patient_profile, points, reason, ip=None):
    """A visible, audited fix by an admin (for example, a bug paid too much)."""
    if not points or abs(points) > CORRECTION_LIMIT:
        raise DomainValidationError(
            {
                "points": [
                    f"Enter a number from -{CORRECTION_LIMIT} to {CORRECTION_LIMIT}, not 0."
                ]
            }
        )
    if not (reason or "").strip():
        raise DomainValidationError({"reason": ["Enter a reason."]})
    now = timezone.now()
    today = patient_today(patient_profile, now=now)
    with transaction.atomic():
        progress = _locked_progress(patient_profile)
        entry = PointEntry(
            patient=patient_profile,
            event=PointEvent.CORRECTION,
            local_date=today,
            points=points,
            reason=reason,
            created_at=now,
        )
        entry.save()
        record_access(
            actor=admin,
            action=AuditAction.CREATE,
            resource_type=AuditResource.REWARD_CORRECTION,
            resource_id=entry.pk,
            patient_user_id=patient_profile.user_id,
            ip=ip,
        )
        _apply(progress, progress.total_xp + points, now, announce=False)
    return entry


# --- vouchers on payments (called by apps.payments) --------------------------


def apply_voucher(*, patient_profile, voucher_id, fee_pkr, now=None):
    """Check that the patient may use this voucher on a session costing `fee_pkr`
    (call inside the payment's transaction). Returns (voucher, discount_pkr);
    the payable amount never falls below the minimum fee."""
    now = now or timezone.now()
    voucher = (
        RewardVoucher.objects.select_for_update()
        .filter(pk=voucher_id, patient=patient_profile)
        .first()
    )
    if voucher is None or (
        selectors.voucher_state(voucher, now=now) != selectors.VoucherState.AVAILABLE
    ):
        raise DomainValidationError({"voucher_id": [VOUCHER_UNAVAILABLE]})
    discount = fee_pkr * voucher.percent // 100
    payable = max(fee_pkr - discount, min(MIN_PAYABLE_PKR, fee_pkr))
    return voucher, fee_pkr - payable
