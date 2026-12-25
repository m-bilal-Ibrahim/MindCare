"""Service and selector tests for community activities (6.8)."""

from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.utils import timezone

from apps.accounts.services import deactivate_account
from apps.communities import selectors, services
from apps.communities.exceptions import Forbidden, NotFound
from apps.communities.models import Activity, ActivitySignup, ActivityStatus
from apps.communities.tests import factories as f
from apps.notifications.models import Notification, NotificationType
from apps.reference.models import City
from core.exceptions import DomainValidationError
from core.testing import make_admin

PLACE = "Gate 2 of Model Town Park, by the benches"


class ActivityTestCase(TestCase):
    def setUp(self):
        self.group = f.community()
        self.owner = self.group.creator
        self.alice = f.joined(self.group)
        self.bob = f.joined(self.group, public=True)
        self.city = City.objects.filter(is_verified=True).first()

    def create(self, organiser=None, **extra):
        data = {
            "activity_type": "walk",
            "title": "Sunday morning walk",
            "description": "A slow walk, no pressure to talk.",
            "meeting_place": PLACE,
            "city": self.city.pk,
            "starts_at": timezone.now() + timedelta(days=3),
            "spots": 5,
            **extra,
        }
        return services.create_activity(
            patient_profile=organiser or self.owner,
            community_id=self.group.pk,
            **data,
        )

    def sign_up(self, who, activity):
        services.sign_up(patient_profile=who, activity_id=activity.pk)

    def card(self, who, activity):
        row = selectors.activity_for(who, activity.pk)
        return selectors.activity_card(row, viewer=who)


class CreateTests(ActivityTestCase):
    def test_only_the_creator_organises(self):
        with self.assertRaises(Forbidden):
            self.create(organiser=self.bob)
        with self.assertRaises(Forbidden):
            self.create(organiser=f.member())
        self.assertEqual(self.create().status, ActivityStatus.SCHEDULED)

    def test_private_creator_cannot_organise(self):
        self.owner.is_profile_public = False
        self.owner.save(update_fields=["is_profile_public", "updated_at"])
        with self.assertRaises(Forbidden):
            self.create()

    def test_details_are_encrypted(self):
        activity = self.create()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT description, meeting_place FROM communities_activity "
                "WHERE id = %s",
                [activity.pk],
            )
            description, place = cursor.fetchone()
        self.assertNotIn("slow", description)
        self.assertNotIn("Model Town", place)

    def test_validation(self):
        now = timezone.now()
        unverified = City.objects.create(country=self.city.country, name="Nowhere")
        cases = [
            ("activity_type", "party"),
            ("title", "!!"),
            ("title", "x" * 81),
            ("description", "short"),
            ("meeting_place", "x"),
            ("meeting_place", "a" * 201),
            ("city", 999999),
            ("city", unverified.pk),
            ("starts_at", now + timedelta(minutes=30)),
            ("starts_at", now + timedelta(days=91)),
            ("spots", 1),
            ("spots", 51),
        ]
        for field, value in cases:
            with self.subTest(field=field, value=str(value)[:20]):
                with self.assertRaises(DomainValidationError) as ctx:
                    self.create(**{field: value})
                self.assertIn(field, ctx.exception.errors)
        self.assertFalse(Activity.objects.exists())


class SignUpTests(ActivityTestCase):
    def test_meeting_place_only_for_organiser_and_signed_up(self):
        activity = self.create()
        self.assertIsNone(self.card(self.alice, activity)["meeting_place"])
        self.assertEqual(self.card(self.owner, activity)["meeting_place"], PLACE)
        self.sign_up(self.alice, activity)
        card = self.card(self.alice, activity)
        self.assertEqual(
            (card["meeting_place"], card["spots_taken"], card["signed_up"]),
            (PLACE, 1, True),
        )
        self.assertIsNone(card["attendees"])

    def test_organiser_sees_only_public_names(self):
        activity = self.create()
        self.sign_up(self.alice, activity)
        self.sign_up(self.bob, activity)
        self.assertEqual(
            self.card(self.owner, activity)["attendees"],
            {"public_names": [self.bob.user.full_name], "private_count": 1},
        )

    def test_full_activity_and_repeat_sign_up(self):
        activity = self.create(spots=2)
        self.sign_up(self.alice, activity)
        self.sign_up(self.alice, activity)
        self.sign_up(self.bob, activity)
        with self.assertRaises(DomainValidationError) as ctx:
            self.sign_up(f.joined(self.group), activity)
        self.assertEqual(
            ctx.exception.errors["non_field_errors"], [services.ACTIVITY_FULL]
        )
        self.assertEqual(ActivitySignup.objects.count(), 2)

    def test_withdraw(self):
        activity = self.create()
        self.sign_up(self.alice, activity)
        for _ in range(2):
            services.withdraw(patient_profile=self.alice, activity_id=activity.pk)
        self.assertFalse(ActivitySignup.objects.exists())

    def test_non_members_and_organiser_cannot_sign_up(self):
        activity = self.create()
        with self.assertRaises(NotFound):
            self.sign_up(f.member(), activity)
        with self.assertRaises(DomainValidationError):
            self.sign_up(self.owner, activity)

    def test_cannot_join_or_leave_after_the_start(self):
        activity = self.create()
        self.sign_up(self.alice, activity)
        Activity.objects.filter(pk=activity.pk).update(
            starts_at=timezone.now() - timedelta(minutes=1)
        )
        with self.assertRaises(DomainValidationError):
            self.sign_up(self.bob, activity)
        with self.assertRaises(DomainValidationError):
            services.withdraw(patient_profile=self.alice, activity_id=activity.pk)


class CancelTests(ActivityTestCase):
    def cancelled_notices(self):
        return Notification.objects.filter(
            type=NotificationType.COMMUNITY_ACTIVITY_CANCELLED
        )

    def test_creator_cancels_and_signed_up_people_are_told(self):
        activity = self.create()
        self.sign_up(self.alice, activity)
        with self.assertRaises(NotFound):
            services.cancel_activity(patient_profile=self.bob, activity_id=activity.pk)
        with self.captureOnCommitCallbacks(execute=True):
            services.cancel_activity(
                patient_profile=self.owner, activity_id=activity.pk
            )
        self.assertEqual(
            list(self.cancelled_notices().values_list("recipient_id", flat=True)),
            [self.alice.user_id],
        )
        self.assertNotIn("Park", self.cancelled_notices().get().body)
        with self.assertRaises(DomainValidationError):
            self.sign_up(self.bob, activity)
        with self.assertRaises(DomainValidationError):
            services.cancel_activity(
                patient_profile=self.owner, activity_id=activity.pk
            )

    def test_closing_the_community_cancels(self):
        activity = self.create()
        services.close_community(patient_profile=self.owner, community_id=self.group.pk)
        activity.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.CANCELLED)

    def test_removing_a_member_takes_them_off(self):
        activity = self.create()
        self.sign_up(self.alice, activity)
        post = services.create_post(
            patient_profile=self.alice,
            community_id=self.group.pk,
            body="See you there.",
        )
        services.remove_author(patient_profile=self.owner, post_id=post.pk)
        self.assertFalse(ActivitySignup.objects.exists())

    def test_leaving_takes_you_off(self):
        activity = self.create()
        self.sign_up(self.alice, activity)
        services.leave_community(patient_profile=self.alice, community_id=self.group.pk)
        self.assertFalse(ActivitySignup.objects.exists())

    def test_deactivating_the_organiser_cancels(self):
        activity = self.create()
        self.sign_up(self.alice, activity)
        deactivate_account(admin=make_admin(), user_id=self.owner.user_id)
        activity.refresh_from_db()
        self.assertEqual(activity.status, ActivityStatus.CANCELLED)

    def test_deactivating_a_member_takes_them_off(self):
        activity = self.create()
        self.sign_up(self.alice, activity)
        deactivate_account(admin=make_admin(), user_id=self.alice.user_id)
        self.assertFalse(ActivitySignup.objects.exists())

    def test_listing_upcoming_and_past(self):
        soon = self.create()
        old = self.create(title="Last week's coffee")
        Activity.objects.filter(pk=old.pk).update(
            starts_at=timezone.now() - timedelta(days=7)
        )
        upcoming = selectors.community_activities(self.alice, self.group.pk)
        past = selectors.community_activities(self.alice, self.group.pk, past=True)
        self.assertEqual([a.pk for a in upcoming], [soon.pk])
        self.assertEqual([a.pk for a in past], [old.pk])
        with self.assertRaises(Forbidden):
            selectors.community_activities(f.member(), self.group.pk)
