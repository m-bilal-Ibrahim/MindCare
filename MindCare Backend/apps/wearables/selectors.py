"""Read-path logic for sensor data (docs/decisions.md, 2026-12-14).

Nothing here checks who is asking: the views give a patient their own profile,
and services.read_for_psychologist() does the ownership, consent, care-start and
audit steps before calling these.

No medical threshold exists anywhere in this file (project-vision section 27):
values are reported as measured, and comparisons are only against a goal that a
patient or psychologist chose.
"""

import json
from datetime import UTC, datetime, time, timedelta

from apps.journals.selectors import patient_today
from apps.relationships.selectors import get_active_relationship
from apps.reports.selectors import patient_tz
from apps.wearables.models import (
    GoalSource,
    SensorConsent,
    SensorDay,
    SensorDevice,
    SensorGoal,
    SensorHour,
    SleepLog,
)
from apps.wellness.selectors import published_items

SUMMARY_WINDOWS = (7, 30, 90, 365)
PREFILL_DAYS = 7
SUGGESTION_ITEMS = 3
SUGGESTION_NOTE = "These are general resources, not a personal plan."


def consent_for(*, patient_profile):
    return SensorConsent.objects.filter(patient=patient_profile).first()


def has_consent(*, patient_profile):
    return SensorConsent.objects.filter(patient=patient_profile, granted=True).exists()


def active_device(*, patient_profile):
    return SensorDevice.objects.filter(
        patient=patient_profile, unpaired_at__isnull=True
    ).first()


def devices_not_synced(*, patient_ids, before):
    """{patient_id: last upload (or pairing) time} for patients with sharing on
    whose band has been quiet since `before`. No encrypted column is read."""
    rows = SensorDevice.objects.filter(
        patient_id__in=patient_ids,
        unpaired_at__isnull=True,
        patient__sensor_consent__granted=True,
    ).values_list("patient_id", "last_synced_at", "paired_at")
    return {
        patient_id: synced or paired
        for patient_id, synced, paired in rows
        if (synced or paired) < before
    }


def local_bounds(patient_profile, start, end):
    """[start of local day `start`, start of the day after `end`) in UTC."""
    tz = patient_tz(patient_profile)
    lo = datetime.combine(start, time.min, tzinfo=tz)
    hi = datetime.combine(end + timedelta(days=1), time.min, tzinfo=tz)
    return lo.astimezone(UTC), hi.astimezone(UTC)


def _sample(at, values):
    heart_rate, breathing_rate, steps = values
    return {
        "at": at,
        "heart_rate": heart_rate,
        "breathing_rate": breathing_rate,
        "steps": steps,
    }


def samples_between(*, patient_profile, lo, hi):
    """Minute samples with lo <= at < hi, oldest first."""
    rows = SensorHour.objects.filter(
        patient=patient_profile,
        hour_start__gte=lo.replace(minute=0, second=0, microsecond=0),
        hour_start__lt=hi,
    ).order_by("hour_start")
    found = []
    for row in rows:
        minutes = json.loads(row.data)
        for minute in sorted(minutes, key=int):
            at = row.hour_start + timedelta(minutes=int(minute))
            if lo <= at < hi:
                found.append(_sample(at, minutes[minute]))
    return found


def day_samples(*, patient_profile, on):
    lo, hi = local_bounds(patient_profile, on, on)
    return samples_between(patient_profile=patient_profile, lo=lo, hi=hi)


def latest_sample(*, patient_profile, since=None):
    """The newest minute, or None; `since` hides anything older."""
    row = (
        SensorHour.objects.filter(patient=patient_profile)
        .order_by("-hour_start")
        .first()
    )
    if row is None:
        return None
    minutes = json.loads(row.data)
    minute = max(minutes, key=int)
    at = row.hour_start + timedelta(minutes=int(minute))
    if since and at < since:
        return None
    return _sample(at, minutes[minute])


def day_summaries(*, patient_profile, start, end):
    """Stored summaries for the local days start..end, oldest first."""
    rows = SensorDay.objects.filter(
        patient=patient_profile, local_date__gte=start, local_date__lte=end
    ).order_by("local_date")
    return [{"date": row.local_date, **json.loads(row.data)} for row in rows]


def sleep_logs(*, patient_profile, start, end):
    rows = SleepLog.objects.filter(
        patient=patient_profile, local_date__gte=start, local_date__lte=end
    ).order_by("local_date")
    return [{"date": row.local_date, "hours": float(row.hours)} for row in rows]


def effective_goals(*, patient_profile):
    """{"daily_steps": {"value", "set_by"} | None, "sleep_hours": ...}. The
    current psychologist's value wins; a former psychologist's is ignored."""
    rows = {
        row.source: row for row in SensorGoal.objects.filter(patient=patient_profile)
    }
    theirs = rows.get(GoalSource.PSYCHOLOGIST)
    if theirs:
        current = get_active_relationship(patient=patient_profile)
        if current is None or current.psychologist_id != theirs.psychologist_id:
            theirs = None
    mine = rows.get(GoalSource.PATIENT)
    goals = {}
    for field, cast in (("daily_steps", int), ("sleep_hours", float)):
        goals[field] = None
        for row in (theirs, mine):
            value = getattr(row, field, None)
            if value is not None:
                goals[field] = {"value": cast(value), "set_by": row.source}
                break
    return goals


def steps_on(*, patient_profile, on):
    days = day_summaries(patient_profile=patient_profile, start=on, end=on)
    return days[0]["steps"] if days else 0


def suggestions(*, patient_profile, now=None):
    """Published library items for a goal that isn't met: today's steps, or the
    night logged for today or yesterday. No goal, no suggestion."""
    today = patient_today(patient_profile, now=now)
    goals = effective_goals(patient_profile=patient_profile)
    found = []
    steps = goals["daily_steps"]
    if steps and steps_on(patient_profile=patient_profile, on=today) < steps["value"]:
        found.append(("activity", "exercise"))
    sleep = goals["sleep_hours"]
    if sleep:
        nights = sleep_logs(
            patient_profile=patient_profile, start=today - timedelta(days=1), end=today
        )
        if nights and nights[-1]["hours"] < sleep["value"]:
            found.append(("sleep", "sleep"))
    return [
        {
            "kind": kind,
            "items": list(published_items(category=category)[:SUGGESTION_ITEMS]),
        }
        for kind, category in found
    ]


def mean(values, digits=0):
    values = [v for v in values if v is not None]
    if not values:
        return None
    result = round(sum(values) / len(values), digits)
    return int(result) if digits == 0 else result


def totals(days, nights):
    """Averages over the days that have data (a day without the band isn't a
    day with no steps)."""
    return {
        "days_with_data": len(days),
        "worn_minutes": sum(d["worn_minutes"] for d in days),
        "steps_total": sum(d["steps"] for d in days),
        "average_daily_steps": mean([d["steps"] for d in days]),
        "resting_heart_rate": mean([d["resting_heart_rate"] for d in days]),
        "resting_breathing_rate": mean([d["resting_breathing_rate"] for d in days]),
        "nights_logged": len(nights),
        "average_sleep_hours": mean([n["hours"] for n in nights], 1),
    }


def ai_prefill(*, patient_profile, start, end):
    """Values for the psychologist's AI-draft form (6.6), under the form's own
    keys. The psychologist sees and can change them before asking for a draft."""
    days = day_summaries(patient_profile=patient_profile, start=start, end=end)
    nights = sleep_logs(patient_profile=patient_profile, start=start, end=end)
    values = totals(days, nights)
    return {
        "Heart Rate (bpm)": values["resting_heart_rate"],
        "Breathing Rate (breaths/min)": values["resting_breathing_rate"],
        "Sleep Hours": values["average_sleep_hours"],
        "days_with_data": values["days_with_data"],
        "nights_logged": values["nights_logged"],
    }
