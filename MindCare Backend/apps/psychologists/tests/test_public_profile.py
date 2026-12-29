"""Public psychologist profiles: opt-in, safe fields only, 404 otherwise."""

from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.accounts.models import ApprovalStatus
from apps.psychologists import selectors, services
from core.testing import make_psychologist

FIELDS = {
    "id",
    "full_name",
    "photo_url",
    "bio",
    "specializations",
    "languages",
    "session_fee_pkr",
}


def url(pk):
    return f"/api/v1/psychologists/public/{pk}/"


class PublicProfileTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.psych = make_psychologist()

    def publish(self, psych=None):
        psych = psych or self.psych
        services.update_psychologist_profile(profile=psych, is_profile_public=True)
        return psych

    def test_private_by_default(self):
        self.assertIsNone(selectors.get_public_profile(profile_id=self.psych.pk))
        self.assertEqual(self.client.get(url(self.psych.pk)).status_code, 404)

    def test_public_profile_needs_no_sign_in_and_shows_only_safe_fields(self):
        self.publish()
        res = self.client.get(url(self.psych.pk))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(set(res.data), FIELDS)

    def test_unapproved_or_inactive_is_404(self):
        for extra in (
            {"approval_status": ApprovalStatus.PENDING},
            {"is_active": False},
        ):
            psych = make_psychologist(**extra)
            psych.is_profile_public = True
            psych.save(update_fields=["is_profile_public"])
            self.assertEqual(self.client.get(url(psych.pk)).status_code, 404)

    def test_owner_sets_it_and_only_true_or_false(self):
        self.client.force_authenticate(self.psych.user)
        me = "/api/v1/psychologists/me/"
        res = self.client.patch(me, {"is_profile_public": "maybe"}, format="json")
        self.assertEqual(res.status_code, 400)
        res = self.client.patch(me, {"is_profile_public": True}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["is_profile_public"])
