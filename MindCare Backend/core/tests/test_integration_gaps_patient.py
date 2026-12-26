"""Patient-side fields the App was missing (docs/decisions.md, 2026-12-27)."""

from django.db import connection

from apps.appointments.models import Session
from apps.appointments.tests.test_services import BASE, BookingTestCase
from apps.journals.models import JournalEntry
from apps.recommendations.models import TaskCompletion

JOURNAL = "/api/v1/journals/entries/"


def raw(table, column, pk):
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT {column} FROM {table} WHERE id = %s", [pk])  # noqa: S608
        return cursor.fetchone()[0]


class CancelNoteTests(BookingTestCase):
    def test_the_note_is_encrypted_and_reaches_the_psychologist(self):
        pk = self.book(self.slots[-1]).data["id"]
        note = "I have an exam that day, sorry."
        done = self.client.post(f"{BASE}sessions/{pk}/cancel/", {"note": note})
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(done.data["cancel_note"], note)
        self.assertNotIn("exam", raw(Session._meta.db_table, "cancel_note", pk))
        self.as_psych()
        rows = self.client.get(f"{BASE}psychologist/sessions/?view=past").data
        rows = rows["results"] if isinstance(rows, dict) else rows
        self.assertEqual([r["cancel_note"] for r in rows if r["id"] == pk], [note])

    def test_bad_notes_are_refused_and_nothing_is_cancelled(self):
        pk = self.book(self.slots[-1]).data["id"]
        for body in (
            {"note": "x" * 501},
            {"note": "<script>a</script>"},
            {"why": "no"},
        ):
            response = self.client.post(f"{BASE}sessions/{pk}/cancel/", body)
            self.assertEqual(response.status_code, 400, body)
        self.assertEqual(Session.objects.get(pk=pk).status, "requested")
        self.assertEqual(
            self.client.post(f"{BASE}sessions/{pk}/cancel/").data["cancel_note"], ""
        )


class JournalMoodTests(BookingTestCase):
    def test_mood_is_optional_encrypted_and_editable(self):
        self.as_patient()
        body = {"body": "A calm day at home.", "mood": 4}
        created = self.client.post(JOURNAL, body, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["mood"], 4)
        pk = created.data["id"]
        self.assertNotEqual(raw(JournalEntry._meta.db_table, "mood", pk), "4")
        edited = self.client.patch(f"{JOURNAL}{pk}/", {"mood": None}, format="json")
        self.assertIsNone(edited.data["mood"])
        for mood in (0, 6, "happy", 2.5):
            response = self.client.post(JOURNAL, {**body, "mood": mood}, format="json")
            self.assertEqual(response.status_code, 400, mood)
            self.assertIn("mood", response.data)


class ExerciseCountTests(BookingTestCase):
    def test_rewards_count_completed_care_plan_tasks(self):
        from apps.recommendations import services

        relationship = self.patient.care_relationships.get(status="accepted")
        goal = services.create_goal(
            psychologist_user=self.psych.user,
            relationship_id=relationship.pk,
            title="Sleep better",
            category="sleep",
        )
        task = services.create_task(
            psychologist_user=self.psych.user,
            relationship_id=relationship.pk,
            goal_id=goal.pk,
            title="Breathing before bed",
            frequency="daily",
        )
        self.as_patient()
        url = "/api/v1/rewards/me/"
        self.assertEqual(self.client.get(url).data["exercises_completed"], 0)
        services.log_completion(
            patient_profile=self.patient, plan_id=goal.plan_id, task_id=task.pk
        )
        self.assertEqual(TaskCompletion.objects.count(), 1)
        self.assertEqual(self.client.get(url).data["exercises_completed"], 1)
