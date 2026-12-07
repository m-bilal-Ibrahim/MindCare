"""Service-layer tests for engagement and rewards (6.13; docs/decisions.md,
2026-12-07). Points come only from real events, once each, and never reach a
psychologist."""

from datetime import date, timedelta
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from apps.appointments import services as booking
from apps.appointments.models import Session, SessionStatus
from apps.appointments.tests.test_services import in_care, open_bookings
from apps.audit.models import AccessLog, AuditResource
from apps.journals import services as journals
from apps.journals.selectors import patient_today
from apps.notifications.models import Notification, NotificationType
from apps.recommendations import services as plans
from apps.relationships.selectors import patient_current
from apps.rewards import selectors, services
from apps.rewards.catalogue import (
    DAILY_CAP,
    POINTS,
    Badge,
    PointEvent,
    level_for,
)
from apps.rewards.models import BadgeAward, PatientProgress, PointEntry, RewardVoucher
from apps.wellness.models import WellnessItem
from core.exceptions import DomainValidationError
from core.testing import make_admin, make_patient, make_psychologist


def days(*offsets, today=date(2026, 12, 20)):
    return {today - timedelta(days=n) for n in offsets}


class StreakTests(TestCase):
    today = date(2026, 12, 20)

    def streak(self, *offsets):
        return selectors.streak(days(*offsets), self.today)

    def test_nothing_is_zero(self):
        self.assertEqual(self.streak(), 0)

    def test_today_counts(self):
        self.assertEqual(self.streak(0, 1, 2), 3)

    def test_today_not_done_yet_keeps_yesterdays_streak(self):
        self.assertEqual(self.streak(1, 2, 3), 3)

    def test_one_rest_day_is_forgiven_and_not_counted(self):
        self.assertEqual(self.streak(0, 1, 3, 4), 4)

    def test_second_rest_day_within_a_week_breaks_it(self):
        self.assertEqual(self.streak(0, 2, 4, 5), 2)

    def test_a_rest_day_every_week_is_fine(self):
        self.assertEqual(self.streak(0, 1, 2, 4, 5, 6, 7, 8, 9, 11), 10)

    def test_two_missed_days_in_a_row_break_it(self):
        self.assertEqual(self.streak(0, 1, 4, 5), 2)

    def test_longest_streak(self):
        found = days(0, 1, 2, 10, 11, 12, 13, 14)
        self.assertEqual(selectors.longest_streak(found), 5)


class LevelTests(TestCase):
    def test_thresholds(self):
        self.assertEqual(level_for(0), 1)
        self.assertEqual(level_for(49), 1)
        self.assertEqual(level_for(50), 2)
        self.assertEqual(level_for(3200), 10)
        self.assertEqual(level_for(99999), 10)


class RewardsCase(TestCase):
    def setUp(self):
        cache.clear()
        self.patient = make_patient()
        self.other = make_patient()
        self.today = patient_today(self.patient)

    def notifications(self, type_):
        with self.captureOnCommitCallbacks(execute=True):
            pass
        return Notification.objects.filter(
            recipient=self.patient.user, type=type_
        ).count()

    def total(self, patient=None):
        progress = PatientProgress.objects.get(patient=patient or self.patient)
        return progress.total_xp

    def earn(self, event, **kwargs):
        with self.captureOnCommitCallbacks(execute=True):
            return services.award(
                patient_profile=kwargs.pop("patient", self.patient),
                event=event,
                **kwargs,
            )


class AwardTests(RewardsCase):
    def test_check_in_earns_points_once(self):
        journals.create_check_in(patient_profile=self.patient, mood=4)
        self.assertEqual(self.total(), POINTS[PointEvent.CHECK_IN])
        with self.assertRaises(DomainValidationError):
            journals.create_check_in(patient_profile=self.patient, mood=5)
        self.assertEqual(self.total(), POINTS[PointEvent.CHECK_IN])

    def test_deleting_and_redoing_a_check_in_does_not_pay_twice(self):
        check_in = journals.create_check_in(patient_profile=self.patient, mood=4)
        journals.delete_check_in(patient_profile=self.patient, check_in_id=check_in.pk)
        journals.create_check_in(patient_profile=self.patient, mood=3)
        self.assertEqual(self.total(), POINTS[PointEvent.CHECK_IN])
        self.assertEqual(PointEntry.objects.count(), 1)

    def test_journal_entry_earns_once_a_day(self):
        journals.create_entry(patient_profile=self.patient, body="A calm day today.")
        journals.create_entry(patient_profile=self.patient, body="Another note.")
        self.assertEqual(self.total(), POINTS[PointEvent.JOURNAL])

    def test_the_ledger_never_holds_what_the_patient_wrote(self):
        journals.create_check_in(
            patient_profile=self.patient, mood=2, note="Private feelings here."
        )
        journals.create_entry(patient_profile=self.patient, body="Private body text.")
        for entry in PointEntry.objects.all():
            self.assertEqual(entry.reason, "")

    def test_same_event_same_source_same_day_pays_once(self):
        self.assertIsNotNone(self.earn(PointEvent.TASK, source_id=7))
        self.assertIsNone(self.earn(PointEvent.TASK, source_id=7))
        self.assertEqual(self.total(), POINTS[PointEvent.TASK])

    def test_other_day_or_other_task_pays_again(self):
        self.earn(PointEvent.TASK, source_id=7)
        self.earn(PointEvent.TASK, source_id=8)
        self.earn(
            PointEvent.TASK, source_id=7, local_date=self.today - timedelta(days=1)
        )
        self.assertEqual(self.total(), 3 * POINTS[PointEvent.TASK])

    def test_tasks_and_practices_share_a_daily_cap(self):
        for source in range(1, 20):
            self.earn(PointEvent.TASK, source_id=source)
        self.assertEqual(self.total(), DAILY_CAP)
        self.assertIsNone(self.earn(PointEvent.WELLNESS, source_id=99))
        # check-ins and sessions are outside the cap
        self.earn(PointEvent.CHECK_IN)
        self.assertEqual(self.total(), DAILY_CAP + POINTS[PointEvent.CHECK_IN])

    def test_cap_pays_the_remainder(self):
        for source in range(1, 8):
            self.earn(PointEvent.TASK, source_id=source)  # 35
        entry = self.earn(PointEvent.TASK, source_id=50)
        self.assertEqual(entry.points, 5)
        self.assertEqual(self.total(), DAILY_CAP)

    def test_correction_is_not_an_earning_event(self):
        with self.assertRaises(ValueError):
            services.award(patient_profile=self.patient, event=PointEvent.CORRECTION)

    def test_switched_off_earns_nothing_and_back_on_continues(self):
        services.set_enabled(patient_profile=self.patient, enabled=False)
        self.assertIsNone(self.earn(PointEvent.CHECK_IN))
        self.assertEqual(PointEntry.objects.count(), 0)
        self.assertEqual(selectors.summary(self.patient), {"enabled": False})
        services.set_enabled(patient_profile=self.patient, enabled=True)
        self.assertIsNotNone(self.earn(PointEvent.CHECK_IN))

    def test_points_already_earned_are_kept_when_switched_off(self):
        self.earn(PointEvent.CHECK_IN)
        services.set_enabled(patient_profile=self.patient, enabled=False)
        services.set_enabled(patient_profile=self.patient, enabled=True)
        self.assertEqual(self.total(), 10)

    def test_a_rewards_failure_never_blocks_the_check_in(self):
        with mock.patch.object(services, "award", side_effect=RuntimeError("boom")):
            check_in = journals.create_check_in(patient_profile=self.patient, mood=4)
        self.assertIsNotNone(check_in.pk)
        self.assertEqual(PointEntry.objects.count(), 0)

    def test_each_patient_has_their_own_points(self):
        self.earn(PointEvent.CHECK_IN)
        self.assertFalse(PointEntry.objects.filter(patient=self.other).exists())


class LevelAndBadgeTests(RewardsCase):
    def test_first_check_in_badge_and_notification(self):
        self.earn(PointEvent.CHECK_IN)
        self.assertTrue(
            BadgeAward.objects.filter(
                patient=self.patient, code=Badge.FIRST_CHECK_IN
            ).exists()
        )
        self.assertEqual(self.notifications(NotificationType.BADGE_EARNED), 1)

    def test_a_badge_is_awarded_once(self):
        self.earn(PointEvent.CHECK_IN)
        self.earn(PointEvent.CHECK_IN, local_date=self.today - timedelta(days=1))
        self.assertEqual(
            BadgeAward.objects.filter(code=Badge.FIRST_CHECK_IN).count(), 1
        )

    def test_level_up_notifies_and_never_goes_down(self):
        for offset in range(5):
            self.earn(
                PointEvent.CHECK_IN, local_date=self.today - timedelta(days=offset)
            )
        progress = PatientProgress.objects.get(patient=self.patient)
        self.assertEqual(progress.total_xp, 50)
        self.assertEqual(progress.level, 2)
        self.assertEqual(self.notifications(NotificationType.LEVEL_UP), 1)
        admin = make_admin()
        services.add_correction(
            admin=admin,
            patient_profile=self.patient,
            points=-40,
            reason="Paid by mistake.",
        )
        progress.refresh_from_db()
        self.assertEqual(progress.total_xp, 10)
        self.assertEqual(progress.level, 2)

    def test_streak_badges(self):
        for offset in range(7):
            self.earn(
                PointEvent.CHECK_IN, local_date=self.today - timedelta(days=offset)
            )
        codes = set(BadgeAward.objects.values_list("code", flat=True))
        self.assertTrue({Badge.STREAK_3, Badge.STREAK_7} <= codes)
        self.assertNotIn(Badge.STREAK_30, codes)
        self.assertEqual(selectors.summary(self.patient)["current_streak"], 7)

    def test_level_3_unlocks_one_voucher_once(self):
        admin = make_admin()
        services.add_correction(
            admin=admin,
            patient_profile=self.patient,
            points=150,
            reason="Seeding the test.",
        )
        vouchers = list(RewardVoucher.objects.filter(patient=self.patient))
        self.assertEqual([(v.level, v.percent) for v in vouchers], [(3, 5)])
        self.assertTrue(
            BadgeAward.objects.filter(patient=self.patient, code=Badge.LEVEL_3).exists()
        )
        self.earn(PointEvent.CHECK_IN)
        self.assertEqual(RewardVoucher.objects.filter(patient=self.patient).count(), 1)

    def test_jumping_levels_grants_every_voucher_passed(self):
        admin = make_admin()
        services.add_correction(
            admin=admin,
            patient_profile=self.patient,
            points=900,
            reason="Seeding the test.",
        )
        percents = list(
            RewardVoucher.objects.filter(patient=self.patient).values_list(
                "percent", flat=True
            )
        )
        self.assertEqual(percents, [5, 10])  # levels 3 and 5 (level 6 reached)

    def test_summary_shape(self):
        self.earn(PointEvent.CHECK_IN)
        data = selectors.summary(self.patient)
        self.assertEqual(data["level"], 1)
        self.assertEqual(data["xp"], 10)
        self.assertEqual(data["xp_to_next"], 40)
        self.assertEqual(data["points_today"], 10)
        self.assertTrue(data["active_today"])
        self.assertEqual(data["badges_earned"], 1)

    def test_rebuild_matches_the_ledger_and_is_quiet(self):
        for offset in range(5):
            PointEntry.objects.create(
                patient=self.patient,
                event=PointEvent.CHECK_IN,
                local_date=self.today - timedelta(days=offset),
                points=10,
            )
        services.rebuild_progress(patient_profile=self.patient)
        progress = PatientProgress.objects.get(patient=self.patient)
        self.assertEqual((progress.total_xp, progress.level), (50, 2))
        self.assertEqual(progress.longest_streak, 5)
        self.assertEqual(self.notifications(NotificationType.LEVEL_UP), 0)


class CorrectionTests(RewardsCase):
    def test_correction_is_audited_and_visible(self):
        admin = make_admin()
        entry = services.add_correction(
            admin=admin,
            patient_profile=self.patient,
            points=25,
            reason="Missed award for a session.",
        )
        self.assertEqual(entry.event, PointEvent.CORRECTION)
        self.assertEqual(self.total(), 25)
        log = AccessLog.objects.get(resource_type=AuditResource.REWARD_CORRECTION)
        self.assertEqual(log.actor_id, admin.pk)
        self.assertEqual(log.resource_id, str(entry.pk))

    def test_zero_and_huge_corrections_are_refused(self):
        admin = make_admin()
        for points in (0, 5000, -5000):
            with self.assertRaises(DomainValidationError):
                services.add_correction(
                    admin=admin,
                    patient_profile=self.patient,
                    points=points,
                    reason="Should not be allowed.",
                )

    def test_reason_follows_the_free_text_rule(self):
        admin = make_admin()
        for reason in ("", "short", "<script>alert(1)</script> bad", "x" * 300):
            with self.assertRaises(DomainValidationError):
                services.add_correction(
                    admin=admin,
                    patient_profile=self.patient,
                    points=5,
                    reason=reason,
                )

    def test_correction_does_not_count_as_an_active_day(self):
        admin = make_admin()
        services.add_correction(
            admin=admin,
            patient_profile=self.patient,
            points=5,
            reason="A valid reason here.",
        )
        self.assertEqual(selectors.current_streak(self.patient), 0)


def make_item(kind="practice", published=True):
    return WellnessItem.objects.create(
        kind=kind,
        category="mindfulness",
        title="Box breathing",
        summary="A short breathing practice.",
        body="An article body written for the tests, long enough."
        if kind == "article"
        else "",
        steps=["Breathe in slowly"] if kind != "article" else [],
        duration_minutes=5,
        is_published=published,
    )


class WellnessTests(RewardsCase):
    def test_practice_done_pays_once_a_day(self):
        item = make_item()
        first = services.wellness_done(patient_profile=self.patient, item_id=item.pk)
        again = services.wellness_done(patient_profile=self.patient, item_id=item.pk)
        self.assertEqual((first, again), (5, 0))
        self.assertTrue(BadgeAward.objects.filter(code=Badge.FIRST_WELLNESS).exists())

    def test_articles_and_hidden_items_are_not_found(self):
        for item in (make_item("article"), make_item(published=False)):
            with self.assertRaises(services.NotFound):
                services.wellness_done(patient_profile=self.patient, item_id=item.pk)
        with self.assertRaises(services.NotFound):
            services.wellness_done(patient_profile=self.patient, item_id=99999)

    def test_switched_off_pays_nothing(self):
        services.set_enabled(patient_profile=self.patient, enabled=False)
        item = make_item()
        self.assertEqual(
            services.wellness_done(patient_profile=self.patient, item_id=item.pk), 0
        )


class CarePlanTests(TestCase):
    def setUp(self):
        cache.clear()
        self.psych = make_psychologist()
        open_bookings(self.psych)
        self.patient = in_care(self.psych)
        rel = patient_current(patient_user=self.patient.user)
        goal = plans.create_goal(
            psychologist_user=self.psych.user,
            relationship_id=rel.pk,
            title="Build a habit",
            description="A small habit for the test.",
            category="exercise",
        )
        self.task = plans.create_task(
            psychologist_user=self.psych.user,
            relationship_id=rel.pk,
            goal_id=goal.pk,
            title="Short walk",
            instructions="Walk for ten minutes.",
            frequency="daily",
        )
        self.plan_id = goal.plan_id

    def log(self, **kwargs):
        return plans.log_completion(
            patient_profile=self.patient,
            plan_id=self.plan_id,
            task_id=self.task.pk,
            **kwargs,
        )

    def xp(self):
        progress = PatientProgress.objects.filter(patient=self.patient).first()
        return progress.total_xp if progress else 0

    def test_today_earns_once(self):
        self.log()
        self.assertEqual(self.xp(), POINTS[PointEvent.TASK])

    def test_yesterday_does_not_earn(self):
        from apps.recommendations.models import CarePlanTask

        CarePlanTask.objects.filter(pk=self.task.pk).update(
            created_at=timezone.now() - timedelta(days=5)
        )
        yesterday = patient_today(self.patient) - timedelta(days=1)
        self.log(local_date=yesterday)
        self.assertEqual(self.xp(), 0)

    def test_undo_and_log_again_cannot_farm(self):
        completion = self.log()
        plans.undo_completion(
            patient_profile=self.patient,
            plan_id=self.plan_id,
            task_id=self.task.pk,
            completion_id=completion.pk,
        )
        self.log()
        self.assertEqual(self.xp(), POINTS[PointEvent.TASK])
        self.assertEqual(PointEntry.objects.count(), 1)


class SessionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.psych = make_psychologist()
        open_bookings(self.psych)
        self.patient = in_care(self.psych)

    def finished(self):
        slot = booking_free(self.psych)[-1]
        session = booking.book_session(patient_user=self.patient.user, starts_at=slot)
        booking.confirm_session(psychologist_profile=self.psych, session_id=session.pk)
        past = timezone.now() - timedelta(hours=3)
        Session.objects.filter(pk=session.pk).update(
            starts_at=past, ends_at=past + timedelta(minutes=50)
        )
        return session

    def xp(self):
        progress = PatientProgress.objects.filter(patient=self.patient).first()
        return progress.total_xp if progress else 0

    def test_completed_session_earns_and_no_show_does_not(self):
        done = self.finished()
        booking.mark_outcome(
            psychologist_profile=self.psych,
            session_id=done.pk,
            outcome=SessionStatus.COMPLETED,
        )
        self.assertEqual(self.xp(), POINTS[PointEvent.SESSION])
        self.assertTrue(BadgeAward.objects.filter(code=Badge.FIRST_SESSION).exists())

    def test_no_show_earns_nothing(self):
        missed = self.finished()
        booking.mark_outcome(
            psychologist_profile=self.psych,
            session_id=missed.pk,
            outcome=SessionStatus.NO_SHOW,
        )
        self.assertEqual(self.xp(), 0)


def booking_free(psych):
    from apps.appointments.selectors import free_slots

    return free_slots(psych)
