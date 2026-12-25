"""Service and selector tests for community posts, comments, reactions, hiding,
blocking and creator moderation (6.8)."""

from django.db import connection
from django.test import TestCase

from apps.audit.models import AccessLog, AuditAction, AuditResource
from apps.communities import selectors, services
from apps.communities.exceptions import Forbidden, NotFound
from apps.communities.models import (
    Block,
    Membership,
    MembershipStatus,
    Reaction,
    RemovedBy,
)
from apps.communities.tests import factories as f
from apps.notifications.models import Notification, NotificationType
from core.exceptions import DomainValidationError

TEXT = "Today I walked to the shop on my own."


class ContentTestCase(TestCase):
    def setUp(self):
        self.group = f.community()
        self.owner = self.group.creator
        self.alice = f.joined(self.group)
        self.bob = f.joined(self.group, public=True)

    def post(self, author=None, **extra):
        data = {"body": TEXT, **extra}
        return services.create_post(
            patient_profile=author or self.alice, community_id=self.group.pk, **data
        )

    def comment(self, post, author=None, **extra):
        data = {"body": "Well done, that matters.", **extra}
        return services.create_comment(
            patient_profile=author or self.bob, post_id=post.pk, **data
        )

    def feed_ids(self, viewer):
        return set(selectors.feed(viewer).values_list("pk", flat=True))


class PostTests(ContentTestCase):
    def test_anonymous_by_default_and_encrypted_and_audited(self):
        post = self.post()
        self.assertTrue(post.is_anonymous)
        with connection.cursor() as cursor:
            cursor.execute("SELECT body FROM communities_post WHERE id = %s", [post.pk])
            self.assertNotIn("walked", cursor.fetchone()[0])
        self.assertTrue(
            AccessLog.objects.filter(
                resource_type=AuditResource.COMMUNITY_POST,
                action=AuditAction.CREATE,
                patient_user_id=self.alice.user_id,
            ).exists()
        )

    def test_anonymous_card_never_shows_identity(self):
        post = self.post(author=self.bob)
        nickname = Membership.objects.get(
            patient=self.bob, community=self.group
        ).nickname
        self.assertEqual(
            selectors.author_card(post, viewer=self.alice),
            {
                "name": nickname,
                "is_anonymous": True,
                "is_mine": False,
                "is_creator": False,
            },
        )

    def test_creator_posting_anonymously_is_not_marked_as_creator(self):
        post = self.post(author=self.owner)
        self.assertFalse(selectors.author_card(post, viewer=self.alice)["is_creator"])
        named = self.post(author=self.owner, is_anonymous=False)
        card = selectors.author_card(named, viewer=self.alice)
        self.assertTrue(card["is_creator"])
        self.assertEqual(card["name"], self.owner.user.full_name)

    def test_named_post_needs_a_public_profile(self):
        with self.assertRaises(DomainValidationError) as ctx:
            self.post(is_anonymous=False)
        self.assertIn("is_anonymous", ctx.exception.errors)

    def test_named_post_of_someone_now_private_shows_the_pseudonym(self):
        post = self.post(author=self.bob, is_anonymous=False)
        self.bob.is_profile_public = False
        self.bob.save(update_fields=["is_profile_public", "updated_at"])
        post = selectors.feed(self.alice).get(pk=post.pk)
        self.assertEqual(
            selectors.author_card(post, viewer=self.alice)["name"], self.bob.pseudonym
        )

    def test_body_rules(self):
        for body in ("", "   ", "!!!", "<b>hi</b>", "a" * 2001):
            with self.subTest(body=body[:10]):
                with self.assertRaises(DomainValidationError) as ctx:
                    self.post(body=body)
                self.assertIn("body", ctx.exception.errors)

    def test_only_members_post_and_read(self):
        outsider = f.member()
        with self.assertRaises(Forbidden):
            self.post(author=outsider)
        with self.assertRaises(Forbidden):
            selectors.community_posts(outsider, self.group.pk)
        self.post()
        self.assertEqual(self.feed_ids(outsider), set())

    def test_closed_community_is_read_only(self):
        post = self.post()
        services.close_community(patient_profile=self.owner, community_id=self.group.pk)
        with self.assertRaises(Forbidden):
            self.post()
        with self.assertRaises(Forbidden):
            self.comment(post)
        with self.assertRaises(Forbidden):
            services.react(patient_profile=self.bob, post_id=post.pk, kind="hug")
        self.assertIn(post.pk, self.feed_ids(self.bob))

    def test_removed_community_and_deactivated_author_are_hidden(self):
        mine = self.post()
        theirs = self.post(author=self.bob)
        self.alice.user.is_active = False
        self.alice.user.save(update_fields=["is_active"])
        self.assertEqual(self.feed_ids(self.bob), {theirs.pk})
        self.group.status = "removed"
        self.group.save(update_fields=["status"])
        self.assertEqual(self.feed_ids(self.bob), set())
        self.assertNotIn(mine.pk, self.feed_ids(self.owner))

    def test_author_deletes_own_post_and_others_cannot(self):
        post = self.post()
        with self.assertRaises(NotFound):
            services.delete_post(patient_profile=self.bob, post_id=post.pk)
        services.delete_post(patient_profile=self.alice, post_id=post.pk)
        post.refresh_from_db()
        self.assertEqual(post.removed_by, RemovedBy.AUTHOR)
        self.assertNotIn(post.pk, self.feed_ids(self.bob))
        with self.assertRaises(NotFound):
            services.delete_post(patient_profile=self.alice, post_id=post.pk)

    def test_creator_removes_any_post_and_comment(self):
        post = self.post()
        comment = self.comment(post)
        services.delete_comment(patient_profile=self.owner, comment_id=comment.pk)
        services.delete_post(patient_profile=self.owner, post_id=post.pk)
        post.refresh_from_db()
        comment.refresh_from_db()
        self.assertEqual(
            (post.removed_by, comment.removed_by),
            (RemovedBy.CREATOR, RemovedBy.CREATOR),
        )

    def test_listing_posts_does_not_query_per_post(self):
        def read():
            for post in selectors.feed(self.alice):
                selectors.author_card(post, viewer=self.alice)
                _ = (post.comment_count, post.hearts, post.my_reaction_rows)

        self.comment(self.post(author=self.bob))
        with self.assertNumQueries(2):
            read()
        for _ in range(3):
            self.comment(self.post(author=self.bob, is_anonymous=False))
        with self.assertNumQueries(2):
            read()


class CommentAndReactionTests(ContentTestCase):
    def comment_notices(self):
        return Notification.objects.filter(type=NotificationType.COMMUNITY_COMMENT)

    def test_comment_notifies_the_author_once_while_unread(self):
        post = self.post()
        for _ in range(2):
            with self.captureOnCommitCallbacks(execute=True):
                self.comment(post)
        rows = self.comment_notices().filter(recipient=self.alice.user)
        self.assertEqual(rows.count(), 1)
        self.assertNotIn(self.group.name, rows[0].body)
        rows.update(is_read=True)
        with self.captureOnCommitCallbacks(execute=True):
            self.comment(post)
        self.assertEqual(rows.count(), 2)

    def test_own_comment_does_not_notify(self):
        post = self.post()
        with self.captureOnCommitCallbacks(execute=True):
            self.comment(post, author=self.alice)
        self.assertFalse(self.comment_notices().exists())

    def test_comment_rules(self):
        post = self.post()
        with self.assertRaises(DomainValidationError) as ctx:
            self.comment(post, body="a" * 1001)
        self.assertIn("body", ctx.exception.errors)

    def test_reactions_are_idempotent_and_counted(self):
        post = self.post()
        for _ in range(2):
            services.react(patient_profile=self.bob, post_id=post.pk, kind="heart")
        services.react(patient_profile=self.bob, post_id=post.pk, kind="hug")
        row = selectors.feed(self.bob).get(pk=post.pk)
        self.assertEqual((row.hearts, row.hugs), (1, 1))
        self.assertEqual(sorted(r.kind for r in row.my_reaction_rows), ["heart", "hug"])
        for _ in range(2):
            services.unreact(patient_profile=self.bob, post_id=post.pk, kind="heart")
        self.assertEqual(Reaction.objects.count(), 1)
        with self.assertRaises(DomainValidationError):
            services.react(patient_profile=self.bob, post_id=post.pk, kind="angry")


class HideAndBlockTests(ContentTestCase):
    def test_hide_and_unhide(self):
        post = self.post()
        services.hide_post(patient_profile=self.bob, post_id=post.pk)
        services.hide_post(patient_profile=self.bob, post_id=post.pk)
        self.assertNotIn(post.pk, self.feed_ids(self.bob))
        self.assertIn(post.pk, self.feed_ids(self.owner))
        services.unhide_post(patient_profile=self.bob, post_id=post.pk)
        self.assertIn(post.pk, self.feed_ids(self.bob))

    def test_blocking_an_anonymous_author_does_not_link_identities(self):
        anonymous = self.post(author=self.bob)
        named = self.post(author=self.bob, is_anonymous=False)
        other = f.community()
        services.join_community(patient_profile=self.bob, community_id=other.pk)
        services.join_community(patient_profile=self.alice, community_id=other.pk)
        elsewhere = services.create_post(
            patient_profile=self.bob, community_id=other.pk, body=TEXT
        )
        services.block_author(patient_profile=self.alice, post_id=anonymous.pk)
        seen = self.feed_ids(self.alice)
        self.assertNotIn(anonymous.pk, seen)
        self.assertIn(named.pk, seen)
        self.assertIn(elsewhere.pk, seen)

    def test_blocking_a_named_author_hides_only_named_items(self):
        anonymous = self.post(author=self.bob)
        named = self.post(author=self.bob, is_anonymous=False)
        mine = self.post()
        self.comment(mine, is_anonymous=False)
        quiet = self.comment(mine)
        for _ in range(2):
            services.block_author(patient_profile=self.alice, post_id=named.pk)
        self.assertEqual(Block.objects.count(), 1)
        seen = self.feed_ids(self.alice)
        self.assertIn(anonymous.pk, seen)
        self.assertNotIn(named.pk, seen)
        self.assertEqual(
            [c.pk for c in selectors.post_comments(self.alice, mine.pk)], [quiet.pk]
        )
        self.assertEqual(selectors.feed(self.alice).get(pk=mine.pk).comment_count, 1)

    def test_blocked_commenter_does_not_notify(self):
        mine = self.post()
        theirs = self.post(author=self.bob)
        services.block_author(patient_profile=self.alice, post_id=theirs.pk)
        with self.captureOnCommitCallbacks(execute=True):
            self.comment(mine)
        self.assertFalse(
            Notification.objects.filter(
                type=NotificationType.COMMUNITY_COMMENT
            ).exists()
        )

    def test_block_list_shows_what_was_seen_and_unblock(self):
        post = self.post(author=self.bob)
        services.block_author(patient_profile=self.alice, post_id=post.pk)
        row = selectors.blocks(self.alice)[0]
        self.assertEqual(selectors.block_name(row), post.author.nickname)
        with self.assertRaises(NotFound):
            services.unblock(patient_profile=self.bob, block_id=row.pk)
        services.unblock(patient_profile=self.alice, block_id=row.pk)
        self.assertIn(post.pk, self.feed_ids(self.alice))

    def test_cannot_block_yourself(self):
        post = self.post()
        with self.assertRaises(DomainValidationError):
            services.block_author(patient_profile=self.alice, post_id=post.pk)


class RemoveMemberTests(ContentTestCase):
    def test_creator_removes_the_author_of_an_item(self):
        anonymous = self.post(author=self.bob)
        named = self.post(author=self.bob, is_anonymous=False)
        services.remove_author(patient_profile=self.owner, post_id=anonymous.pk)
        membership = Membership.objects.get(patient=self.bob, community=self.group)
        self.assertEqual(membership.status, MembershipStatus.REMOVED)
        # The same answer again through the named post: nothing to link.
        self.assertIsNone(
            services.remove_author(patient_profile=self.owner, post_id=named.pk)
        )
        # A removed member no longer finds the community at all.
        with self.assertRaises(NotFound):
            self.post(author=self.bob)

    def test_only_the_creator_and_never_themselves(self):
        post = self.post()
        with self.assertRaises(NotFound):
            services.remove_author(patient_profile=self.bob, post_id=post.pk)
        own = self.post(author=self.owner)
        with self.assertRaises(DomainValidationError):
            services.remove_author(patient_profile=self.owner, post_id=own.pk)


class DiscoverTests(ContentTestCase):
    def ids(self, viewer, **kwargs):
        return [c.pk for c in selectors.communities(viewer, **kwargs)]

    def test_discover_search_topic_and_joined(self):
        other = f.community(name="Evening Walkers")
        rows = {c.pk: c for c in selectors.communities(self.alice)}
        self.assertEqual(set(rows), {self.group.pk, other.pk})
        self.assertEqual(
            (rows[self.group.pk].member_count, rows[self.group.pk].is_member),
            (3, True),
        )
        self.assertFalse(rows[other.pk].is_member)
        self.assertEqual(self.ids(self.alice, search="walk"), [other.pk])
        self.assertEqual(self.ids(self.alice, topic="grief"), [])
        self.assertEqual(self.ids(self.alice, joined=True), [self.group.pk])

    def test_closed_is_hidden_from_discovery_but_kept_for_members(self):
        services.close_community(patient_profile=self.owner, community_id=self.group.pk)
        outsider = f.member()
        self.assertEqual(self.ids(outsider), [])
        with self.assertRaises(NotFound):
            selectors.community_for(outsider, self.group.pk)
        self.assertEqual(
            selectors.community_for(self.alice, self.group.pk).pk, self.group.pk
        )
        self.assertEqual(self.ids(self.alice, joined=True), [self.group.pk])
