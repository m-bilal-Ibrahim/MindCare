"""Approved psychologists in communities (docs/decisions.md, "Psychologists in
communities"): behind a switch, under their real name, never able to tie a
patient's nickname to a person."""

from datetime import timedelta

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.audit.models import AccessLog, AuditResource
from apps.communities import services
from apps.communities.models import ApplicationStatus, Community
from apps.communities.tests.factories import (
    DESCRIPTION,
    MOTIVATION,
    STORY,
    community,
    joined,
)
from apps.reference.models import City
from core.testing import make_admin, make_psychologist

BASE = "/api/v1/communities/"
BODY = "Slow breathing before bed helps many people."


@override_settings(COMMUNITY_PSYCHOLOGISTS_ENABLED=True)
class PsychologistCommunityTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.psych = make_psychologist(full_name="Sara Ahmed")
        self.group = community()
        self.member = joined(self.group)
        self.post = services.create_post(
            member=self.member, community_id=self.group.pk, body="A hard week."
        )
        self.client.force_authenticate(self.psych.user)

    def posts_url(self):
        return f"{BASE}{self.group.pk}/posts/"

    @override_settings(COMMUNITY_PSYCHOLOGISTS_ENABLED=False)
    def test_switched_off_is_403(self):
        for url in (BASE, self.posts_url()):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_reads_without_joining_and_sees_nicknames_only(self):
        res = self.client.get(self.posts_url())
        self.assertEqual(res.status_code, 200, res.data)
        author = res.data["results"][0]["author"]
        self.assertTrue(author["is_anonymous"])
        self.assertFalse(author["is_psychologist"])
        self.assertNotIn(self.member.user.full_name, str(res.data))
        self.assertNotIn(self.member.pseudonym, str(res.data))
        self.assertTrue(
            AccessLog.objects.filter(
                resource_type=AuditResource.COMMUNITY_POST,
                patient_user_id=self.member.user_id,
            ).exists()
        )

    def test_posts_and_comments_under_the_real_name(self):
        res = self.client.post(
            self.posts_url(), {"body": BODY, "is_anonymous": False}, format="json"
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["author"]["name"], "Sara Ahmed")
        self.assertTrue(res.data["author"]["is_psychologist"])
        res = self.client.post(
            f"{BASE}posts/{self.post.pk}/comments/", {"body": BODY}, format="json"
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertFalse(res.data["author"]["is_anonymous"])

    def test_cannot_post_anonymously_or_delete_others(self):
        res = self.client.post(
            self.posts_url(), {"body": BODY, "is_anonymous": True}, format="json"
        )
        self.assertEqual(res.status_code, 400, res.data)
        res = self.client.delete(f"{BASE}posts/{self.post.pk}/")
        self.assertIn(res.status_code, (403, 404))

    def test_reports_posts_only(self):
        url = f"{BASE}reports/"
        data = {"target": "community", "id": self.group.pk, "reason": "spam"}
        self.assertEqual(self.client.post(url, data, format="json").status_code, 400)
        data = {"target": "post", "id": self.post.pk, "reason": "spam"}
        res = self.client.post(url, data, format="json")
        self.assertEqual(res.status_code, 201, res.data)

    def test_applies_to_create_and_needs_admin_approval(self):
        with self.assertRaises(Exception):
            services.create_community(
                member=self.psych,
                name="Calm Minds",
                description=DESCRIPTION,
                topic="anxiety",
            )
        application = services.apply_to_create(
            member=self.psych, story=STORY, motivation=MOTIVATION
        )
        self.assertEqual(application.status, ApplicationStatus.PENDING)
        services.approve_application(admin=make_admin(), application_id=application.pk)
        group = services.create_community(
            member=self.psych,
            name="Calm Minds",
            description=DESCRIPTION,
            topic="anxiety",
        )
        self.assertEqual(group.creator_psychologist, self.psych)

    def test_members_are_told(self):
        self.client.get(BASE)
        self.client.force_authenticate(self.member.user)
        res = self.client.get(f"{BASE}{self.group.pk}/")
        self.assertIsNotNone(res.data["psychologists_visible_since"])
        self.assertIn("psychologists", res.data["psychologists_notice"].lower())

    def test_admin_list_has_counts_and_no_content(self):
        self.client.force_authenticate(make_admin())
        res = self.client.get(f"{BASE}admin/communities/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["results"][0]["post_count"], 1)
        self.assertNotIn("A hard week.", str(res.data))

    def test_nothing_from_before_they_were_told_is_visible(self):
        comment = services.create_comment(
            member=self.member, post_id=self.post.pk, body="Still hard."
        )
        owner = self.group.creator
        activity = services.create_activity(
            member=owner,
            community_id=self.group.pk,
            activity_type="walk",
            title="Evening walk",
            description="A slow walk around the park together.",
            meeting_place="Main gate of the park",
            city=City.objects.filter(is_verified=True).first().pk,
            starts_at=timezone.now() + timedelta(days=2),
            spots=5,
        )
        # Members were only told after all of this was written.
        Community.objects.update(psychologists_visible_since=timezone.now())

        self.assertEqual(self.client.get(self.posts_url()).data["results"], [])
        for url in (
            f"{BASE}posts/{self.post.pk}/",
            f"{BASE}posts/{self.post.pk}/comments/",
            f"{BASE}activities/{activity.pk}/",
        ):
            self.assertEqual(self.client.get(url).status_code, 404, url)
        res = self.client.get(f"{BASE}{self.group.pk}/activities/")
        self.assertEqual(res.data["results"], [])
        res = self.client.post(
            f"{BASE}posts/{self.post.pk}/comments/", {"body": BODY}, format="json"
        )
        self.assertEqual(res.status_code, 404, res.data)
        res = self.client.post(
            f"{BASE}reports/",
            {"target": "post", "id": self.post.pk, "reason": "spam"},
            format="json",
        )
        self.assertEqual(res.status_code, 404, res.data)

        # Patients still see it all, and newer posts reach the psychologist.
        newer = services.create_post(
            member=self.member, community_id=self.group.pk, body="Better today."
        )
        res = self.client.get(self.posts_url())
        self.assertEqual([p["id"] for p in res.data["results"]], [newer.pk])
        self.client.force_authenticate(self.member.user)
        res = self.client.get(self.posts_url())
        self.assertEqual(len(res.data["results"]), 2)
        res = self.client.get(f"{BASE}posts/{self.post.pk}/comments/")
        self.assertEqual([c["id"] for c in res.data["results"]], [comment.pk])
