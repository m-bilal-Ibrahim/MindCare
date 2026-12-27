"""Admin API for the SOS helplines and hospitals (docs/decisions.md, 2026-12-27)."""

from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.audit.models import AccessLog, AuditAction, AuditResource
from apps.emergency.models import Helpline, Hospital
from apps.reference.models import City, Country
from core.testing import make_admin, make_patient, make_psychologist

HELPLINES = "/api/v1/emergency/admin/helplines/"
HOSPITALS = "/api/v1/emergency/admin/hospitals/"


class DirectoryTestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.lahore = City.objects.get(country__code="PK", name="Lahore")
        self.admin = make_admin()
        self.client.force_authenticate(self.admin)

    def helpline(self, **overrides):
        data = {"country": "PK", "name": "Umang Helpline", "number": "0311 7786264"}
        return self.client.post(HELPLINES, {**data, **overrides}, format="json")

    def hospital(self, **overrides):
        data = {
            "city": self.lahore.pk,
            "name": "Mayo Hospital",
            "phone": "042 99211100",
            "address": "Hospital Road, Anarkali, Lahore",
        }
        return self.client.post(HOSPITALS, {**data, **overrides}, format="json")


class AccessTests(DirectoryTestCase):
    def test_only_admins(self):
        others = [make_patient().user, make_psychologist().user]
        for url in (HELPLINES, HOSPITALS):
            for user in others:
                self.client.force_authenticate(user)
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url, {}).status_code, 403)
            self.client.force_authenticate(None)
            self.assertEqual(self.client.get(url).status_code, 401)


class HelplineTests(DirectoryTestCase):
    def test_create_list_edit_deactivate_are_audited(self):
        created = self.helpline()
        self.assertEqual(created.status_code, 201, created.data)
        pk = created.data["id"]
        self.assertEqual(created.data["country"], "PK")
        self.assertTrue(created.data["is_active"])

        listed = self.client.get(HELPLINES)
        self.assertIn(pk, [row["id"] for row in listed.data["results"]])

        edited = self.client.patch(
            f"{HELPLINES}{pk}/", {"number": "1166", "country": None}, format="json"
        )
        self.assertEqual(edited.status_code, 200, edited.data)
        self.assertEqual(
            (edited.data["number"], edited.data["country"]), ("1166", None)
        )

        self.assertEqual(self.client.delete(f"{HELPLINES}{pk}/").status_code, 204)
        self.assertFalse(Helpline.objects.get(pk=pk).is_active)

        actions = list(
            AccessLog.objects.filter(
                resource_type=AuditResource.HELPLINE, resource_id=str(pk)
            )
            .order_by("id")
            .values_list("action", flat=True)
        )
        self.assertEqual(
            actions, [AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE]
        )

    def test_filter_and_reactivate(self):
        pk = self.helpline().data["id"]
        self.client.delete(f"{HELPLINES}{pk}/")
        inactive = self.client.get(HELPLINES + "?is_active=false")
        self.assertEqual([row["id"] for row in inactive.data["results"]], [pk])
        again = self.client.patch(
            f"{HELPLINES}{pk}/", {"is_active": True}, format="json"
        )
        self.assertTrue(again.data["is_active"])

    def test_invalid_input(self):
        cases = {
            "name": ["", "<script>x</script>", "1"],
            "number": ["", "abc", "1"],
            "country": ["ZZ"],
            "description": ["short", "x" * 301],
            "sort_order": [-1, "a"],
            "oops": ["unknown"],
        }
        for field, values in cases.items():
            for value in values:
                response = self.helpline(**{field: value})
                self.assertEqual(response.status_code, 400, (field, value))
                self.assertIn(field, response.data, (field, value))
        self.assertFalse(Helpline.objects.exists())
        self.assertEqual(self.client.get(HELPLINES + "?oops=1").status_code, 400)
        self.assertEqual(self.client.get(f"{HELPLINES}999/").status_code, 404)


class HospitalTests(DirectoryTestCase):
    def test_create_edit_deactivate_and_patient_sees_it(self):
        created = self.hospital(
            opening_hours="Emergency: 24 hours", latitude=31.5730, longitude=74.3142
        )
        self.assertEqual(created.status_code, 201, created.data)
        pk = created.data["id"]
        self.assertEqual(created.data["city_name"], "Lahore")
        self.assertEqual(created.data["country"], "PK")

        patient = make_patient()
        patient.country = Country.objects.get(code="PK")
        patient.city = self.lahore
        patient.save(update_fields=["country", "city", "updated_at"])
        self.client.force_authenticate(patient.user)
        shown = self.client.get("/api/v1/emergency/resources/").data["hospitals"]
        self.assertEqual(shown[0]["opening_hours"], "Emergency: 24 hours")
        self.assertEqual(
            (shown[0]["latitude"], shown[0]["longitude"]), (31.573, 74.3142)
        )

        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(f"{HOSPITALS}{pk}/").status_code, 204)
        self.assertFalse(Hospital.objects.get(pk=pk).is_active)
        self.assertEqual(
            AccessLog.objects.filter(resource_type=AuditResource.HOSPITAL).count(), 2
        )

    def test_optional_fields_default_to_empty(self):
        created = self.hospital()
        self.assertEqual(created.data["opening_hours"], "")
        self.assertIsNone(created.data["latitude"])

    def test_invalid_input(self):
        cases = {
            "city": [999999, "Lahore"],
            "name": ["", "12"],
            "phone": ["call us"],
            "address": ["short"],
            "opening_hours": ["<b>24h</b>", "x" * 101],
            "latitude": [91, "north"],
            "longitude": [181],
        }
        for field, values in cases.items():
            for value in values:
                data = {"latitude": 31.5, "longitude": 74.3, field: value}
                response = self.hospital(**data)
                self.assertEqual(response.status_code, 400, (field, value))
                self.assertIn(field, response.data, (field, value))
        self.assertFalse(Hospital.objects.exists())

    def test_coordinates_come_as_a_pair(self):
        self.assertEqual(self.hospital(latitude=31.5).status_code, 400)
        pk = self.hospital(latitude=31.5, longitude=74.3).data["id"]
        half = self.client.patch(f"{HOSPITALS}{pk}/", {"latitude": None}, format="json")
        self.assertEqual(half.status_code, 400)
