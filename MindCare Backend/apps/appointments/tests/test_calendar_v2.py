"""Calendar v2: slot statuses, patterns, time off and the long calendar range
(docs/decisions.md, 2026-12-29)."""

from datetime import time, timedelta
from zoneinfo import ZoneInfo

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.appointments import selectors, services
from apps.appointments.models import BlockedSlot, DayOff, Leave, SessionStatus
from apps.appointments.tests.test_services import BASE, PSY, BookingTestCase
from core.exceptions import DomainValidationError
from core.testing import make_psychologist

CALENDAR = PSY + "calendar/"


def span(start, end, status, session_id=None):
    return {
        "start_time": start,
        "end_time": end,
        "status": status,
        "session_id": session_id,
    }


class CalendarV2Tests(BookingTestCase):
    def setUp(self):
        super().setUp()
        self.tz = ZoneInfo(self.psych.timezone or "Asia/Karachi")
        self.day = self.slots[20].astimezone(self.tz).date()

    def times(self, day=None):
        return [
            f"{s.astimezone(self.tz):%H:%M}"
            for s in selectors.free_slots(self.psych)
            if s.astimezone(self.tz).date() == (day or self.day)
        ]

    def slot(self, hour, day=None):
        return next(
            s
            for s in self.slots
            if s.astimezone(self.tz).date() == (day or self.day)
            and s.astimezone(self.tz).hour == hour
        )

    def get_day(self, day=None):
        day = day or self.day
        r = self.client.get(CALENDAR, {"from": day, "to": day})
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()["days"][0]

    def paint(self, start, end, status, day=None):
        return self.client.put(
            CALENDAR + "slots/",
            {
                "date": day or self.day,
                "start_time": start,
                "end_time": end,
                "status": status,
            },
            format="json",
        )

    def pattern(self, slots, weeks=1, start=None):
        return self.client.post(
            CALENDAR + "pattern/",
            {"start_date": start or self.day, "weeks": weeks, "slots": slots},
            format="json",
        )

    def leave(self, first, last, label="vacation"):
        return self.client.post(
            CALENDAR + "leave/",
            {"start_date": first, "end_date": last, "label": label},
            format="json",
        )

    def test_statuses_per_slot_without_moving_other_slot_times(self):
        self.as_psych()
        self.assertEqual(self.paint("10:00", "11:00", "closed").status_code, 204)
        self.assertEqual(self.paint("13:00", "14:00", "break").status_code, 204)
        self.assertEqual(
            self.times(), ["09:00", "11:00", "12:00", "14:00", "15:00", "16:00"]
        )
        self.assertEqual(
            self.get_day()["intervals"],
            [
                span("09:00", "10:00", "open"),
                span("10:00", "11:00", "closed"),
                span("11:00", "13:00", "open"),
                span("13:00", "14:00", "break"),
                span("14:00", "17:00", "open"),
            ],
        )
        # Reopening the middle of a block keeps its ends.
        self.paint("13:00", "14:00", "closed")
        self.assertEqual(self.paint("13:15", "13:45", "open").status_code, 204)
        self.assertEqual(
            [
                (i["start_time"], i["end_time"])
                for i in self.get_day()["intervals"]
                if i["status"] == "closed"
            ],
            [("10:00", "11:00"), ("13:00", "13:15"), ("13:45", "14:00")],
        )

    def test_open_outside_working_hours_and_on_a_closed_date(self):
        self.as_psych()
        self.assertEqual(self.paint("19:00", "20:00", "open").status_code, 204)
        self.assertIn("19:00", self.times())
        self.assertEqual(self.get_day()["source"], "override")

        services.set_date_override(
            psychologist_profile=self.psych, date=self.day, closed=True
        )
        self.paint("10:00", "11:00", "open")
        self.assertEqual(self.times(), ["10:00"])
        self.assertFalse(DayOff.objects.exists())

    def test_paint_refuses_bad_input_and_booked_time(self):
        slot = self.slot(10)
        session_id = self.book(slot).json()["id"]
        self.as_psych()
        for args in (
            ("10:00", "11:00", "booked"),
            ("10:05", "11:00", "closed"),
            ("11:00", "10:00", "closed"),
        ):
            self.assertEqual(self.paint(*args).status_code, 400, args)
        past = timezone.now().date() - timedelta(days=2)
        self.assertEqual(self.paint("10:00", "11:00", "closed", past).status_code, 400)
        for status in ("closed", "break"):
            r = self.paint("10:30", "11:00", status)
            self.assertEqual(
                r.json(), {"status": [services.PAINT_BUSY.format(date=self.day)]}
            )
        self.assertFalse(BlockedSlot.objects.exists())
        booked = [i for i in self.get_day()["intervals"] if i["status"] == "booked"]
        self.assertEqual(booked, [span("10:00", "10:50", "booked", session_id)])

    def test_pattern_applies_to_n_weeks_and_replaces_the_day(self):
        self.as_psych()
        weekday = self.day.weekday()
        rows = [
            {"weekday": weekday, "start_time": a, "end_time": b, "status": s}
            for a, b, s in (
                ("10:00", "14:00", "open"),
                ("14:00", "15:00", "break"),
                ("15:00", "16:00", "open"),
            )
        ]
        r = self.pattern(rows, weeks=3)
        self.assertEqual(r.status_code, 200, r.content)
        dates = [self.day + timedelta(weeks=n) for n in range(3)]
        self.assertEqual(r.json()["dates"], [d.isoformat() for d in dates])
        for date in dates:
            self.assertEqual(
                self.get_day(date)["intervals"],
                [
                    span("10:00", "14:00", "open"),
                    span("14:00", "15:00", "break"),
                    span("15:00", "16:00", "open"),
                ],
            )
        other = self.day + timedelta(days=1)
        self.assertEqual(self.get_day(other)["source"], "weekly")

        closed = [{**rows[0], "status": "closed"}]
        self.assertEqual(self.pattern(closed).status_code, 200)
        self.assertEqual(self.get_day()["source"], "day_off")

    def test_pattern_is_all_or_nothing_around_sessions_and_validated(self):
        later = self.day + timedelta(weeks=1)
        self.make_session(starts_at=self.slot(10, later))
        self.as_psych()
        row = {
            "weekday": self.day.weekday(),
            "start_time": "12:00",
            "end_time": "15:00",
            "status": "open",
        }
        r = self.pattern([row], weeks=2)
        self.assertEqual(r.json(), {"slots": [services.PAINT_BUSY.format(date=later)]})
        self.assertEqual(self.get_day()["source"], "weekly")  # nothing changed
        overlap = [row, {**row, "start_time": "14:00", "end_time": "16:00"}]
        for slots, weeks in ((overlap, 1), ([], 1), ([row], 0), ([row], 27)):
            self.assertEqual(self.pattern(slots, weeks).status_code, 400)

    def test_time_off_closes_every_slot_and_refuses_requests(self):
        slot = self.slot(10)
        last = self.day + timedelta(days=2)
        self.as_psych()
        r = self.leave(self.day, last, "sick")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(self.times(), [])
        self.assertEqual(self.times(last), [])
        day = self.get_day()
        self.assertEqual(day["leave"]["label"], "sick")
        self.assertEqual(day["open"], [])
        self.assertEqual(day["intervals"], [span("09:00", "17:00", "closed")])
        overlap = self.leave(last, last + timedelta(days=1))
        self.assertEqual(overlap.json(), {"start_date": [services.LEAVE_OVERLAP]})
        self.assertEqual(self.book(slot).json(), {"starts_at": [services.AWAY]})
        self.as_patient()
        self.assertNotIn("sick", self.client.get(BASE + "slots/").content.decode())

        url = CALENDAR + f"leave/{r.json()['id']}/"
        self.as_psych(make_psychologist())
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.get(CALENDAR + "leave/").json(), [])
        self.as_psych()
        self.assertEqual(len(self.client.get(CALENDAR + "leave/").json()), 1)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.book(slot).status_code, 201)

    def test_time_off_validation_and_existing_sessions(self):
        self.make_session(starts_at=self.slot(10), status=SessionStatus.REQUESTED)
        today = timezone.now().astimezone(self.tz).date()
        self.as_psych()
        for first, last, label in (
            (today - timedelta(days=1), today, "leave"),
            (self.day, self.day - timedelta(days=1), "leave"),
            (today, today + timedelta(days=400), "leave"),
            (self.day, self.day, "holiday"),
        ):
            self.assertEqual(self.leave(first, last, label).status_code, 400, label)
        r = self.leave(self.day, self.day)
        self.assertEqual(r.json(), {"start_date": [services.LEAVE_BUSY]})
        self.assertFalse(Leave.objects.exists())

    def test_weekly_hours_are_the_calendar_hours(self):
        services.replace_working_windows(
            psychologist_profile=self.psych,
            windows=[
                {"weekday": d, "start_time": time(8), "end_time": time(12)}
                for d in range(7)
            ],
        )
        self.as_psych()
        self.assertEqual(self.get_day()["intervals"], [span("08:00", "12:00", "open")])

    def test_long_range_with_a_fixed_number_of_queries(self):
        today = timezone.now().astimezone(self.tz).date()
        first, last = selectors.calendar_bounds(self.psych)
        self.make_session(starts_at=self.slot(10))
        self.make_session(starts_at=self.slot(11))
        self.as_psych()
        with CaptureQueriesContext(connection) as captured:
            r = self.client.get(CALENDAR, {"from": first, "to": last})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(len(r.json()["days"]), (last - first).days + 1)
        self.assertLessEqual(len(captured), 12)
        self.assertLess(first, today - timedelta(days=390))
        for query in (
            {"from": first - timedelta(days=1), "to": today},
            {"from": today, "to": last + timedelta(days=1)},
        ):
            self.assertEqual(self.client.get(CALENDAR, query).status_code, 400)

    def test_approved_psychologists_only(self):
        self.as_patient()
        for response in (
            self.paint("10:00", "11:00", "closed"),
            self.pattern([]),
            self.leave(self.day, self.day),
            self.client.get(CALENDAR + "leave/"),
        ):
            self.assertEqual(response.status_code, 403)

    def test_service_refuses_off_quarter_times(self):
        with self.assertRaises(DomainValidationError):
            services.set_slot_status(
                psychologist_profile=self.psych,
                date=self.day,
                start_time=time(10, 1),
                end_time=time(11),
                status="closed",
            )

    def test_a_break_refuses_booking_until_reopened(self):
        self.as_psych()
        self.paint("10:00", "11:00", "break")
        self.assertEqual(self.book(self.slot(10)).status_code, 400)
        self.as_psych()
        self.paint("10:00", "11:00", "open")
        self.assertEqual(self.book(self.slot(10)).status_code, 201)
