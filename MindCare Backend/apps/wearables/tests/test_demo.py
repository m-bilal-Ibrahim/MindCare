"""The demo seed and the simulator command (6.5)."""

from datetime import timedelta
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase

from apps.accounts import demo
from apps.accounts.models import User
from apps.journals.selectors import patient_today
from apps.wearables import selectors
from apps.wearables.models import SensorDevice, SleepLog


class DemoSensorTests(TestCase):
    def test_seed_adds_a_month_of_fake_data_once(self):
        demo.seed_demo_accounts(password="demo-pass-123")
        patient = User.objects.get(email=demo.DEMO_PATIENT_EMAILS[0]).patient_profile
        self.assertTrue(selectors.has_consent(patient_profile=patient))
        self.assertEqual(SensorDevice.objects.filter(patient=patient).count(), 1)
        sleep_rows = SleepLog.objects.filter(patient=patient).count()
        self.assertGreaterEqual(sleep_rows, 30)
        today = patient_today(patient)
        days = selectors.day_summaries(
            patient_profile=patient, start=today - timedelta(days=30), end=today
        )
        self.assertGreaterEqual(len(days), 30)
        demo.seed_demo_accounts(password="demo-pass-123")  # idempotent
        self.assertEqual(SleepLog.objects.filter(patient=patient).count(), sleep_rows)


class SimulatorTests(TestCase):
    def test_refuses_a_remote_server_and_a_missing_password(self):
        with self.assertRaisesMessage(CommandError, "local server"):
            call_command(
                "simulate_sensor", email="a@example.com", base_url="https://x.com"
            )
        with mock.patch.dict("os.environ", {"DEMO_PASSWORD": ""}):
            with self.assertRaisesMessage(CommandError, "DEMO_PASSWORD"):
                call_command("simulate_sensor", email="a@example.com")

    def test_minutes_are_limited(self):
        with self.assertRaisesMessage(CommandError, "--minutes"):
            call_command("simulate_sensor", email="a@example.com", minutes=501)
