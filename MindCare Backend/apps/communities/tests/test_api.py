"""API-layer tests for communities (6.8): permissions, validation messages,
privacy of responses and throttling."""

from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework.throttling import SimpleRateThrottle

from apps.communities import services
from apps.communities.tests import factories as f
from apps.emergency.models import Helpline
from apps.reference.models import City
from core.testing import make_admin, make_psychologist

BASE = "/api/v1/communities/"
TEXT = "Today I walked to the shop on my own."


class CommunityAPITestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.group = f.community()
        self.owner = self.group.creator
        self.alice = f.joined(self.group)
        self.bob = f.joined(self.group, public=True)
        self.admin = make_admin()

    def tearDown(self):
        cache.clear()

    def act_as(self, who):
        self.client.force_authenticate(getattr(who, "user", who))

    def post_json(self, url, body=None):
        return self.client.post(url, body or {}, format="json")

    def make_post(self, who=None, **extra):
        self.act_as(who or self.alice)
        r = self.post_json(f"{BASE}{self.group.pk}/posts/", {"body": TEXT, **extra})
        self.assertEqual(r.status_code, status.HTTP_201_CREATED, r.json())
        return r.json()


class PermissionTests(CommunityAPITestCase):
    def test_patients_only(self):
        urls = [BASE, f"{BASE}feed/", f"{BASE}me/", f"{BASE}blocks/"]
        for user in (self.admin, make_psychologist().user):
            self.client.force_authenticate(user)
            for url in urls:
                with self.subTest(role=user.role, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(BASE).status_code, 401)

    def test_admin_routes_are_for_admins_only(self):
        urls = [
            f"{BASE}admin/applications/",
            f"{BASE}admin/communities/",
            "/api/v1/moderation/admin/content-cases/",
            "/api/v1/moderation/admin/community-bans/",
        ]
        for user in (self.alice.user, make_psychologist().user):
            self.client.force_authenticate(user)
            for url in urls:
                with self.subTest(role=user.role, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_authenticate(self.admin)
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_non_member_gets_403_then_joins(self):
        outsider = f.member()
        self.make_post()
        self.act_as(outsider)
        url = f"{BASE}{self.group.pk}/posts/"
        r = self.client.get(url)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()["detail"], "Join this community to see its posts.")
        joined = self.post_json(f"{BASE}{self.group.pk}/join/")
        self.assertEqual(joined.status_code, 200)
        self.assertTrue(joined.json()["is_member"])
        self.assertEqual(self.client.get(url).json()["count"], 1)
        self.assertEqual(
            self.post_json(f"{BASE}{self.group.pk}/leave/").status_code, 204
        )
        self.assertEqual(self.client.get(url).status_code, 403)


class ApplicationAPITests(CommunityAPITestCase):
    def test_apply_review_and_create(self):
        applicant = f.member(public=True)
        self.act_as(applicant)
        me = self.client.get(f"{BASE}me/").json()
        self.assertEqual((me["can_apply"], me["can_create"]), (True, False))
        r = self.post_json(
            f"{BASE}applications/", {"story": f.STORY, "motivation": f.MOTIVATION}
        )
        self.assertEqual(r.status_code, 201, r.json())
        self.assertNotIn("story", r.json())
        application_id = r.json()["id"]

        self.client.force_authenticate(self.admin)
        listed = self.client.get(f"{BASE}admin/applications/?status=pending").json()
        self.assertEqual([a["id"] for a in listed["results"]], [application_id])
        self.assertNotIn("story", listed["results"][0])
        detail = self.client.get(f"{BASE}admin/applications/{application_id}/")
        self.assertEqual(detail.json()["story"], f.STORY)
        approve = f"{BASE}admin/applications/{application_id}/approve/"
        self.assertEqual(self.post_json(approve).json()["status"], "approved")
        self.assertEqual(self.post_json(approve).status_code, 400)

        self.act_as(applicant)
        created = self.post_json(
            BASE,
            {"name": "Calm Evenings", "description": f.DESCRIPTION, "topic": "stress"},
        )
        self.assertEqual(created.status_code, 201, created.json())
        self.assertEqual(created.json()["creator_name"], applicant.user.full_name)
        self.assertTrue(created.json()["is_creator"])
        self.assertEqual(self.client.get(f"{BASE}me/").json()["open_communities"], 1)

    def test_reject_with_reason(self):
        applicant = f.member(public=True)
        application = services.apply_to_create(
            patient_profile=applicant, story=f.STORY, motivation=f.MOTIVATION
        )
        self.client.force_authenticate(self.admin)
        url = f"{BASE}admin/applications/{application.pk}/reject/"
        self.assertEqual(self.post_json(url, {"reason": "no"}).status_code, 400)
        r = self.post_json(url, {"reason": "Please share a little more."})
        self.assertEqual(r.json()["status"], "rejected")
        self.act_as(applicant)
        me = self.client.get(f"{BASE}me/").json()
        self.assertEqual(
            me["application"]["review_reason"], "Please share a little more."
        )
        self.assertFalse(me["can_apply"])
        self.assertIsNotNone(me["can_apply_from"])

    def test_validation_messages(self):
        self.act_as(f.member(public=True))
        r = self.post_json(
            f"{BASE}applications/", {"story": "short", "motivation": "x", "age": 3}
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["age"], ["This field can't be set."])
        r = self.post_json(
            f"{BASE}applications/", {"story": "short", "motivation": "x"}
        )
        self.assertEqual(
            r.json()["story"], ["Story must be between 100 and 3000 characters."]
        )
        self.act_as(self.owner)
        r = self.post_json(
            BASE, {"name": "ab", "description": f.DESCRIPTION, "topic": "golf"}
        )
        self.assertEqual(
            r.json()["name"], ["Community name must be between 3 and 60 characters."]
        )
        self.assertIn("topic", r.json())


class PostAPITests(CommunityAPITestCase):
    def test_anonymous_post_never_leaks_identity(self):
        created = self.make_post(who=self.bob)
        self.act_as(self.alice)
        for url in (
            f"{BASE}posts/{created['id']}/",
            f"{BASE}feed/",
            f"{BASE}{self.group.pk}/posts/",
        ):
            with self.subTest(url=url):
                text = self.client.get(url).content.decode()
                self.assertIn(TEXT, text)
                self.assertNotIn(self.bob.user.full_name, text)
                self.assertNotIn(self.bob.pseudonym, text)
                self.assertNotIn(self.bob.user.email, text)

    def test_post_comment_react_delete(self):
        post = self.make_post()
        self.assertEqual(post["author"]["is_anonymous"], True)
        url = f"{BASE}posts/{post['id']}/"
        self.act_as(self.bob)
        comment = self.post_json(
            f"{url}comments/", {"body": "ok", "is_anonymous": False}
        )
        self.assertEqual(comment.status_code, 201, comment.json())
        self.assertEqual(comment.json()["author"]["name"], self.bob.user.full_name)
        self.assertEqual(self.client.put(f"{url}reactions/hug/").status_code, 204)
        self.assertEqual(self.client.put(f"{url}reactions/wow/").status_code, 400)
        row = self.client.get(url).json()
        self.assertEqual(
            (row["comment_count"], row["reactions"], row["my_reactions"]),
            (1, {"heart": 0, "hug": 1}, ["hug"]),
        )
        self.assertEqual(self.client.get(f"{url}comments/").json()["count"], 1)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(
            self.client.delete(f"{BASE}comments/{comment.json()['id']}/").status_code,
            204,
        )
        self.act_as(self.alice)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_post_validation(self):
        self.act_as(self.alice)
        url = f"{BASE}{self.group.pk}/posts/"
        cases = [
            ({"body": ""}, "body", "Post must be between 1 and 2000 characters."),
            ({"body": "<b>x</b>"}, "body", "Post can't contain HTML tags."),
            (
                {"body": TEXT, "is_anonymous": False},
                "is_anonymous",
                "Make your profile public to post under your real name.",
            ),
            ({"body": TEXT, "author": 1}, "author", "This field can't be set."),
        ]
        for body, key, message in cases:
            with self.subTest(body=body):
                r = self.post_json(url, body)
                self.assertEqual(r.status_code, 400)
                self.assertEqual(r.json()[key], [message])

    def test_form_posts_are_refused(self):
        # A form post would turn a missing is_anonymous into "show my name".
        self.act_as(self.bob)
        r = self.client.post(
            f"{BASE}{self.group.pk}/posts/", {"body": TEXT}, format="multipart"
        )
        self.assertEqual(r.status_code, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    def test_hide_block_and_unblock(self):
        post = self.make_post(who=self.bob)
        url = f"{BASE}posts/{post['id']}/"
        self.act_as(self.alice)
        self.assertEqual(self.post_json(f"{url}hide/").status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.delete(f"{url}hide/").status_code, 204)
        self.assertEqual(self.post_json(f"{url}block-author/").status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)
        blocks = self.client.get(f"{BASE}blocks/")
        row = blocks.json()["results"][0]
        self.assertTrue(row["name"].startswith("Member-"))
        self.assertEqual(row["community"]["id"], self.group.pk)
        self.assertNotIn(self.bob.user.full_name, blocks.content.decode())
        self.assertEqual(
            self.client.delete(f"{BASE}blocks/{row['id']}/").status_code, 204
        )
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_creator_removes_a_member(self):
        post = self.make_post(who=self.bob)
        url = f"{BASE}posts/{post['id']}/remove-author/"
        self.act_as(self.alice)
        self.assertEqual(self.post_json(url).status_code, 404)
        self.act_as(self.owner)
        self.assertEqual(self.post_json(url).status_code, 204)
        self.act_as(self.bob)
        self.assertEqual(
            self.post_json(f"{BASE}{self.group.pk}/join/").status_code, 403
        )

    def test_post_throttle(self):
        rates = {**SimpleRateThrottle.THROTTLE_RATES, "community_posts": "2/hour"}
        with mock.patch.object(SimpleRateThrottle, "THROTTLE_RATES", rates):
            self.make_post()
            self.make_post()
            r = self.post_json(f"{BASE}{self.group.pk}/posts/", {"body": TEXT})
        self.assertEqual(r.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class ActivityAPITests(CommunityAPITestCase):
    def payload(self, **extra):
        city = City.objects.filter(is_verified=True).first()
        return {
            "activity_type": "coffee",
            "title": "Friday coffee",
            "description": "A quiet table for anyone who wants company.",
            "meeting_place": "Cafe on the corner, back table",
            "city": city.pk,
            "starts_at": (timezone.now() + timedelta(days=2)).isoformat(),
            "spots": 4,
            **extra,
        }

    def test_create_sign_up_and_cancel(self):
        url = f"{BASE}{self.group.pk}/activities/"
        self.act_as(self.alice)
        self.assertEqual(self.post_json(url, self.payload()).status_code, 403)
        self.act_as(self.owner)
        created = self.post_json(url, self.payload())
        self.assertEqual(created.status_code, 201, created.json())
        detail = f"{BASE}activities/{created.json()['id']}/"

        self.act_as(self.alice)
        listed = self.client.get(url).json()
        self.assertIn("public place", listed["safety_notice"])
        self.assertIsNone(listed["results"][0]["meeting_place"])
        signed = self.post_json(f"{detail}signup/").json()
        self.assertEqual(signed["meeting_place"], "Cafe on the corner, back table")
        self.assertIsNone(signed["attendees"])
        self.assertEqual(self.client.delete(f"{detail}signup/").status_code, 204)
        self.assertIsNone(self.client.get(detail).json()["meeting_place"])

        self.act_as(self.owner)
        self.assertEqual(
            self.client.get(detail).json()["attendees"],
            {"public_names": [], "private_count": 0},
        )
        self.assertEqual(
            self.post_json(f"{detail}cancel/").json()["status"], "cancelled"
        )

    def test_validation_messages(self):
        self.act_as(self.owner)
        r = self.post_json(
            f"{BASE}{self.group.pk}/activities/",
            self.payload(spots=99, title="!!", meeting_place="x"),
        )
        self.assertEqual(r.status_code, 400)
        self.assertEqual(
            r.json()["spots"], ["Spots must be a whole number between 2 and 50."]
        )
        self.assertIn("title", r.json())
        self.assertIn("meeting_place", r.json())


class ReportAndModerationAPITests(CommunityAPITestCase):
    def report(self, post_id, **extra):
        self.act_as(self.alice)
        return self.post_json(
            f"{BASE}reports/",
            {"target": "post", "id": post_id, "reason": "harassment", **extra},
        )

    def test_self_harm_report_returns_helplines(self):
        Helpline.objects.create(name="Test Helpline", number="1166")
        post = self.make_post(who=self.bob)
        r = self.report(post["id"], reason="self_harm")
        self.assertEqual(r.status_code, 201, r.json())
        self.assertEqual(
            [h["number"] for h in r.json()["safety"]["helplines"]], ["1166"]
        )
        self.assertIn("immediate danger", r.json()["safety"]["notice"])

    def test_other_reports_have_no_safety_block(self):
        post = self.make_post(who=self.bob)
        r = self.report(post["id"])
        self.assertIsNone(r.json()["safety"])
        self.assertEqual(self.report(post["id"]).status_code, 400)

    def test_admin_queue_ban_and_lift(self):
        post = self.make_post(who=self.bob)
        self.report(post["id"], description="They keep mocking people.")
        self.client.force_authenticate(self.admin)
        cases = "/api/v1/moderation/admin/content-cases/"
        queue = self.client.get(f"{cases}?status=open")
        self.assertNotIn(TEXT, queue.content.decode())
        row = queue.json()["results"][0]
        self.assertEqual((row["report_count"], row["reasons"]), (1, ["harassment"]))
        detail = self.client.get(f"{cases}{row['id']}/")
        self.assertEqual(detail.status_code, 200, detail.json())
        data = detail.json()
        self.assertEqual(data["content"]["post"]["body"], TEXT)
        self.assertEqual(data["author"]["user_id"], self.bob.user_id)
        self.assertNotIn(self.bob.user.full_name, detail.content.decode())
        self.assertEqual(data["reports"][0]["description"], "They keep mocking people.")
        url = f"{cases}{row['id']}/remove-and-ban/"
        bad = self.post_json(url, {"days": 5, "reason": "harassment"})
        self.assertEqual(bad.json()["days"], ["Choose 7, 15 or 30 days."])
        ban = self.post_json(url, {"days": 7, "reason": "harassment"})
        self.assertEqual(ban.status_code, 201, ban.json())

        self.act_as(self.bob)
        r = self.post_json(f"{BASE}{self.group.pk}/posts/", {"body": TEXT})
        self.assertEqual(r.status_code, 403)
        self.assertIn("paused until", r.json()["detail"])
        self.assertEqual(
            self.client.get(f"{BASE}me/").json()["ban"]["reason"], "harassment"
        )
        self.assertEqual(
            self.client.get(f"{BASE}{self.group.pk}/posts/").status_code, 200
        )

        self.client.force_authenticate(self.admin)
        bans = "/api/v1/moderation/admin/community-bans/"
        self.assertEqual(self.client.get(bans).json()["count"], 1)
        lifted = self.post_json(f"{bans}{ban.json()['id']}/lift/")
        self.assertEqual(lifted.status_code, 200)
        self.make_post(who=self.bob)

    def test_dismiss_remove_and_activity_and_community_cases(self):
        post = self.make_post(who=self.bob)
        first = self.report(post["id"]).json()
        self.assertTrue(first["id"])
        self.post_json(
            f"{BASE}reports/",
            {"target": "community", "id": self.group.pk, "reason": "spam"},
        )
        self.client.force_authenticate(self.admin)
        cases = "/api/v1/moderation/admin/content-cases/"
        rows = self.client.get(f"{cases}?status=open").json()["results"]
        by_kind = {row["kind"]: row["id"] for row in rows}
        detail = self.client.get(f"{cases}{by_kind['community']}/")
        self.assertEqual(detail.status_code, 200, detail.json())
        self.assertEqual(detail.json()["content"]["community"]["id"], self.group.pk)
        dismissed = self.post_json(f"{cases}{by_kind['post']}/dismiss/")
        self.assertEqual(dismissed.json()["status"], "dismissed")
        removed = self.post_json(f"{cases}{by_kind['community']}/remove/")
        self.assertEqual(removed.json()["status"], "removed")
        self.act_as(self.alice)
        self.assertEqual(self.client.get(f"{BASE}{self.group.pk}/").status_code, 404)

    def test_admin_removes_a_community_directly(self):
        self.client.force_authenticate(self.admin)
        r = self.post_json(f"{BASE}admin/communities/{self.group.pk}/remove/")
        self.assertEqual(r.json()["status"], "removed")
        self.assertEqual(
            self.post_json(f"{BASE}admin/communities/999999/remove/").status_code, 404
        )
