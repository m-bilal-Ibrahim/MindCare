"""Write-path logic for sensor data (docs/decisions.md, 2026-12-14).

- Nothing is stored without the patient's consent; withdrawing stops uploads and
  hides the data from the psychologist. Deleting it is a separate action.
- One active band per patient. The App uploads minute samples; a resent or
  overlapping minute is ignored (the first value wins), and a bad sample is
  refused on its own so it can't block the rest of the queue.
- Audited (fail closed): every psychologist read, consent, pairing, goals set by
  a psychologist, sleep entries, deletes, and uploads once per day. Never a value.
- Nothing here raises an alarm or triggers SOS from a measurement
  (project-vision section 27). Reminders compare only with chosen goals.
"""

import json
from datetime import UTC, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.journals.selectors import patient_today
from apps.notifications.models import NotificationType, ReminderKind, SentReminder
from apps.notifications.selectors import reminder_preferences_by_user
from apps.notifications.services import notify
from apps.relationships.selectors import psychologist_patient
from apps.reports.selectors import care_started_on, patient_tz
from apps.wearables import selectors
from apps.wearables.models import (
    DEVICE_ID_VALIDATOR,
    FIRMWARE_VALIDATOR,
    MINUTE_RETENTION_DAYS,
    SUMMARY_RETENTION_DAYS,
    GoalSource,
    SensorConsent,
    SensorDay,
    SensorDevice,
    SensorGoal,
    SensorHour,
    SleepLog,
)
from core.exceptions import DomainValidationError
from core.validators import (
    FreeTextValidator,
    normalize_single_line,
    number_message,
    whole_number_message,
)

CONSENT_VERSION = "2026-12-14"
CONSENT_TEXT = (
    "MindCare will keep the heart rate, breathing rate and step readings from "
    "your band, and the sleep hours you enter. They are encrypted. You can see "
    "them, and so can your current psychologist, from the day your care started. "
    "Admins cannot. Minute readings are deleted after 90 days and daily "
    "summaries after a year. This is not a medical device and nobody is watching "
    "the readings for emergencies. You can turn this off or delete your data at "
    "any time."
)

MAX_SAMPLES = 500
MAX_AGE = timedelta(days=7)
CLOCK_SKEW = timedelta(minutes=5)
# Plausibility ranges for a sensor value (the AI form's own), not health limits.
SAMPLE_RANGES = {
    "heart_rate": ("Heart rate", 30, 220),
    "breathing_rate": ("Breathing rate", 5, 60),
    "steps": ("Steps", 0, 300),
}
SLEEP_HOURS_MAX = 24
SLEEP_BACKDATE_DAYS = 7
STEPS_REMINDER_HOURS = range(18, 22)  # patient's local time, before quiet hours


class ConsentRequired(Exception):
    code = "consent_required"
    message = "Turn on sensor data sharing before using your band."


class BandNotPaired(Exception):
    code = "band_not_paired"
    message = "Pair this band with your account first."


class NotYourPatient(Exception):
    pass


def _error(field, message):
    return DomainValidationError({field: [message]})


def _audit(actor, patient_profile, action, resource, resource_id="", ip=None):
    record_access(
        actor=actor,
        action=action,
        resource_type=resource,
        resource_id=resource_id,
        patient_user_id=patient_profile.user_id,
        ip=ip,
    )


def _lock(patient_profile):
    """Serialise writes for one patient (parallel uploads, pairing)."""
    type(patient_profile).objects.select_for_update().filter(
        pk=patient_profile.pk
    ).first()


# --- consent and pairing ------------------------------------------------------


def _set_consent(patient_profile, row, ip):
    row.save()
    _audit(
        patient_profile.user,
        patient_profile,
        AuditAction.UPDATE,
        AuditResource.SENSOR_CONSENT,
        row.pk,
        ip,
    )


def give_consent(*, patient_profile, version, ip=None, now=None):
    if version != CONSENT_VERSION:
        raise _error(
            "version", "The consent text has changed. Read it and agree again."
        )
    with transaction.atomic():
        _lock(patient_profile)
        row = selectors.consent_for(patient_profile=patient_profile)
        row = row or SensorConsent(patient=patient_profile)
        if not row.granted or row.version != version:
            row.granted = True
            row.version = version
            row.granted_at = now or timezone.now()
            _set_consent(patient_profile, row, ip)
    return row


def withdraw_consent(*, patient_profile, ip=None, now=None):
    with transaction.atomic():
        _lock(patient_profile)
        row = selectors.consent_for(patient_profile=patient_profile)
        if row and row.granted:
            row.granted = False
            row.withdrawn_at = now or timezone.now()
            _set_consent(patient_profile, row, ip)
    return row


def _clean(validator, value, field):
    try:
        validator(value)
    except ValidationError as exc:
        raise DomainValidationError({field: list(exc.messages)}) from exc
    return value


def pair_device(
    *, patient_profile, identifier, name="", firmware_version="", ip=None, now=None
):
    """Register the band. Pairing another one replaces it; pairing the same one
    again only updates its details."""
    identifier = _clean(DEVICE_ID_VALIDATOR, (identifier or "").strip(), "device_id")
    name = normalize_single_line(name or "")
    if name:
        _clean(FreeTextValidator("Device name", 2, 40), name, "name")
    if firmware_version:
        _clean(FIRMWARE_VALIDATOR, firmware_version, "firmware_version")
    now = now or timezone.now()
    with transaction.atomic():
        _lock(patient_profile)
        if not selectors.has_consent(patient_profile=patient_profile):
            raise ConsentRequired()
        device = selectors.active_device(patient_profile=patient_profile)
        if device and device.identifier == identifier:
            device.name = name
            device.firmware_version = firmware_version
            device.save(update_fields=["name", "firmware_version"])
            return device
        if device:
            device.unpaired_at = now
            device.save(update_fields=["unpaired_at"])
        device = SensorDevice.objects.create(
            patient=patient_profile,
            identifier=identifier,
            name=name,
            firmware_version=firmware_version,
            paired_at=now,
        )
        _audit(
            patient_profile.user,
            patient_profile,
            AuditAction.CREATE,
            AuditResource.SENSOR_DEVICE,
            device.pk,
            ip,
        )
    return device


def unpair_device(*, patient_profile, ip=None, now=None):
    """Returns False if no band was paired."""
    with transaction.atomic():
        _lock(patient_profile)
        device = selectors.active_device(patient_profile=patient_profile)
        if device is None:
            return False
        device.unpaired_at = now or timezone.now()
        device.save(update_fields=["unpaired_at"])
        _audit(
            patient_profile.user,
            patient_profile,
            AuditAction.DELETE,
            AuditResource.SENSOR_DEVICE,
            device.pk,
            ip,
        )
    return True


# --- uploads ------------------------------------------------------------------


def _check_time(raw, *, now, consent):
    at = None
    try:
        at = parse_datetime(str(raw or ""))
    except ValueError:
        pass
    if at is None or at.tzinfo is None:
        return None, "Time must be a date and time with a timezone."
    at = at.astimezone(UTC).replace(second=0, microsecond=0)
    if at > now + CLOCK_SKEW:
        return None, "Time can't be in the future."
    if at < now - MAX_AGE:
        return None, "Readings older than 7 days are not accepted."
    if consent.withdrawn_at and at < consent.granted_at - CLOCK_SKEW:
        return None, "This was recorded while sensor sharing was off."
    return at, None


def _check_sample(raw, *, now, consent):
    """((minute as aware UTC datetime, [hr, br, steps]), None) or
    (None, {field: [messages]})."""
    if not isinstance(raw, dict):
        return None, {"non_field_errors": ["Each sample must be an object."]}
    unknown = sorted(set(raw) - {"at", *SAMPLE_RANGES})
    if unknown:
        return None, {key: ["This field can't be set."] for key in unknown}
    errors = {}
    at, problem = _check_time(raw.get("at"), now=now, consent=consent)
    if problem:
        errors["at"] = [problem]
    values = []
    for field, (label, low, high) in SAMPLE_RANGES.items():
        value = raw.get(field)
        if value is not None and (type(value) is not int or not low <= value <= high):
            errors[field] = [whole_number_message(label, low, high)]
        values.append(value)
    if not errors and all(v is None for v in values):
        errors["non_field_errors"] = [
            "Send a heart rate, a breathing rate or a step count."
        ]
    if errors:
        return None, errors
    return (at, values), None


def store_samples(*, patient_profile, samples):
    """Merge checked (minute, [hr, br, steps]) pairs into the hour rows and
    rebuild the touched days. Returns (accepted, duplicates). The caller holds
    the patient lock (also used by seed_demo to back-fill history)."""
    by_hour = {}
    for at, values in samples:
        by_hour.setdefault(at.replace(minute=0), []).append((str(at.minute), values))
    rows = {
        row.hour_start: row
        for row in SensorHour.objects.filter(
            patient=patient_profile, hour_start__in=by_hour
        )
    }
    accepted = duplicates = 0
    days = set()
    tz = patient_tz(patient_profile)
    for hour, entries in by_hour.items():
        row = rows.get(hour)
        minutes = json.loads(row.data) if row else {}
        added = 0
        for minute, values in entries:
            if minute in minutes:
                duplicates += 1
                continue
            minutes[minute] = values
            added += 1
            days.add((hour + timedelta(minutes=int(minute))).astimezone(tz).date())
        if not added:
            continue
        accepted += added
        data = json.dumps(minutes, separators=(",", ":"))
        if row:
            row.data = data
            row.save(update_fields=["data"])
        else:
            SensorHour.objects.create(
                patient=patient_profile, hour_start=hour, data=data
            )
    for day in days:
        _rebuild_day(patient_profile, day)
    return accepted, duplicates


def _summary(samples):
    def stats(key):
        values = [s[key] for s in samples if s[key] is not None]
        if not values:
            return None
        return {
            "average": selectors.mean(values),
            "min": min(values),
            "max": max(values),
        }

    # "Resting" means a minute with no steps: an engineering definition.
    still = [s for s in samples if s["steps"] == 0]
    return {
        "worn_minutes": len(samples),
        "steps": sum(s["steps"] or 0 for s in samples),
        "heart_rate": stats("heart_rate"),
        "breathing_rate": stats("breathing_rate"),
        "resting_heart_rate": selectors.mean([s["heart_rate"] for s in still]),
        "resting_breathing_rate": selectors.mean([s["breathing_rate"] for s in still]),
    }


def _rebuild_day(patient_profile, day):
    samples = selectors.day_samples(patient_profile=patient_profile, on=day)
    data = json.dumps(_summary(samples), separators=(",", ":"))
    SensorDay.objects.update_or_create(
        patient=patient_profile, local_date=day, defaults={"data": data}
    )


def ingest_readings(
    *,
    patient_profile,
    device_id,
    samples,
    battery_percent=None,
    firmware_version="",
    ip=None,
    now=None,
):
    """Store a batch from the paired band. Returns
    {"accepted", "duplicates", "rejected": [{"index", "errors"}]}."""
    if not 1 <= len(samples) <= MAX_SAMPLES:
        raise _error("samples", f"Send between 1 and {MAX_SAMPLES} samples.")
    if firmware_version:
        _clean(FIRMWARE_VALIDATOR, firmware_version, "firmware_version")
    now = now or timezone.now()
    with transaction.atomic():
        _lock(patient_profile)
        consent = selectors.consent_for(patient_profile=patient_profile)
        if consent is None or not consent.granted:
            raise ConsentRequired()
        device = selectors.active_device(patient_profile=patient_profile)
        if device is None or device.identifier != device_id:
            raise BandNotPaired()
        checked, rejected = [], []
        for index, raw in enumerate(samples):
            sample, errors = _check_sample(raw, now=now, consent=consent)
            if errors:
                rejected.append({"index": index, "errors": errors})
            else:
                checked.append(sample)
        accepted, duplicates = store_samples(
            patient_profile=patient_profile, samples=checked
        )
        device.last_synced_at = now
        if battery_percent is not None:
            device.battery_percent = battery_percent
        if firmware_version:
            device.firmware_version = firmware_version
        today = patient_today(patient_profile, now=now)
        if accepted and device.last_audit_on != today:
            device.last_audit_on = today
            _audit(
                patient_profile.user,
                patient_profile,
                AuditAction.CREATE,
                AuditResource.SENSOR_DATA,
                device.pk,
                ip,
            )
        device.save()
        _remind_steps(patient_profile, now=now)
    return {"accepted": accepted, "duplicates": duplicates, "rejected": rejected}


def delete_sensor_data(*, patient_profile, ip=None):
    """Delete every reading, summary and sleep log. Consent, the band and goals
    stay."""
    with transaction.atomic():
        _lock(patient_profile)
        _audit(
            patient_profile.user,
            patient_profile,
            AuditAction.DELETE,
            AuditResource.SENSOR_DATA,
            ip=ip,
        )
        for model in (SensorHour, SensorDay, SleepLog):
            model.objects.filter(patient=patient_profile).delete()


# --- sleep, goals and reminders -----------------------------------------------


def log_sleep(*, patient_profile, hours, on=None, ip=None, now=None):
    """One entry per local day (the night before it); saving again replaces it."""
    today = patient_today(patient_profile, now=now)
    on = on or today
    if on > today:
        raise _error("date", "Date can't be in the future.")
    if on < today - timedelta(days=SLEEP_BACKDATE_DAYS):
        raise _error("date", f"Date can't be more than {SLEEP_BACKDATE_DAYS} days ago.")
    if not 0 <= hours <= SLEEP_HOURS_MAX:
        raise _error("hours", number_message("Sleep hours", 0, SLEEP_HOURS_MAX))
    hours = round(float(hours), 1)
    with transaction.atomic():
        _lock(patient_profile)
        if not selectors.has_consent(patient_profile=patient_profile):
            raise ConsentRequired()
        row, created = SleepLog.objects.update_or_create(
            patient=patient_profile, local_date=on, defaults={"hours": str(hours)}
        )
        _audit(
            patient_profile.user,
            patient_profile,
            AuditAction.CREATE if created else AuditAction.UPDATE,
            AuditResource.SLEEP_LOG,
            row.pk,
            ip,
        )
        goal = selectors.effective_goals(patient_profile=patient_profile)["sleep_hours"]
        if on == today and goal and hours < goal["value"]:
            _remind(
                patient_profile,
                ReminderKind.SENSOR_SLEEP,
                NotificationType.SENSOR_SLEEP_TIP,
                today,
            )
    return {"date": on, "hours": hours}


def _remind(patient_profile, kind, type, today):
    """At most one of each a day, unless the patient turned it off."""
    user_id = patient_profile.user_id
    if not reminder_preferences_by_user(user_ids=[user_id])[user_id].sensor_reminders:
        return
    _, created = SentReminder.objects.get_or_create(
        user_id=user_id, kind=kind, target_id=0, slot=today.isoformat()
    )
    if created:
        notify(recipients=[user_id], type=type)


def _remind_steps(patient_profile, *, now):
    local = now.astimezone(patient_tz(patient_profile))
    if local.hour not in STEPS_REMINDER_HOURS:
        return
    goal = selectors.effective_goals(patient_profile=patient_profile)["daily_steps"]
    if goal is None:
        return
    today = local.date()
    if selectors.steps_on(patient_profile=patient_profile, on=today) < goal["value"]:
        _remind(
            patient_profile,
            ReminderKind.SENSOR_STEPS,
            NotificationType.SENSOR_STEPS_REMINDER,
            today,
        )


def _save_goal(patient_profile, source, psychologist, changes):
    goal = SensorGoal.objects.filter(patient=patient_profile, source=source).first()
    if goal is None:
        goal = SensorGoal(patient=patient_profile, source=source)
    elif goal.psychologist_id != getattr(psychologist, "pk", None):
        goal.daily_steps = goal.sleep_hours = None  # a new psychologist
    goal.psychologist = psychologist
    for field, value in changes.items():
        setattr(goal, field, value)
    goal.save()
    return goal


def set_patient_goals(*, patient_profile, **changes):
    """`daily_steps` and / or `sleep_hours`; None clears one."""
    with transaction.atomic():
        _lock(patient_profile)
        _save_goal(patient_profile, GoalSource.PATIENT, None, changes)
    return selectors.effective_goals(patient_profile=patient_profile)


def _current_patient(psychologist_user, relationship_id):
    relationship = psychologist_patient(
        psychologist_user=psychologist_user, relationship_id=relationship_id
    )
    if relationship is None:
        raise NotYourPatient()
    return relationship


def set_psychologist_goals(*, psychologist_user, relationship_id, ip=None, **changes):
    relationship = _current_patient(psychologist_user, relationship_id)
    profile = relationship.patient
    with transaction.atomic():
        _lock(profile)
        goal = _save_goal(
            profile, GoalSource.PSYCHOLOGIST, relationship.psychologist, changes
        )
        _audit(
            psychologist_user,
            profile,
            AuditAction.UPDATE,
            AuditResource.SENSOR_GOAL,
            goal.pk,
            ip,
        )
    return selectors.effective_goals(patient_profile=profile)


def read_for_psychologist(
    *, psychologist_user, relationship_id, read, ip=None, now=None
):
    """Run `read(profile, shared, first_day, today)` for the CURRENT assigned
    psychologist, audited in the same transaction (fail closed). `shared` is the
    patient's consent; `first_day` is the day this pair's care started, so data
    from before it is never returned."""
    relationship = _current_patient(psychologist_user, relationship_id)
    profile = relationship.patient
    with transaction.atomic():
        data = read(
            profile,
            selectors.has_consent(patient_profile=profile),
            care_started_on(relationship),
            patient_today(profile, now=now),
        )
        _audit(
            psychologist_user,
            profile,
            AuditAction.VIEW,
            AuditResource.SENSOR_DATA,
            ip=ip,
        )
    return data


# --- retention ----------------------------------------------------------------


def purge_old_sensor_data(*, now=None):
    """Run by `run_maintenance` (no encryption key needed: it only deletes).
    Returns how many rows went."""
    now = now or timezone.now()
    summary_cutoff = now.date() - timedelta(days=SUMMARY_RETENTION_DAYS)
    deleted = SensorHour.objects.filter(
        hour_start__lt=now - timedelta(days=MINUTE_RETENTION_DAYS)
    ).delete()[0]
    deleted += SensorDay.objects.filter(local_date__lt=summary_cutoff).delete()[0]
    deleted += SleepLog.objects.filter(local_date__lt=summary_cutoff).delete()[0]
    return deleted
