"""Service-layer tests for AI drafts (6.6; docs/decisions.md, 2026-09-27 and
2026-12-08): the age gate runs before the AI, the triple stays in distinct
fields, approval lands in the care plan, consent is separate and filters the
training export. The AI is always mocked."""

import json
from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from apps.ai.tests.helpers import AI_RESPONSE, VALID_FEATURES
from apps.appointments.tests.test_services import in_care
from apps.audit.models import AccessLog, AuditResource
from apps.notifications.models import Notification, NotificationType
from apps.recommendations import drafts as helpers
from apps.recommendations import selectors, services
from apps.recommendations.models import (
    AIDraft,
    CarePlan,
    CarePlanTask,
    TrainingConsent,
)
from apps.relationships.selectors import patient_current
from core.exceptions import DomainValidationError
from core.testing import make_psychologist

PREDICT = "apps.recommendations.services.ai.predict_anxiety_risk"
FORM = {k: v for k, v in VALID_FEATURES.items() if k != "Age"}
RESPONSE = {
    **AI_RESPONSE,
    "recommendation_bundle": {
        "exercises": "4-7-8 Breathing 3x/day 5 min each; Walking 30 min/day",
        "sleep_schedule": "Target: 8 hrs/night",
        "nutrition": "Protein: 50 g/day",
    },
}


def item(category="exercise", title="Walking 30 min/day", **extra):
    return {
        "category": category,
        "title": title,
        "instructions": "",
        "frequency": "daily",
        "times_per_week": None,
        **extra,
    }


class DraftTestCase(TestCase):
    def setUp(self):
        self.psych = make_psychologist()
        self.patient = in_care(self.psych)
        self.rel = patient_current(patient_user=self.patient.user)

    def create(self, patient_features=None, response=RESPONSE):
        with mock.patch(PREDICT, return_value=response) as call:
            data = services.create_draft(
                psychologist_user=self.psych.user,
                relationship_id=self.rel.pk,
                features=patient_features or FORM,
            )
        self.call = call
        return data

    def draft_call(self, fn, draft_id, **kw):
        return fn(
            psychologist_user=self.psych.user,
            relationship_id=self.rel.pk,
            draft_id=draft_id,
            **kw,
        )


class BundleToItemsTests(TestCase):
    def test_splits_on_semicolons_and_sets_categories(self):
        items = helpers.items_from_bundle(RESPONSE["recommendation_bundle"])
        self.assertEqual(
            [(i["category"], i["title"]) for i in items],
            [
                ("exercise", "4-7-8 Breathing 3x/day 5 min each"),
                ("exercise", "Walking 30 min/day"),
                ("sleep", "Target: 8 hrs/night"),
                ("diet", "Protein: 50 g/day"),
            ],
        )
        self.assertTrue(all(i["frequency"] == "daily" for i in items))

    def test_long_segment_keeps_full_text_in_instructions(self):
        text = "Walk " + "briskly " * 30
        items = helpers.items_from_bundle({"exercises": text})
        self.assertLessEqual(len(items[0]["title"]), 120)
        self.assertIn("briskly", items[0]["instructions"])

    def test_empty_html_and_symbol_segments_are_dropped(self):
        items = helpers.items_from_bundle(
            {"exercises": " ; 12 ; <b>Stretch daily</b> ;; - "}
        )
        self.assertEqual([i["title"] for i in items], ["Stretch daily"])

    def test_missing_bundle_gives_nothing(self):
        self.assertEqual(helpers.items_from_bundle(None), [])

    def test_change_summary_counts(self):
        proposed = [item(title="A one"), item(title="B two"), item(title="C three")]
        final = [
            item(title="A one"),
            item(title="B two", frequency="weekly", times_per_week=3),
            item(title="New thing"),
        ]
        self.assertEqual(
            helpers.change_summary(proposed, final),
            {"accepted": 1, "edited": 1, "dropped": 1, "added": 1},
        )


class StatusLineTests(TestCase):
    STATUS = [
        "Current: 6.5 hrs",
        "Increase by 1.5 hrs",
        "On target",
        "Caffeine OK: 95 mg/day",
        "No alcohol: good",
        "Protein: not provided (needs Gender)",
        "Alcohol: not provided (needs Alcohol Consumption)",
    ]

    def test_status_lines_become_notes_not_tasks(self):
        bundle = {
            "exercises": "Walking 30 min/day",
            "sleep_schedule": "Sleep hygiene basics; Current: 6.5 hrs; Increase by 1.5 hrs",
            "nutrition": "; ".join(
                ["Reduce caffeine to <200 mg/day (current: 250 mg)"] + self.STATUS[3:]
            ),
        }
        items, notes = helpers.parse_bundle(bundle)
        self.assertEqual(
            [i["title"] for i in items],
            [
                "Walking 30 min/day",
                "Sleep hygiene basics",
                "Reduce caffeine to <200 mg/day (current: 250 mg)",
            ],
        )
        self.assertEqual([i["source_index"] for i in items], [0, 1, 2])
        self.assertEqual(
            [n["text"] for n in notes],
            ["Current: 6.5 hrs", "Increase by 1.5 hrs", *self.STATUS[3:]],
        )

    def test_every_known_status_line_is_recognised(self):
        for line in self.STATUS:
            items, notes = helpers.parse_bundle({"sleep_schedule": line})
            self.assertEqual((items, len(notes)), ([], 1), line)

    def test_real_tasks_are_not_mistaken_for_status_lines(self):
        for line in (
            "Target: 8 hrs/night",
            "Protein: 50 g/day",
            "Eliminate alcohol (current: 4 drinks/week)",
        ):
            items, notes = helpers.parse_bundle({"nutrition": line})
            self.assertEqual((len(items), notes), (1, []), line)


class SourceIndexTests(TestCase):
    def test_rename_counts_as_one_edit_with_an_index(self):
        proposed = [
            item(title="A one", source_index=0),
            item(title="B two", source_index=1),
        ]
        final = [item(title="A one renamed", source_index=0)]
        self.assertEqual(
            helpers.change_summary(proposed, final),
            {"accepted": 0, "edited": 1, "dropped": 1, "added": 0},
        )

    def test_missing_index_falls_back_to_the_title(self):
        proposed = [item(title="A one"), item(title="B two")]
        linked = helpers.link_sources(
            proposed, [item(title="B two"), item(title="New")]
        )
        self.assertEqual([i["source_index"] for i in linked], [1, None])

    def test_bad_index_is_dropped_by_link_sources(self):
        linked = helpers.link_sources(
            [item(title="A one")], [item(title="Z", source_index=9)]
        )
        self.assertIsNone(linked[0]["source_index"])


class AgeGateTests(DraftTestCase):
    def test_no_date_of_birth_never_calls_the_ai(self):
        self.patient.date_of_birth = None
        self.patient.save(update_fields=["date_of_birth", "updated_at"])
        with mock.patch(PREDICT) as call:
            with self.assertRaises(DomainValidationError) as ctx:
                services.create_draft(
                    psychologist_user=self.psych.user,
                    relationship_id=self.rel.pk,
                    features=FORM,
                )
        call.assert_not_called()
        self.assertIn("no date of birth", str(ctx.exception.errors))
        self.assertEqual(AIDraft.objects.count(), 0)

    def test_age_boundaries(self):
        today = timezone.localdate()
        cases = [
            (today.replace(year=today.year - 17), False),
            (today.replace(year=today.year - 18), True),
            (today.replace(year=today.year - 49), True),
            (today.replace(year=today.year - 50), False),
        ]
        for dob, ok in cases:
            AIDraft.objects.all().delete()
            self.patient.date_of_birth = dob
            self.patient.save(update_fields=["date_of_birth", "updated_at"])
            with mock.patch(PREDICT, return_value=RESPONSE) as call:
                if ok:
                    services.create_draft(
                        psychologist_user=self.psych.user,
                        relationship_id=self.rel.pk,
                        features=FORM,
                    )
                    call.assert_called_once()
                else:
                    with self.assertRaises(DomainValidationError):
                        services.create_draft(
                            psychologist_user=self.psych.user,
                            relationship_id=self.rel.pk,
                            features=FORM,
                        )
                    call.assert_not_called()

    def test_age_is_worked_out_from_the_profile_not_the_form(self):
        today = timezone.localdate()
        self.patient.date_of_birth = today.replace(year=today.year - 30)
        self.patient.save(update_fields=["date_of_birth", "updated_at"])
        self.create()
        self.assertEqual(self.call.call_args.kwargs["features"]["Age"], 30)


class CreateDraftTests(DraftTestCase):
    def test_triple_fields_are_distinct_and_raw(self):
        data = self.create()
        draft = AIDraft.objects.get(pk=data["id"])
        self.assertEqual(json.loads(draft.ai_response), RESPONSE)
        self.assertEqual(json.loads(draft.input_snapshot)["Heart Rate (bpm)"], 68)
        self.assertEqual(draft.final_version, "")
        self.assertEqual(len(json.loads(draft.items)), 4)
        self.assertEqual(data["assessment"], RESPONSE)
        self.assertEqual(data["status"], "draft")

    def test_audited_and_no_patient_notification(self):
        self.create()
        self.assertTrue(
            AccessLog.objects.filter(resource_type=AuditResource.AI_DRAFT).exists()
        )
        self.assertFalse(
            Notification.objects.filter(recipient=self.patient.user).exists()
        )

    def test_one_open_draft_per_pair(self):
        self.create()
        with self.assertRaises(DomainValidationError):
            self.create()

    def test_expired_draft_does_not_block_a_new_one(self):
        first = self.create()
        AIDraft.objects.filter(pk=first["id"]).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        second = self.create()
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(AIDraft.objects.get(pk=first["id"]).status, "expired")

    def test_ai_failure_stores_nothing(self):
        with mock.patch(PREDICT, side_effect=services.AIServiceUnavailable()):
            with self.assertRaises(services.AIServiceUnavailable):
                services.create_draft(
                    psychologist_user=self.psych.user,
                    relationship_id=self.rel.pk,
                    features=FORM,
                )
        self.assertEqual(AIDraft.objects.count(), 0)

    def test_other_psychologist_cannot_use_the_relationship(self):
        other = make_psychologist()
        with self.assertRaises(services.NotYourPatient):
            services.create_draft(
                psychologist_user=other.user,
                relationship_id=self.rel.pk,
                features=FORM,
            )


class ReviewTests(DraftTestCase):
    def test_edit_replaces_items_and_validates(self):
        data = self.create()
        out = self.draft_call(
            services.update_draft_items,
            data["id"],
            items=[item(title="Only this one")],
        )
        self.assertEqual([i["title"] for i in out["items"]], ["Only this one"])
        self.assertEqual(len(out["suggested_items"]), 4)  # the proposal is kept
        with self.assertRaises(DomainValidationError):
            self.draft_call(
                services.update_draft_items,
                data["id"],
                items=[item(frequency="weekly")],
            )
        with self.assertRaises(DomainValidationError):
            self.draft_call(
                services.update_draft_items,
                data["id"],
                items=[item(title=f"Thing number {n}") for n in range(11)],
            )

    def test_approve_lands_in_care_plan_in_one_version(self):
        data = self.create()
        with self.captureOnCommitCallbacks(execute=True):
            out = self.draft_call(services.approve_draft, data["id"])
        plan = CarePlan.objects.get(patient=self.patient)
        self.assertEqual(plan.version, 1)
        goals = {g.category: g for g in plan.goals.all()}
        self.assertEqual(set(goals), {"exercise", "sleep", "diet"})
        self.assertEqual(CarePlanTask.objects.filter(goal__plan=plan).count(), 4)
        self.assertEqual(out["status"], "approved")
        self.assertEqual(out["change_summary"]["accepted"], 4)
        draft = AIDraft.objects.get(pk=data["id"])
        self.assertEqual(len(json.loads(draft.final_version)), 4)
        self.assertEqual(
            Notification.objects.filter(
                recipient=self.patient.user, type=NotificationType.CARE_PLAN_UPDATED
            ).count(),
            1,
        )

    def test_approve_after_edit_records_what_changed(self):
        data = self.create()
        self.draft_call(
            services.update_draft_items,
            data["id"],
            items=[
                item(title="Walking 30 min/day", frequency="weekly", times_per_week=5),
                item("sleep", "Target: 8 hrs/night"),
                item("diet", "Brand new idea"),
            ],
        )
        out = self.draft_call(services.approve_draft, data["id"])
        self.assertEqual(
            out["change_summary"],
            {"accepted": 1, "edited": 1, "dropped": 2, "added": 1},
        )

    def test_approve_without_items_fails_and_lands_nothing(self):
        data = self.create()
        self.draft_call(services.update_draft_items, data["id"], items=[])
        with self.assertRaises(DomainValidationError):
            self.draft_call(services.approve_draft, data["id"])
        self.assertFalse(CarePlan.objects.exists())

    def test_reject_lands_nothing_and_keeps_reason(self):
        data = self.create()
        out = self.draft_call(
            services.reject_draft,
            data["id"],
            reason="too_generic",
            note="Doesn't fit this patient at all.",
        )
        self.assertEqual(out["status"], "rejected")
        self.assertEqual(out["reject_reason"], "too_generic")
        self.assertFalse(CarePlan.objects.exists())
        with self.assertRaises(DomainValidationError):
            self.draft_call(services.reject_draft, data["id"], reason="nonsense")

    def test_finalised_draft_cannot_change_again(self):
        data = self.create()
        self.draft_call(services.approve_draft, data["id"])
        for call in (services.approve_draft, services.discard_draft):
            with self.assertRaises(DomainValidationError):
                self.draft_call(call, data["id"])

    def test_discard_then_a_new_draft_is_allowed(self):
        data = self.create()
        self.draft_call(services.discard_draft, data["id"])
        self.assertEqual(AIDraft.objects.get(pk=data["id"]).status, "discarded")
        self.create()

    def test_plan_limits_stop_approval_atomically(self):
        data = self.create()
        from apps.recommendations.models import CarePlanGoal

        plan = CarePlan.objects.create(patient=self.patient, psychologist=self.psych)
        for n in range(9):
            CarePlanGoal.objects.create(
                plan=plan, title=f"Goal number {n}", category="other"
            )
        with self.assertRaises(DomainValidationError):
            self.draft_call(services.approve_draft, data["id"])
        self.assertEqual(AIDraft.objects.get(pk=data["id"]).status, "draft")
        self.assertEqual(CarePlanTask.objects.count(), 0)

    def test_reads_are_audited(self):
        data = self.create()
        before = AccessLog.objects.count()
        self.draft_call(services.get_draft, data["id"])
        services.list_drafts(
            psychologist_user=self.psych.user, relationship_id=self.rel.pk
        )
        self.assertEqual(AccessLog.objects.count(), before + 2)

    def test_expired_draft_cannot_be_approved(self):
        data = self.create()
        AIDraft.objects.filter(pk=data["id"]).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        with self.assertRaises(DomainValidationError):
            self.draft_call(services.approve_draft, data["id"])


@mock.patch("core.privacy.K", 1)
class ConsentAndExportTests(DraftTestCase):
    def finalise(self, approve=True):
        data = self.create()
        if approve:
            self.draft_call(services.approve_draft, data["id"])
        else:
            self.draft_call(services.reject_draft, data["id"], reason="other")
        return AIDraft.objects.get(pk=data["id"])

    def test_consent_is_off_by_default_and_separate(self):
        self.assertFalse(selectors.training_consent(self.patient)["granted"])
        draft = self.finalise()  # recommendations work without it
        self.assertFalse(draft.training_consent)

    def test_consent_snapshot_and_export(self):
        services.set_training_consent(patient_profile=self.patient, granted=True)
        draft = self.finalise()
        self.assertTrue(draft.training_consent)
        rows = list(selectors.training_export_rows())
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["outcome"], "approved")
        self.assertEqual(row["ai_response"], RESPONSE)
        self.assertEqual(len(row["final_items"]), 4)
        text = json.dumps(row, default=str)
        for secret in (self.patient.user.email, self.patient.user.full_name):
            self.assertNotIn(secret, text)
        self.assertEqual(set(row) & {"id", "patient", "psychologist"}, set())

    def test_export_has_no_psychologist_text_and_a_random_key(self):
        services.set_training_consent(patient_profile=self.patient, granted=True)
        data = self.create()
        secret = "Call Ayesha Khan on 0300"
        self.draft_call(
            services.update_draft_items,
            data["id"],
            items=[
                item(title="4-7-8 Breathing 3x/day 5 min each", source_index=0),
                item(
                    title="Walking 30 min/day",
                    source_index=1,
                    instructions="Walk with " + secret,
                ),
                item(title=secret),
            ],
        )
        self.draft_call(services.approve_draft, data["id"])
        rows = list(selectors.training_export_rows())
        again = list(selectors.training_export_rows())
        row = rows[0]
        self.assertEqual(row["schema_version"], 3)
        self.assertNotIn(secret, json.dumps(row, default=str))
        final = row["final_items"]
        self.assertEqual([f["status"] for f in final], ["kept", "edited", "added"])
        self.assertEqual(final[0]["title"], "4-7-8 Breathing 3x/day 5 min each")
        self.assertEqual(final[1]["changed"], ["instructions"])
        self.assertNotIn("title", final[1])
        self.assertIsNone(final[2]["source_index"])
        self.assertEqual(row["change_summary"]["edited"], 1)
        # the key identifies nothing and is new for every export run
        self.assertEqual(len(row["patient_key"]), 32)
        self.assertNotEqual(row["patient_key"], again[0]["patient_key"])

    def test_one_patient_has_one_key_within_a_run(self):
        services.set_training_consent(patient_profile=self.patient, granted=True)
        self.finalise()
        self.finalise(approve=False)
        rows = list(selectors.training_export_rows())
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["patient_key"], rows[1]["patient_key"])

    def test_bad_source_index_is_refused(self):
        data = self.create()
        for items in (
            [item(source_index=99)],
            [item(source_index=0), item(title="Other thing", source_index=0)],
        ):
            with self.assertRaises(DomainValidationError):
                self.draft_call(services.update_draft_items, data["id"], items=items)

    def test_rare_combinations_are_dropped_and_age_is_a_band(self):
        services.set_training_consent(patient_profile=self.patient, granted=True)
        self.finalise()
        with mock.patch("core.privacy.K", 5):
            self.assertEqual(list(selectors.training_export_rows()), [])
        [row] = selectors.training_export_rows()
        self.assertNotIn("Age", row["input"])
        self.assertRegex(row["input"]["age_band"], r"^\d\d-\d\d$")

    def test_no_consent_means_no_export(self):
        self.finalise()
        self.assertEqual(list(selectors.training_export_rows()), [])

    def test_withdrawal_removes_earlier_drafts_from_export(self):
        services.set_training_consent(patient_profile=self.patient, granted=True)
        self.finalise()
        services.set_training_consent(patient_profile=self.patient, granted=False)
        self.assertEqual(list(selectors.training_export_rows()), [])
        # granting again does not retroactively cover that draft
        services.set_training_consent(patient_profile=self.patient, granted=True)
        self.assertEqual(list(selectors.training_export_rows()), [])
        row = TrainingConsent.objects.get(patient=self.patient)
        self.assertIsNotNone(row.granted_at)

    def test_discarded_and_open_drafts_are_never_exported(self):
        services.set_training_consent(patient_profile=self.patient, granted=True)
        data = self.create()
        self.assertEqual(list(selectors.training_export_rows()), [])
        self.draft_call(services.discard_draft, data["id"])
        self.assertEqual(list(selectors.training_export_rows()), [])

    def test_rejected_draft_exports_without_the_note(self):
        services.set_training_consent(patient_profile=self.patient, granted=True)
        data = self.create()
        self.draft_call(
            services.reject_draft,
            data["id"],
            reason="too_generic",
            note="Secret detail about the patient.",
        )
        rows = list(selectors.training_export_rows())
        self.assertEqual(rows[0]["outcome"], "rejected")
        self.assertNotIn("Secret", json.dumps(rows[0]))


@mock.patch("core.privacy.K", 1)
class ExportCommandTests(DraftTestCase):
    def test_command_writes_one_json_line_per_consented_triple(self):
        from io import StringIO

        from django.core.management import call_command

        services.set_training_consent(patient_profile=self.patient, granted=True)
        data = self.create()
        self.draft_call(services.approve_draft, data["id"])
        out, err = StringIO(), StringIO()
        call_command("export_ai_training_triples", stdout=out, stderr=err)
        lines = [line for line in out.getvalue().splitlines() if line]
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])["outcome"], "approved")
        self.assertIn("Exported 1", err.getvalue())


class DemoDraftTests(TestCase):
    def test_seed_demo_adds_one_open_draft_once_and_removes_cleanly(self):
        from apps.accounts.demo import remove_demo_accounts, seed_demo_accounts

        seed_demo_accounts(password="Demo-pass-12345")
        seed_demo_accounts(password="Demo-pass-12345")
        self.assertEqual(AIDraft.objects.filter(status="draft").count(), 1)
        remove_demo_accounts()
        self.assertEqual(AIDraft.objects.count(), 0)
