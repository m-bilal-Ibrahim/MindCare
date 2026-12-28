"""Shared lists are cached and cleared on write; nothing personal is shared."""

from unittest import mock

from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.wellness.models import WellnessFavourite, WellnessItem
from core import caching
from core.testing import make_patient, make_psychologist


class CachingTests(APITestCase):
    def names(self, user):
        self.client.force_authenticate(user)
        body = self.client.get("/api/v1/psychologists/directory/").json()
        return [row["full_name"] for row in body["results"]]

    def test_directory_is_cached_and_cleared_when_a_profile_changes(self):
        psych = make_psychologist(full_name="Sara Ahmed")
        patient = make_patient()
        self.assertEqual(self.names(patient.user), ["Sara Ahmed"])
        with self.assertNumQueries(0):
            self.assertEqual(self.names(patient.user), ["Sara Ahmed"])

        psych.user.full_name = "Sara Khan"
        psych.user.save()
        self.assertEqual(self.names(patient.user), ["Sara Khan"])

        psych.user.is_active = False
        psych.user.save()
        self.assertEqual(self.names(patient.user), [])

    def test_favourites_are_never_shared_between_patients(self):
        item = WellnessItem.objects.create(
            kind="article",
            category="sleep",
            title="Winding down",
            summary="A calm evening routine for better sleep.",
            body="Put screens away and keep the room quiet and dim at night.",
            duration_minutes=5,
            is_published=True,
        )
        first, second = make_patient(), make_patient()
        WellnessFavourite.objects.create(patient=first, item=item)

        def flags(patient):
            self.client.force_authenticate(patient.user)
            body = self.client.get("/api/v1/wellness/items/").json()
            return [row["is_favourite"] for row in body["results"]]

        self.assertEqual(flags(first), [True])
        self.assertEqual(flags(second), [False])
        self.assertEqual(flags(first), [True])

    def test_a_cache_outage_does_not_break_reads(self):
        with mock.patch.object(cache, "get_or_set", side_effect=ConnectionError):
            with self.assertLogs("mindcare.cache", "WARNING"):
                self.assertEqual(caching.cached("reference", "k", lambda: [1]), [1])
