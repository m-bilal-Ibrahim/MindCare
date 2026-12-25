"""The 30-day erasure of deleted posts and comments (6.8)."""

from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.communities import services
from apps.communities.models import Comment, Post, Reaction
from apps.communities.tests import factories as f
from apps.moderation import services as moderation
from apps.moderation.models import ContentCase
from core.testing import make_admin

TEXT = "A short note I may want to take back."


class PurgeTests(TestCase):
    def setUp(self):
        self.group = f.community()
        self.author = f.joined(self.group)
        self.reader = f.joined(self.group)

    def post(self):
        return services.create_post(
            patient_profile=self.author, community_id=self.group.pk, body=TEXT
        )

    def comment(self, post):
        return services.create_comment(
            patient_profile=self.author, post_id=post.pk, body=TEXT
        )

    def age(self, *items, days=31):
        for item in items:
            type(item).objects.filter(pk=item.pk).update(
                deleted_at=timezone.now() - timedelta(days=days)
            )

    def report(self, target, item):
        return moderation.submit_content_report(
            patient_profile=self.reader, target=target, item_id=item.pk, reason="spam"
        )

    def test_erases_only_what_was_deleted_30_days_ago(self):
        old, recent, live = self.post(), self.post(), self.post()
        services.react(patient_profile=self.reader, post_id=old.pk, kind="hug")
        under_old = self.comment(old)
        old_comment = self.comment(live)
        self.age(old, old_comment)
        self.age(recent, days=29)
        self.assertEqual(services.purge_deleted_content(), 2)
        self.assertEqual(
            set(Post.objects.values_list("pk", flat=True)), {recent.pk, live.pk}
        )
        self.assertFalse(
            Comment.objects.filter(pk__in=[under_old.pk, old_comment.pk]).exists()
        )
        self.assertFalse(Reaction.objects.exists())

    def test_open_cases_keep_the_text_until_resolved(self):
        reported, parent = self.post(), self.post()
        reported_comment = self.comment(parent)
        first = self.report("post", reported)
        second = self.report("comment", reported_comment)
        self.age(reported, parent, reported_comment)
        self.assertEqual(services.purge_deleted_content(), 0)
        for report in (first, second):
            moderation.dismiss_case(admin=make_admin(), case_id=report.case_id)
        self.assertEqual(services.purge_deleted_content(), 3)
        self.assertEqual(ContentCase.objects.filter(post__isnull=True).count(), 2)

    def test_never_needs_the_encryption_key(self):
        post = self.post()
        comment = self.comment(post)
        report = self.report("comment", comment)
        moderation.dismiss_case(admin=make_admin(), case_id=report.case_id)
        self.age(post, comment)
        other = self.post()
        self.comment(other)
        self.age(other)
        with override_settings(FIELD_ENCRYPTION_KEY=""):
            # One comment and two posts; the other comment goes with its post.
            self.assertEqual(services.purge_deleted_content(), 3)
        self.assertFalse(Post.objects.exists())

    def test_run_maintenance_includes_it(self):
        post = self.post()
        self.age(post)
        call_command("run_maintenance", "--only", "community_content", stdout=None)
        self.assertFalse(Post.objects.exists())
