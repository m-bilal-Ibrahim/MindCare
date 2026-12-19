"""Fictional sensor history for demo patient 1 (6.5), added once.

The band does not need to exist: 30 days of clearly fake minute readings between
07:00 and 23:00 local time (a morning walk, a lunch walk, still evenings), a
night's sleep per day, a pairing, consent and goals from the demo psychologist.
Values are made up and follow no medical pattern. Called by
apps/accounts/demo.py; `manage.py simulate_sensor` covers live uploads.
"""

import random
from datetime import UTC, datetime, time, timedelta

from django.utils import timezone

from apps.reports.selectors import patient_tz
from apps.wearables import services
from apps.wearables.models import SensorConsent, SensorDevice, SensorHour, SleepLog

DEMO_DAYS = 30
DEMO_DEVICE_ID = "DEMO-BAND-0001"
WALKS = ((8 * 60, 30), (13 * 60, 20), (18 * 60 + 30, 40))  # start minute, length


def _day_samples(rng, day, tz, until):
    samples = []
    for minute in range(7 * 60, 23 * 60):
        at = datetime.combine(
            day, time(minute // 60, minute % 60), tzinfo=tz
        ).astimezone(UTC)
        if at > until:
            break
        walking = any(start <= minute < start + length for start, length in WALKS)
        steps = rng.randint(60, 110) if walking else 0
        heart = rng.randint(88, 112) if walking else rng.randint(60, 76)
        breathing = rng.randint(17, 22) if walking else rng.randint(12, 16)
        samples.append((at, [heart, breathing, steps]))
    return samples


def ensure_demo_sensors(*, patient_profile, relationship, now=None):
    """Idempotent: does nothing once the patient has any sensor reading."""
    if SensorHour.objects.filter(patient=patient_profile).exists():
        return
    now = now or timezone.now()
    tz = patient_tz(patient_profile)
    rng = random.Random(65)
    first = now - timedelta(days=DEMO_DAYS + 1)
    SensorConsent.objects.update_or_create(
        patient=patient_profile,
        defaults={
            "granted": True,
            "version": services.CONSENT_VERSION,
            "granted_at": first,
        },
    )
    SensorDevice.objects.filter(patient=patient_profile).delete()
    SensorDevice.objects.create(
        patient=patient_profile,
        identifier=DEMO_DEVICE_ID,
        name="MindBand demo",
        firmware_version="0.1-demo",
        battery_percent=78,
        paired_at=first,
        last_synced_at=now,
    )
    today = now.astimezone(tz).date()
    for back in range(DEMO_DAYS, -1, -1):
        day = today - timedelta(days=back)
        services.store_samples(
            patient_profile=patient_profile,
            samples=_day_samples(rng, day, tz, until=now),
        )
        if back:
            hours = round(5.5 + rng.random() * 2.5, 1)
            SleepLog.objects.update_or_create(
                patient=patient_profile, local_date=day, defaults={"hours": str(hours)}
            )
    services.set_psychologist_goals(
        psychologist_user=relationship.psychologist.user,
        relationship_id=relationship.pk,
        daily_steps=6000,
        sleep_hours=7.5,
    )
