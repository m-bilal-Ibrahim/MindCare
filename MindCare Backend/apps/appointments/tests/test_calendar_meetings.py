"""Calendar overrides and blocks, meeting providers and the join flow
(docs/decisions.md, 2026-12-28)."""

from datetime import UTC, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

from django.db import connection
from django.test import override_settings
from django.utils import timezone

from apps.appointments import selectors, services
from apps.appointments.models import BookingSettings, Session, SessionStatus
from apps.appointments.tests.test_services import LINK, PSY, BookingTestCase, iso
from apps.notifications.models import Notification, NotificationType
from apps.notifications.services import send_reminders
from core.testing import make_psychologist
from integrations.zoom_client import client as zoom

CALENDAR = PSY + "calendar/"
ZOOM_ON = {
    "ZOOM_ACCOUNT_ID": "acc",
    "ZOOM_CLIENT_ID": "id",
    "ZOOM_CLIENT_SECRET": "secret",
}


class CalendarTests(BookingTestCase):
    def setUp(self):
        super().setUp()
        self.tz = ZoneInfo(self.psych.timezone or "Asia/Karachi")
        self.day = self.slots[20].astimezone(self.tz).date()

    def day_slots(self):
        return [
            s
            for s in selectors.free_slots(self.psych)
            if s.astimezone(self.tz).date() == self.day
        ]

    def get_day(self):
        r = self.client.get(CALENDAR, {"from": self.day, "to": self.day})
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()["days"][0]

    def put(self, body, date=None):
        return self.client.put(
            CALENDAR + f"overrides/{date or self.day}/", body, format="json"
        )

    def test_override_opens_closes_and_resets_a_date(self):
        weekly = self.day_slots()
        self.as_psych()
        interval = {"start_time": "20:00", "end_time": "22:00"}
        self.assertEqual(self.put({"intervals": [interval]}).status_code, 204)
        hours = [s.astimezone(self.tz).hour for s in self.day_slots()]
        self.assertEqual(hours, [20, 21])
        day = self.get_day()
        self.assertEqual((day["source"], day["open"]), ("override", [interval]))

        self.assertEqual(self.put({"closed": True}).status_code, 204)
        self.assertEqual(self.day_slots(), [])
        self.assertEqual(self.get_day()["source"], "day_off")

        url = CALENDAR + f"overrides/{self.day}/"
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.day_slots(), weekly)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_override_validation(self):
        self.as_psych()
        for body in (
            {},
            {
                "closed": True,
                "intervals": [{"start_time": "9:00", "end_time": "12:00"}],
            },
            {"intervals": [{"start_time": "12:00", "end_time": "09:00"}]},
            {"intervals": [{"start_time": "09:05", "end_time": "12:00"}]},
            {"intervals": [{"start_time": "09:00", "end_time": "09:30"}]},
            {"closed": True, "note": "x"},
        ):
            self.assertEqual(self.put(body).status_code, 400, body)
        past = timezone.now().date() - timedelta(days=3)
        self.assertEqual(self.put({"closed": True}, past).status_code, 400)
        self.assertEqual(self.put({"closed": True}, "nonsense").status_code, 404)

    def test_block_and_unblock_a_slot(self):
        slot = self.day_slots()[1]
        self.as_psych()
        r = self.client.post(CALENDAR + "blocks/", {"starts_at": iso(slot)})
        self.assertEqual(r.status_code, 201, r.content)
        self.assertNotIn(slot, self.day_slots())
        self.assertEqual(len(self.get_day()["blocked"]), 1)
        r2 = self.client.post(CALENDAR + "blocks/", {"starts_at": iso(slot)})
        self.assertEqual(r2.json(), {"starts_at": [services.BLOCK_EXISTS]})
        self.assertEqual(self.book(slot).status_code, 400)

        self.as_psych(make_psychologist())
        url = CALENDAR + f"blocks/{r.json()['id']}/"
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.as_psych()
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertIn(slot, self.day_slots())

    def test_block_refuses_a_booked_time_and_bad_values(self):
        slot = self.day_slots()[0]
        self.assertEqual(self.book(slot).status_code, 201)
        self.as_psych()
        r = self.client.post(CALENDAR + "blocks/", {"starts_at": iso(slot)})
        self.assertEqual(r.json(), {"starts_at": [services.BLOCK_BUSY]})
        for body in (
            {"starts_at": iso(timezone.now() - timedelta(hours=1))},
            {"starts_at": iso(slot), "ends_at": iso(slot + timedelta(minutes=5))},
        ):
            r = self.client.post(CALENDAR + "blocks/", body)
            self.assertEqual(r.status_code, 400, body)

    def test_calendar_shows_only_own_sessions_with_the_patient_name(self):
        self.book(self.day_slots()[0])
        self.as_psych()
        session = self.get_day()["sessions"][0]
        self.assertEqual(session["status"], "requested")
        self.assertEqual(
            session["patient"],
            {"display_name": self.patient.user.full_name, "is_real_name": True},
        )
        self.as_psych(make_psychologist())
        self.assertEqual(self.get_day()["sessions"], [])
        self.as_patient()
        r = self.client.get(CALENDAR, {"from": self.day, "to": self.day})
        self.assertEqual(r.status_code, 403)

    def test_calendar_query_validation(self):
        self.as_psych()
        for query in (
            {},
            {"from": self.day},
            {"from": self.day, "to": self.day - timedelta(days=1)},
            {"from": self.day, "to": self.day + timedelta(days=200)},
            {"from": self.day - timedelta(days=420), "to": self.day},
        ):
            self.assertEqual(self.client.get(CALENDAR, query).status_code, 400, query)


class MeetingTests(BookingTestCase):
    def confirm(self, **body):
        session_id = self.book(self.slots[0]).json()["id"]
        self.as_psych()
        r = self.client.post(
            PSY + f"sessions/{session_id}/confirm/", body, format="json"
        )
        return session_id, r

    def patient_row(self):
        self.as_patient()
        return self.client.get("/api/v1/appointments/sessions/").json()["results"][0]

    def test_jitsi_link_is_random_shared_and_encrypted(self):
        session_id, r = self.confirm(provider="jitsi")
        self.assertEqual(r.status_code, 200, r.content)
        link = r.json()["video_link"]
        self.assertRegex(link, r"^https://meet\.jit\.si/MindCare-[\w-]{32}$")
        row = self.patient_row()
        self.assertEqual((row["video_link"], row["meeting_provider"]), (link, "jitsi"))
        self.assertEqual(
            row["joinable_from"],
            iso(self.slots[0] - timedelta(minutes=10)).replace("+00:00", "Z"),
        )
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT meeting_link FROM appointments_session WHERE id = %s",
                [session_id],
            )
            self.assertNotIn("jit.si", cursor.fetchone()[0])

    def test_unconfirmed_and_cancelled_show_no_link(self):
        session_id = self.book(self.slots[0]).json()["id"]
        row = self.patient_row()
        self.assertEqual((row["video_link"], row["joinable_from"]), (None, None))
        services.confirm_session(psychologist_profile=self.psych, session_id=session_id)
        services.patient_cancel_session(
            patient_user=self.patient.user, session_id=session_id
        )
        self.assertIsNone(self.patient_row()["video_link"])
        self.assertEqual(Session.objects.get(pk=session_id).meeting_link, "")

    def test_provider_without_a_link_is_refused(self):
        for provider in ("google_meet", "teams"):
            Session.objects.all().delete()
            _, r = self.confirm(provider=provider)
            self.assertIn("provider", r.json())
        Session.objects.all().delete()
        _, r = self.confirm(provider="skype")
        self.assertEqual(r.status_code, 400)

    def test_saved_links_validated_and_used(self):
        self.as_psych()
        url = PSY + "settings/"
        for bad in (
            {"google_meet_link": "https://zoom.us/j/1"},
            {"teams_link": "http://teams.microsoft.com/l/x"},
            {"zoom_link": "https://evil.example.com/j/1"},
            {"default_provider": "skype"},
        ):
            self.assertEqual(self.client.patch(url, bad).status_code, 400, bad)
        teams = "https://teams.live.com/meet/" + "9" * 300
        r = self.client.patch(url, {"teams_link": teams, "default_provider": "teams"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["video_link"], teams)
        _, r = self.confirm()
        self.assertEqual(r.json()["video_link"], teams)

    def test_new_psychologist_is_bookable_without_any_link(self):
        services.update_booking_settings(
            psychologist_profile=self.psych,
            default_provider="jitsi",
            zoom_link="",
        )
        self.assertEqual(BookingSettings.objects.get().zoom_link, "")
        self.assertTrue(selectors.free_slots(self.psych))

    @override_settings(**ZOOM_ON)
    def test_zoom_created_through_the_api(self):
        with mock.patch.object(
            zoom, "create_meeting", return_value="https://zoom.us/j/999"
        ) as create:
            _, r = self.confirm(provider="zoom")
        self.assertEqual(r.json()["video_link"], "https://zoom.us/j/999")
        self.assertEqual(create.call_args.kwargs["duration_minutes"], 50)

    @override_settings(**ZOOM_ON)
    def test_zoom_failure_falls_back_to_the_saved_link(self):
        with mock.patch.object(
            zoom, "create_meeting", side_effect=zoom.ZoomError("token")
        ):
            _, r = self.confirm(provider="zoom")
        self.assertEqual(r.json()["video_link"], LINK)

    def test_patient_accepting_never_fails_on_a_missing_link(self):
        session_id = self.book(self.slots[0]).json()["id"]
        services.propose_time(
            psychologist_profile=self.psych,
            session_id=session_id,
            starts_at=self.slots[1],
            provider="zoom",
        )
        services.update_booking_settings(psychologist_profile=self.psych, zoom_link="")
        session = services.accept_proposal(
            patient_user=self.patient.user, session_id=session_id
        )
        self.assertEqual(session.meeting_provider, "jitsi")
        self.assertIn("meet.jit.si", session.meeting_link)

    def test_reminder_about_15_minutes_before_goes_to_both_once(self):
        now = timezone.now().astimezone(UTC)
        session = self.make_session(
            starts_at=now + timedelta(minutes=15), status=SessionStatus.CONFIRMED
        )
        for _ in range(2):
            with self.captureOnCommitCallbacks(execute=True):
                send_reminders(now=now, only=["sessions"])
        rows = Notification.objects.filter(
            type=NotificationType.SESSION_REMINDER, target_id=session.pk
        )
        self.assertEqual(
            sorted(rows.values_list("recipient_id", flat=True)),
            sorted([self.patient.user_id, self.psych.user_id]),
        )
