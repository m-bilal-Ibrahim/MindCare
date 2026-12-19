"""6.5 endpoints: who may see what, the 409 codes, audit, and the report and AI
prefill that read sensor data."""

from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.audit.models import AccessLog, AuditAction, AuditResource
from apps.relationships.services import (
    accept_request,
    patient_end_relationship,
    request_psychologist,
)
from apps.wearables import services
from core.testing import make_admin, make_patient, make_psychologist

BASE = "/api/v1/wearables/"
BAND = "AA:BB:CC:DD:EE:01"


class SensorApiCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.patient = make_patient()
        self.client.force_authenticate(self.patient.user)

    def tearDown(self):
        cache.clear()

    def consent(self):
        r = self.client.put(
            BASE + "consent/",
            {"granted": True, "version": services.CONSENT_VERSION},
            format="json",
        )
        self.assertEqual(r.status_code, 200, r.json())

    def pair(self):
        r = self.client.post(
            BASE + "device/", {"device_id": BAND, "name": "MindBand"}, format="json"
        )
        self.assertEqual(r.status_code, 201, r.json())

    def upload(self, *samples):
        return self.client.post(
            BASE + "readings/",
            {"device_id": BAND, "battery_percent": 80, "samples": list(samples)},
            format="json",
        )

    def now_sample(self, **extra):
        return {
            "at": (timezone.now() - timedelta(minutes=1)).isoformat(),
            "heart_rate": 72,
            "breathing_rate": 15,
            "steps": 0,
        } | extra

    def become_patient_of(self):
        psychologist = make_psychologist()
        rel = request_psychologist(
            patient_user=self.patient.user, psychologist_id=psychologist.pk
        )
        accept_request(psychologist_user=psychologist.user, relationship_id=rel.pk)
        return psychologist, rel


class PatientApiTests(SensorApiCase):
    def test_409_codes_then_upload_latest_day_and_summary(self):
        r = self.upload(self.now_sample())
        self.assertEqual((r.status_code, r.json()["code"]), (409, "consent_required"))
        self.consent()
        r = self.upload(self.now_sample())
        self.assertEqual((r.status_code, r.json()["code"]), (409, "band_not_paired"))
        self.pair()
        r = self.upload(self.now_sample(), self.now_sample(heart_rate=500))
        self.assertEqual(r.status_code, 200, r.json())
        self.assertEqual(r.json()["accepted"], 1)
        latest = self.client.get(BASE + "latest/").json()
        self.assertEqual(latest["sample"]["heart_rate"], 72)
        self.assertEqual(latest["device"]["battery_percent"], 80)
        summary = self.client.get(BASE + "summary/?days=7").json()
        self.assertEqual(summary["days"][0]["resting_heart_rate"], 72)
        day = self.client.get(BASE + f"days/{summary['days'][0]['date']}/").json()
        self.assertEqual(len(day["samples"]), 1)
        self.assertEqual(self.client.delete(BASE + "data/").status_code, 204)
        self.assertEqual(self.client.get(BASE + "summary/").json()["days"], [])
        self.assertEqual(self.client.delete(BASE + "device/").status_code, 204)
        self.assertEqual(self.client.get(BASE + "device/").status_code, 404)

    def test_request_validation(self):
        self.consent()
        self.pair()
        r = self.client.post(
            BASE + "readings/", {"device_id": BAND, "samples": []}, format="json"
        )
        self.assertIn("samples", r.json())
        r = self.upload(*[self.now_sample()] * 501)
        self.assertIn("samples", r.json())
        r = self.client.post(
            BASE + "device/", {"device_id": BAND, "owner": 1}, format="json"
        )
        self.assertIn("owner", r.json())
        r = self.client.put(BASE + "goals/", {"daily_steps": 50}, format="json")
        self.assertIn("daily_steps", r.json())
        r = self.client.post(BASE + "sleep/", {"hours": 30}, format="json")
        self.assertIn("hours", r.json())

    def test_goals_sleep_and_suggestions(self):
        self.consent()
        r = self.client.put(
            BASE + "goals/", {"daily_steps": 4000, "sleep_hours": 8}, format="json"
        )
        self.assertEqual(r.status_code, 200, r.json())
        r = self.client.post(BASE + "sleep/", {"hours": 5.5}, format="json")
        self.assertEqual(r.status_code, 200, r.json())
        body = self.client.get(BASE + "suggestions/").json()
        self.assertEqual(
            [s["kind"] for s in body["suggestions"]], ["activity", "sleep"]
        )
        self.assertIn("not a personal plan", body["note"])

    def test_other_roles_are_refused(self):
        for user in (make_admin(), make_psychologist().user):
            self.client.force_authenticate(user)
            for url in ("consent/", "latest/", "summary/", "goals/"):
                self.assertEqual(self.client.get(BASE + url).status_code, 403, url)


class PsychologistApiTests(SensorApiCase):
    def setUp(self):
        super().setUp()
        self.psychologist, self.rel = self.become_patient_of()
        self.consent()
        self.pair()
        self.upload(self.now_sample())
        self.client.force_authenticate(self.psychologist.user)
        self.url = BASE + f"psychologist/patients/{self.rel.pk}/"

    def test_current_psychologist_reads_and_every_read_is_audited(self):
        for path in ("latest/", "summary/?days=7", "goals/", "ai-prefill/"):
            r = self.client.get(self.url + path)
            self.assertEqual(r.status_code, 200, (path, r.json()))
        prefill = self.client.get(self.url + "ai-prefill/").json()
        self.assertEqual(prefill["Heart Rate (bpm)"], 72)
        self.assertEqual(prefill["Breathing Rate (breaths/min)"], 15)
        self.assertIsNone(prefill["Sleep Hours"])
        self.assertEqual(
            AccessLog.objects.filter(
                resource_type=AuditResource.SENSOR_DATA, action=AuditAction.VIEW
            ).count(),
            5,
        )

    def test_psychologist_sets_goals(self):
        r = self.client.put(self.url + "goals/", {"sleep_hours": 7.5}, format="json")
        self.assertEqual(r.status_code, 200, r.json())
        self.assertEqual(r.json()["sleep_hours"]["set_by"], "psychologist")

    def test_nobody_else_and_not_after_care_ends_or_consent_is_withdrawn(self):
        other = make_psychologist()
        self.client.force_authenticate(other.user)
        self.assertEqual(self.client.get(self.url + "summary/").status_code, 404)
        self.client.force_authenticate(make_admin())
        self.assertEqual(self.client.get(self.url + "summary/").status_code, 403)
        services.withdraw_consent(patient_profile=self.patient)
        self.client.force_authenticate(self.psychologist.user)
        body = self.client.get(self.url + "summary/").json()
        self.assertEqual((body["shared"], body["days"]), (False, []))
        patient_end_relationship(patient_user=self.patient.user, confirm=True)
        self.assertEqual(self.client.get(self.url + "summary/").status_code, 404)

    def test_report_has_a_sensor_section(self):
        url = f"/api/v1/reports/psychologist/patients/{self.rel.pk}/report/"
        sensors = self.client.get(url).json()["sensors"]
        self.assertTrue(sensors["available"])
        self.assertEqual(sensors["resting_heart_rate"], 72)
        services.withdraw_consent(patient_profile=self.patient)
        self.assertEqual(self.client.get(url).json()["sensors"], {"available": False})
