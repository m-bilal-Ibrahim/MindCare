"""6.5 service rules: consent, merge and resend, daily summaries, retention,
goals and reminders."""

from datetime import UTC, date, datetime, timedelta

from django.core.cache import cache
from django.db import connection
from django.test import TestCase

from apps.audit.models import AccessLog, AuditAction, AuditResource
from apps.notifications.models import Notification, NotificationType
from apps.notifications.services import (
    run_maintenance,
    send_reminders,
    update_reminder_preferences,
)
from apps.relationships.services import accept_request, request_psychologist
from apps.wearables import selectors, services
from apps.wearables.models import SensorDay, SensorHour, SleepLog
from core.exceptions import DomainValidationError
from core.testing import make_patient, make_psychologist

# 14:00 UTC is 19:00 in Karachi: after the 18:00 step reminder hour.
NOW = datetime(2027, 3, 10, 14, 0, tzinfo=UTC)
TODAY = date(2027, 3, 10)
BAND = "AA:BB:CC:DD:EE:01"


def sample(at, hr=70, br=14, steps=0):
    return {
        "at": at.isoformat(),
        "heart_rate": hr,
        "breathing_rate": br,
        "steps": steps,
    }


class SensorCase(TestCase):
    def setUp(self):
        cache.clear()
        self.patient = make_patient()

    def pair(self):
        services.give_consent(
            patient_profile=self.patient,
            version=services.CONSENT_VERSION,
            now=NOW - timedelta(days=10),
        )
        return services.pair_device(
            patient_profile=self.patient, identifier=BAND, now=NOW - timedelta(days=10)
        )

    def upload(self, samples, now=NOW, identifier=BAND):
        with self.captureOnCommitCallbacks(execute=True):
            return services.ingest_readings(
                patient_profile=self.patient,
                device_id=identifier,
                samples=samples,
                now=now,
            )

    def day(self, on=TODAY):
        return selectors.day_summaries(patient_profile=self.patient, start=on, end=on)


class ConsentAndDeviceTests(SensorCase):
    def test_upload_needs_consent_then_a_paired_band(self):
        with self.assertRaises(services.ConsentRequired):
            self.upload([sample(NOW)])
        services.give_consent(
            patient_profile=self.patient, version=services.CONSENT_VERSION, now=NOW
        )
        with self.assertRaises(services.BandNotPaired):
            self.upload([sample(NOW)])

    def test_wrong_consent_version_is_refused(self):
        with self.assertRaises(DomainValidationError):
            services.give_consent(patient_profile=self.patient, version="old")

    def test_withdrawing_stops_uploads_and_the_gap_is_never_accepted(self):
        self.pair()
        services.withdraw_consent(
            patient_profile=self.patient, now=NOW - timedelta(hours=2)
        )
        with self.assertRaises(services.ConsentRequired):
            self.upload([sample(NOW)])
        services.give_consent(
            patient_profile=self.patient,
            version=services.CONSENT_VERSION,
            now=NOW - timedelta(hours=1),
        )
        result = self.upload(
            [sample(NOW - timedelta(minutes=90)), sample(NOW - timedelta(minutes=5))]
        )
        self.assertEqual(result["accepted"], 1)
        self.assertEqual([r["index"] for r in result["rejected"]], [0])

    def test_one_active_band_and_the_old_one_is_replaced(self):
        first = self.pair()
        second = services.pair_device(
            patient_profile=self.patient, identifier="AA:BB:CC:DD:EE:02"
        )
        first.refresh_from_db()
        self.assertIsNotNone(first.unpaired_at)
        self.assertEqual(selectors.active_device(patient_profile=self.patient), second)
        with self.assertRaises(services.BandNotPaired):
            self.upload([sample(NOW)], identifier=BAND)

    def test_bad_device_id_is_refused(self):
        services.give_consent(
            patient_profile=self.patient, version=services.CONSENT_VERSION
        )
        for bad in ("abc", "has space 123", "<script>alert(1)</script>"):
            with self.assertRaises(DomainValidationError, msg=bad):
                services.pair_device(patient_profile=self.patient, identifier=bad)


class IngestTests(SensorCase):
    def test_samples_are_stored_encrypted_and_summarised(self):
        self.pair()
        result = self.upload(
            [
                sample(NOW - timedelta(minutes=2), hr=60, br=12),
                sample(NOW - timedelta(minutes=1), hr=80, br=16),
                sample(NOW, hr=120, br=24, steps=100),
            ]
        )
        self.assertEqual(result, {"accepted": 3, "duplicates": 0, "rejected": []})
        day = self.day()[0]
        self.assertEqual(day["steps"], 100)
        self.assertEqual(day["worn_minutes"], 3)
        self.assertEqual(day["resting_heart_rate"], 70)  # still minutes only
        self.assertEqual(day["resting_breathing_rate"], 14)
        self.assertEqual(day["heart_rate"], {"average": 87, "min": 60, "max": 120})
        with connection.cursor() as cursor:
            cursor.execute("SELECT data FROM wearables_sensorhour")
            self.assertTrue(cursor.fetchone()[0].startswith("gAAAA"))  # Fernet

    def test_resends_are_ignored_and_the_first_value_wins(self):
        self.pair()
        self.upload([sample(NOW, hr=70)])
        result = self.upload([sample(NOW.replace(second=30), hr=99)])
        self.assertEqual((result["accepted"], result["duplicates"]), (0, 1))
        self.assertEqual(self.day()[0]["heart_rate"]["max"], 70)
        self.assertEqual(SensorHour.objects.count(), 1)

    def test_bad_samples_are_rejected_one_by_one(self):
        self.pair()
        result = self.upload(
            [
                sample(NOW, hr=29),
                sample(NOW, hr=221),
                sample(NOW, br=61),
                sample(NOW, steps=-1),
                sample(NOW + timedelta(minutes=10)),
                sample(NOW - timedelta(days=8)),
                {"at": NOW.isoformat()},
                {"at": "2027-03-10T14:00:00", "heart_rate": 70},  # no offset
                sample(NOW) | {"mood": 3},
                sample(NOW, hr=70.5),
                "not an object",
                sample(NOW - timedelta(minutes=1)),
            ]
        )
        self.assertEqual(result["accepted"], 1)
        self.assertEqual([r["index"] for r in result["rejected"]], list(range(11)))

    def test_upload_is_audited_once_a_day(self):
        self.pair()
        self.upload([sample(NOW - timedelta(minutes=1))])
        self.upload([sample(NOW)])
        rows = AccessLog.objects.filter(
            resource_type=AuditResource.SENSOR_DATA, action=AuditAction.CREATE
        )
        self.assertEqual(rows.count(), 1)

    def test_delete_my_data(self):
        self.pair()
        self.upload([sample(NOW)])
        services.log_sleep(patient_profile=self.patient, hours=7, now=NOW)
        services.delete_sensor_data(patient_profile=self.patient)
        for model in (SensorHour, SensorDay, SleepLog):
            self.assertEqual(model.objects.count(), 0, model.__name__)
        self.assertTrue(
            AccessLog.objects.filter(
                resource_type=AuditResource.SENSOR_DATA, action=AuditAction.DELETE
            ).exists()
        )

    def test_retention(self):
        self.pair()
        self.upload([sample(NOW)])
        services.log_sleep(patient_profile=self.patient, hours=7, now=NOW)
        counts = run_maintenance(now=NOW + timedelta(days=91), only=["sensor_data"])
        self.assertEqual(counts["sensor_rows_deleted"], 1)
        self.assertEqual(SensorDay.objects.count(), 1)  # summaries last a year
        run_maintenance(now=NOW + timedelta(days=367), only=["sensor_data"])
        self.assertEqual(SensorDay.objects.count(), 0)
        self.assertEqual(SleepLog.objects.count(), 0)


class SleepGoalReminderTests(SensorCase):
    def reminders(self, type):
        return Notification.objects.filter(recipient=self.patient.user, type=type)

    def test_sleep_log_rules(self):
        services.give_consent(
            patient_profile=self.patient, version=services.CONSENT_VERSION
        )
        for hours, on in (
            (-1, TODAY),
            (24.5, TODAY),
            (7, TODAY + timedelta(days=1)),
            (7, TODAY - timedelta(days=8)),
        ):
            with self.assertRaises(DomainValidationError):
                services.log_sleep(
                    patient_profile=self.patient, hours=hours, on=on, now=NOW
                )
        services.log_sleep(patient_profile=self.patient, hours=6.25, now=NOW)
        services.log_sleep(patient_profile=self.patient, hours=8, now=NOW)
        rows = selectors.sleep_logs(
            patient_profile=self.patient, start=TODAY, end=TODAY
        )
        self.assertEqual(rows, [{"date": TODAY, "hours": 8.0}])

    def test_psychologist_goal_overrides_the_patients_own(self):
        psychologist = make_psychologist()
        services.set_patient_goals(patient_profile=self.patient, daily_steps=3000)
        rel = request_psychologist(
            patient_user=self.patient.user, psychologist_id=psychologist.pk
        )
        accept_request(psychologist_user=psychologist.user, relationship_id=rel.pk)
        services.set_psychologist_goals(
            psychologist_user=psychologist.user,
            relationship_id=rel.pk,
            daily_steps=6000,
        )
        goals = selectors.effective_goals(patient_profile=self.patient)
        self.assertEqual(
            goals["daily_steps"], {"value": 6000, "set_by": "psychologist"}
        )
        self.assertIsNone(goals["sleep_hours"])

    def test_step_reminder_once_a_day_after_18_and_without_numbers(self):
        self.pair()
        services.set_patient_goals(patient_profile=self.patient, daily_steps=5000)
        morning = NOW - timedelta(hours=8)
        self.upload([sample(morning, steps=10)], now=morning)
        self.assertFalse(self.reminders(NotificationType.SENSOR_STEPS_REMINDER))
        self.upload([sample(NOW, steps=10)])
        self.upload(
            [sample(NOW + timedelta(minutes=1))], now=NOW + timedelta(minutes=1)
        )
        rows = self.reminders(NotificationType.SENSOR_STEPS_REMINDER)
        self.assertEqual(rows.count(), 1)
        self.assertFalse(any(c.isdigit() for c in rows[0].title + rows[0].body))

    def test_sleep_tip_when_under_the_goal_unless_turned_off(self):
        services.give_consent(
            patient_profile=self.patient, version=services.CONSENT_VERSION
        )
        services.set_patient_goals(patient_profile=self.patient, sleep_hours=8)
        with self.captureOnCommitCallbacks(execute=True):
            services.log_sleep(patient_profile=self.patient, hours=5, now=NOW)
        self.assertEqual(self.reminders(NotificationType.SENSOR_SLEEP_TIP).count(), 1)
        update_reminder_preferences(user=self.patient.user, sensor_reminders=False)
        with self.captureOnCommitCallbacks(execute=True):
            services.log_sleep(
                patient_profile=self.patient, hours=5, now=NOW + timedelta(days=1)
            )
        self.assertEqual(self.reminders(NotificationType.SENSOR_SLEEP_TIP).count(), 1)

    def test_band_not_synced_is_sent_once_per_gap(self):
        self.pair()
        self.upload([sample(NOW)])
        later = NOW + timedelta(days=2)
        for when in (later, later + timedelta(days=1)):
            with self.captureOnCommitCallbacks(execute=True):
                send_reminders(now=when, only=["sensor_sync"])
        self.assertEqual(self.reminders(NotificationType.SENSOR_NOT_SYNCED).count(), 1)
