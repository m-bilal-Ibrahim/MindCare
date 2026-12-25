"""Service-layer tests for communities (6.8): creator applications, communities
and membership."""

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.audit.models import AccessLog, AuditAction, AuditResource
from apps.communities import services
from apps.communities.exceptions import Forbidden, NotFound
from apps.communities.models import (
    ApplicationStatus,
    Community,
    CommunityStatus,
    CreatorApplication,
    Membership,
    MembershipStatus,
)
from apps.communities.tests import factories as f
from apps.notifications.models import Notification, NotificationType
from core.exceptions import DomainValidationError
from core.testing import make_admin


def apply(profile, **extra):
    data = {"story": f.STORY, "motivation": f.MOTIVATION, **extra}
    return services.apply_to_create(patient_profile=profile, **data)


class ApplicationTests(TestCase):
    def test_public_patient_applies_and_admins_are_told(self):
        admin = make_admin()
        profile = f.member(public=True)
        with self.captureOnCommitCallbacks(execute=True):
            application = apply(profile)
        self.assertEqual(application.status, ApplicationStatus.PENDING)
        self.assertTrue(
            Notification.objects.filter(
                recipient=admin,
                type=NotificationType.COMMUNITY_APPLICATION_SUBMITTED,
                target_id=application.pk,
            ).exists()
        )
        self.assertTrue(
            AccessLog.objects.filter(
                resource_type=AuditResource.COMMUNITY_APPLICATION,
                action=AuditAction.CREATE,
                patient_user_id=profile.user_id,
            ).exists()
        )

    def test_story_is_encrypted_at_rest(self):
        application = apply(f.member(public=True))
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT story, motivation FROM communities_creatorapplication "
                "WHERE id = %s",
                [application.pk],
            )
            story, motivation = cursor.fetchone()
        self.assertNotIn("anxiety", story)
        self.assertNotIn("listens", motivation)

    def test_private_profile_cannot_apply(self):
        with self.assertRaises(DomainValidationError) as ctx:
            apply(f.member())
        self.assertEqual(
            ctx.exception.errors["non_field_errors"], [services.PUBLIC_TO_APPLY]
        )

    def test_story_and_motivation_rules(self):
        profile = f.member(public=True)
        for field, value in (
            ("story", "Too short."),
            ("story", "<script>alert(1)</script>" + f.STORY),
            ("motivation", "short"),
        ):
            with self.subTest(field=field, value=value[:20]):
                with self.assertRaises(DomainValidationError) as ctx:
                    apply(profile, **{field: value})
                self.assertIn(field, ctx.exception.errors)
        self.assertFalse(CreatorApplication.objects.exists())

    def test_one_pending_application(self):
        profile = f.member(public=True)
        apply(profile)
        with self.assertRaises(DomainValidationError) as ctx:
            apply(profile)
        self.assertEqual(
            ctx.exception.errors["non_field_errors"], [services.ALREADY_PENDING]
        )

    def test_approved_creator_cannot_apply_again(self):
        profile = f.creator()
        with self.assertRaises(DomainValidationError):
            apply(profile)

    def test_approve_notifies_and_cannot_be_repeated(self):
        profile = f.member(public=True)
        application = apply(profile)
        admin = make_admin()
        with self.captureOnCommitCallbacks(execute=True):
            services.approve_application(admin=admin, application_id=application.pk)
        application.refresh_from_db()
        self.assertEqual(application.status, ApplicationStatus.APPROVED)
        self.assertEqual(application.reviewed_by, admin)
        self.assertTrue(
            Notification.objects.filter(
                recipient=profile.user,
                type=NotificationType.COMMUNITY_APPLICATION_APPROVED,
            ).exists()
        )
        with self.assertRaises(DomainValidationError):
            services.reject_application(admin=admin, application_id=application.pk)

    def test_rejected_can_reapply_after_30_days(self):
        profile = f.member(public=True)
        application = apply(profile)
        services.reject_application(
            admin=make_admin(),
            application_id=application.pk,
            reason="Please tell us more about your experience.",
        )
        with self.assertRaises(DomainValidationError) as ctx:
            apply(profile)
        self.assertIn("apply again", ctx.exception.errors["non_field_errors"][0])
        CreatorApplication.objects.filter(pk=application.pk).update(
            reviewed_at=timezone.now() - timedelta(days=31)
        )
        self.assertEqual(apply(profile).status, ApplicationStatus.PENDING)

    def test_review_reason_is_validated(self):
        application = apply(f.member(public=True))
        with self.assertRaises(DomainValidationError) as ctx:
            services.reject_application(
                admin=make_admin(), application_id=application.pk, reason="no"
            )
        self.assertIn("reason", ctx.exception.errors)

    def test_revoke_stops_creating(self):
        profile = f.creator()
        application = CreatorApplication.objects.get(patient=profile)
        services.revoke_approval(admin=make_admin(), application_id=application.pk)
        with self.assertRaises(Forbidden):
            f.community(owner=profile)

    def test_admin_read_is_audited(self):
        application = apply(f.member(public=True))
        admin = make_admin()
        services.read_application_for_admin(admin=admin, application_id=application.pk)
        self.assertTrue(
            AccessLog.objects.filter(
                actor_id=admin.pk,
                action=AuditAction.VIEW,
                resource_type=AuditResource.COMMUNITY_APPLICATION,
                resource_id=str(application.pk),
            ).exists()
        )
        with self.assertRaises(NotFound):
            services.read_application_for_admin(admin=admin, application_id=999999)


class CommunityTests(TestCase):
    def test_creator_creates_and_is_a_member(self):
        profile = f.creator()
        group = f.community(owner=profile, name="  Calm   Mornings ")
        self.assertEqual(group.name, "Calm Mornings")
        membership = Membership.objects.get(community=group, patient=profile)
        self.assertEqual(membership.status, MembershipStatus.ACTIVE)
        self.assertTrue(membership.nickname.startswith("Member-"))
        self.assertNotEqual(membership.nickname, profile.pseudonym)

    def test_only_approved_public_creators(self):
        with self.assertRaises(Forbidden):
            f.community(owner=f.member(public=True))
        profile = f.creator()
        profile.is_profile_public = False
        profile.save(update_fields=["is_profile_public", "updated_at"])
        with self.assertRaises(Forbidden):
            f.community(owner=profile)

    def test_at_most_three_open_communities(self):
        profile = f.creator()
        first = f.community(owner=profile)
        f.community(owner=profile)
        f.community(owner=profile)
        with self.assertRaises(DomainValidationError):
            f.community(owner=profile)
        services.close_community(patient_profile=profile, community_id=first.pk)
        f.community(owner=profile)

    def test_name_rules_and_uniqueness(self):
        profile = f.creator()
        f.community(owner=profile, name="Calm Mornings")
        for name in ("calm mornings", "ab", "x" * 61, "Calm <b>", "123456"):
            with self.subTest(name=name):
                with self.assertRaises(DomainValidationError) as ctx:
                    f.community(owner=profile, name=name)
                self.assertIn("name", ctx.exception.errors)
        self.assertEqual(Community.objects.count(), 1)

    def test_join_leave_and_rejoin_keeps_nickname(self):
        group = f.community()
        profile = f.member()
        first = services.join_community(patient_profile=profile, community_id=group.pk)
        again = services.join_community(patient_profile=profile, community_id=group.pk)
        self.assertEqual(first.pk, again.pk)
        services.leave_community(patient_profile=profile, community_id=group.pk)
        first.refresh_from_db()
        self.assertEqual(first.status, MembershipStatus.LEFT)
        back = services.join_community(patient_profile=profile, community_id=group.pk)
        self.assertEqual(
            (back.pk, back.nickname, back.status),
            (first.pk, first.nickname, MembershipStatus.ACTIVE),
        )

    def test_nicknames_differ_between_communities(self):
        profile = f.member()
        names = set()
        for _ in range(3):
            group = f.community()
            names.add(
                services.join_community(
                    patient_profile=profile, community_id=group.pk
                ).nickname
            )
        self.assertEqual(len(names), 3)

    def test_removed_member_cannot_rejoin(self):
        group = f.community()
        profile = f.joined(group)
        Membership.objects.filter(patient=profile).update(
            status=MembershipStatus.REMOVED
        )
        with self.assertRaises(Forbidden):
            services.join_community(patient_profile=profile, community_id=group.pk)

    def test_owner_cannot_leave(self):
        group = f.community()
        with self.assertRaises(DomainValidationError):
            services.leave_community(
                patient_profile=group.creator, community_id=group.pk
            )

    def test_closed_community_cannot_be_joined_and_only_owner_closes(self):
        group = f.community()
        outsider = f.joined(group)
        with self.assertRaises(NotFound):
            services.close_community(patient_profile=outsider, community_id=group.pk)
        services.close_community(patient_profile=group.creator, community_id=group.pk)
        group.refresh_from_db()
        self.assertEqual(group.status, CommunityStatus.CLOSED)
        with self.assertRaises(NotFound):
            services.join_community(patient_profile=f.member(), community_id=group.pk)

    def test_deactivated_creators_community_cannot_be_joined(self):
        group = f.community()
        group.creator.user.is_active = False
        group.creator.user.save(update_fields=["is_active"])
        with self.assertRaises(NotFound):
            services.join_community(patient_profile=f.member(), community_id=group.pk)

    def test_admin_removes_a_community(self):
        group = f.community()
        services.remove_community(admin=make_admin(), community_id=group.pk)
        group.refresh_from_db()
        self.assertEqual(group.status, CommunityStatus.REMOVED)
