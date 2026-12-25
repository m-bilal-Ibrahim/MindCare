"""Service tests for community content reports, the admin queue and community
bans (6.8)."""

from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.utils import timezone

from apps.audit.models import AccessLog, AuditAction, AuditResource
from apps.communities import selectors as community_selectors
from apps.communities import services as communities
from apps.communities.exceptions import Forbidden, NotFound
from apps.communities.models import CommunityStatus, RemovedBy
from apps.communities.tests import factories as f
from apps.moderation import selectors, services
from apps.moderation.models import (
    CaseStatus,
    CommunityBan,
    ContentCase,
    ContentKind,
)
from core.exceptions import DomainValidationError
from core.testing import make_admin

TEXT = "Take two of these every night, you do not need a doctor."
DETAILS = "This tells people to skip their doctor."


class CaseTestCase(TestCase):
    def setUp(self):
        self.group = f.community()
        self.owner = self.group.creator
        self.author = f.joined(self.group)
        self.reporter = f.joined(self.group)
        self.admin = make_admin()
        self.post = communities.create_post(
            patient_profile=self.author, community_id=self.group.pk, body=TEXT
        )

    def report(self, reporter=None, target="post", item_id=None, **extra):
        data = {"reason": "dangerous_advice", **extra}
        return services.submit_content_report(
            patient_profile=reporter or self.reporter,
            target=target,
            item_id=item_id or self.post.pk,
            **data,
        )


class SubmitTests(CaseTestCase):
    def test_reports_about_one_item_share_a_case(self):
        first = self.report(description=DETAILS)
        second = self.report(reporter=self.owner)
        self.assertEqual(first.case_id, second.case_id)
        case = ContentCase.objects.get()
        self.assertEqual(
            (case.kind, case.post_id, case.target_user_id, case.is_priority),
            (ContentKind.POST, self.post.pk, self.author.user_id, False),
        )
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT description FROM moderation_contentreport WHERE id = %s",
                [first.pk],
            )
            self.assertNotIn("doctor", cursor.fetchone()[0])
        self.assertTrue(
            AccessLog.objects.filter(
                resource_type=AuditResource.COMMUNITY_REPORT,
                action=AuditAction.CREATE,
                actor_id=self.reporter.user_id,
            ).exists()
        )

    def test_severe_reason_makes_the_case_priority(self):
        self.report()
        self.report(reporter=self.owner, reason="self_harm")
        self.assertTrue(ContentCase.objects.get().is_priority)

    def test_once_per_item_even_after_it_is_closed(self):
        report = self.report()
        with self.assertRaises(DomainValidationError):
            self.report()
        services.dismiss_case(admin=self.admin, case_id=report.case_id)
        with self.assertRaises(DomainValidationError):
            self.report()
        self.assertNotEqual(self.report(reporter=self.owner).case_id, report.case_id)

    def test_cannot_report_own_content(self):
        with self.assertRaises(DomainValidationError):
            self.report(reporter=self.author)

    def test_only_what_you_can_see(self):
        outsider = f.member()
        with self.assertRaises(NotFound):
            self.report(reporter=outsider)
        # The community card is public, so anyone can report the community.
        self.report(reporter=outsider, target="community", item_id=self.group.pk)

    def test_comments_can_be_reported_and_banned_people_can_report(self):
        comment = communities.create_comment(
            patient_profile=self.author, post_id=self.post.pk, body="Trust me."
        )
        CommunityBan.objects.create(
            user=self.reporter.user,
            case=ContentCase.objects.create(
                kind=ContentKind.COMMUNITY,
                community=self.group,
                target_user=self.reporter.user,
                status=CaseStatus.REMOVED,
            ),
            reason="spam",
            days=7,
            ends_at=timezone.now() + timedelta(days=7),
            imposed_by=self.admin,
        )
        report = self.report(target="comment", item_id=comment.pk)
        self.assertEqual(report.case.comment_id, comment.pk)

    def test_validation(self):
        for key, extra in (
            ("reason", {"reason": "rude"}),
            ("description", {"description": "short"}),
            ("target", {"target": "user"}),
        ):
            with self.subTest(key=key):
                with self.assertRaises(DomainValidationError) as ctx:
                    self.report(**extra)
                self.assertIn(key, ctx.exception.errors)
        self.assertFalse(ContentCase.objects.exists())


class QueueTests(CaseTestCase):
    def test_priority_first_then_most_reported_then_oldest(self):
        other, third = (
            communities.create_post(
                patient_profile=self.author, community_id=self.group.pk, body=TEXT
            )
            for _ in range(2)
        )
        quiet = self.report().case_id
        popular = self.report(item_id=other.pk).case_id
        self.report(reporter=self.owner, item_id=other.pk)
        urgent = self.report(item_id=third.pk, reason="threats_or_violence").case_id
        self.assertEqual(
            [c.pk for c in selectors.content_cases(status="open")],
            [urgent, popular, quiet],
        )

    def test_reading_a_case_is_audited_and_shows_the_thread(self):
        communities.create_comment(
            patient_profile=self.reporter, post_id=self.post.pk, body="Is this safe?"
        )
        case_id = self.report(description=DETAILS).case_id
        data = services.read_case_for_admin(admin=self.admin, case_id=case_id)
        self.assertEqual(data["content"]["post"]["body"], TEXT)
        self.assertEqual(len(data["content"]["comments"]), 1)
        self.assertEqual(data["author"]["user_id"], self.author.user_id)
        # Anonymous author: the admin sees the nickname, never the real name.
        self.assertTrue(data["author"]["name"].startswith("Member-"))
        self.assertEqual(data["reports"][0]["description"], DETAILS)
        seen = set(
            AccessLog.objects.filter(
                resource_type=AuditResource.COMMUNITY_CASE,
                action=AuditAction.VIEW,
                actor_id=self.admin.pk,
            ).values_list("patient_user_id", flat=True)
        )
        self.assertEqual(seen, {self.author.user_id, self.reporter.user_id})
        with self.assertRaises(NotFound):
            services.read_case_for_admin(admin=self.admin, case_id=999999)

    def test_deleted_content_is_shown_only_while_the_case_is_open(self):
        case_id = self.report().case_id
        communities.delete_post(patient_profile=self.author, post_id=self.post.pk)
        data = services.read_case_for_admin(admin=self.admin, case_id=case_id)
        self.assertEqual(data["content"]["post"]["body"], TEXT)
        self.assertTrue(data["content"]["post"]["deleted"])
        services.dismiss_case(admin=self.admin, case_id=case_id)
        data = services.read_case_for_admin(admin=self.admin, case_id=case_id)
        self.assertIsNone(data["content"]["post"])


class ResolveTests(CaseTestCase):
    def test_dismiss_leaves_the_content(self):
        case_id = self.report().case_id
        services.dismiss_case(admin=self.admin, case_id=case_id)
        self.post.refresh_from_db()
        self.assertIsNone(self.post.deleted_at)
        with self.assertRaises(DomainValidationError):
            services.remove_case_content(admin=self.admin, case_id=case_id)

    def test_remove_takes_the_post_down(self):
        case_id = self.report().case_id
        case = services.remove_case_content(admin=self.admin, case_id=case_id)
        self.post.refresh_from_db()
        self.assertEqual(
            (case.status, self.post.removed_by),
            (CaseStatus.REMOVED, RemovedBy.ADMIN),
        )

    def test_remove_a_community(self):
        case_id = self.report(target="community", item_id=self.group.pk).case_id
        services.remove_case_content(admin=self.admin, case_id=case_id)
        self.group.refresh_from_db()
        self.assertEqual(self.group.status, CommunityStatus.REMOVED)

    def ban(self, days=7):
        case_id = self.report().case_id
        return services.remove_and_ban(
            admin=self.admin, case_id=case_id, days=days, reason="dangerous_advice"
        )

    def test_ban_stops_writing_but_not_reading(self):
        other = communities.create_post(
            patient_profile=self.reporter, community_id=self.group.pk, body=TEXT
        )
        ban = self.ban()
        self.assertAlmostEqual(
            ban.ends_at, timezone.now() + timedelta(days=7), delta=timedelta(minutes=1)
        )
        writes = (
            lambda: communities.create_post(
                patient_profile=self.author, community_id=self.group.pk, body=TEXT
            ),
            lambda: communities.create_comment(
                patient_profile=self.author, post_id=other.pk, body="Hello there"
            ),
            lambda: communities.react(
                patient_profile=self.author, post_id=other.pk, kind="hug"
            ),
        )
        for write in writes:
            with self.assertRaises(Forbidden) as ctx:
                write()
            self.assertEqual(ctx.exception.code, "community_banned")
            self.assertIn("paused until", ctx.exception.message)
        self.assertTrue(community_selectors.feed(self.author).exists())
        self.assertTrue(self.author.user.is_active)

    def test_ban_lifts_by_itself_and_can_be_lifted(self):
        ban = self.ban()
        later = ban.ends_at + timedelta(seconds=1)
        self.assertIsNone(
            selectors.active_community_ban(user=self.author.user, now=later)
        )
        self.assertEqual([b.pk for b in selectors.active_bans()], [ban.pk])
        services.lift_ban(admin=self.admin, ban_id=ban.pk)
        self.assertIsNone(selectors.active_community_ban(user=self.author.user))
        with self.assertRaises(DomainValidationError):
            services.lift_ban(admin=self.admin, ban_id=ban.pk)

    def test_ban_choices(self):
        case_id = self.report().case_id
        for key, days, reason in (("days", 10, "spam"), ("reason", 7, "rude")):
            with self.subTest(key=key):
                with self.assertRaises(DomainValidationError) as ctx:
                    services.remove_and_ban(
                        admin=self.admin, case_id=case_id, days=days, reason=reason
                    )
                self.assertIn(key, ctx.exception.errors)
        self.assertFalse(CommunityBan.objects.exists())
