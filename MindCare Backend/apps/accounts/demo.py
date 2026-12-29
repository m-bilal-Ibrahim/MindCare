"""Demo accounts for presentations: 6 approved psychologists and 2 patients.

Every account is clearly fake: emails are demo.*@example.com, license numbers
start with DEMO-, and every psychologist bio starts "Demo account, not a real
psychologist." Names are plain because the person-name rule allows no brackets
(docs/validation-rules.md); re-running the seed renames accounts created with the
old "(Demo)" suffix. Accounts are created through the real services
(register_user, update_patient_profile, set_accepting_status), so they look
exactly like accounts made through the API. The password is passed in by the
caller (the seed_demo command reads it from DEMO_PASSWORD); none is stored here.

It also sets up one psychologist's caseload for the demo: demo patient 1 has an
accepted relationship with Dr. Sara Ahmed, demo patient 2 a pending request to her
(so her inbox and patient list both have something to show).

remove_demo_accounts() deletes only the emails listed below. CareRelationship
rows reference profiles with on_delete=PROTECT, so they are deleted first.
"""

from datetime import date

from django.db import transaction
from django.db.models import Q

from apps.accounts.models import ApprovalStatus, Role, User
from apps.accounts.services import register_user
from apps.patients.services import update_patient_profile
from apps.psychologists.services import update_psychologist_profile
from apps.relationships.models import CareRelationship, RelationshipStatus
from apps.relationships.selectors import patient_current
from apps.relationships.services import (
    accept_request,
    request_psychologist,
    set_accepting_status,
)

DEMO_PSYCHOLOGISTS = [
    {
        "email": "demo.psych.sara@example.com",
        "full_name": "Dr. Sara Ahmed",
        "accepting": True,
        "profile": {
            "license_number": "DEMO-0001",
            "license_issuing_country": "PK",
            "specializations": ["anxiety", "stress-management"],
            "languages": ["en", "ur"],
            "country": "PK",
            "city": "Lahore",
            "timezone": "Asia/Karachi",
            "gender": "female",
            "years_of_experience": 8,
            "bio": "Demo account, not a real psychologist. CBT for anxiety and work stress.",
        },
    },
    {
        "email": "demo.psych.bilal@example.com",
        "full_name": "Dr. Bilal Hussain",
        "accepting": True,
        "profile": {
            "license_number": "DEMO-0002",
            "license_issuing_country": "PK",
            "specializations": ["depression", "grief"],
            "languages": ["ur", "pa"],
            "country": "PK",
            "city": "Karachi",
            "timezone": "Asia/Karachi",
            "gender": "male",
            "years_of_experience": 12,
            "bio": "Demo account, not a real psychologist. Depression and bereavement support.",
        },
    },
    {
        "email": "demo.psych.ayesha@example.com",
        "full_name": "Dr. Ayesha Malik",
        "accepting": False,
        "not_accepting_reason": "fully_booked",
        "profile": {
            "license_number": "DEMO-0003",
            "license_issuing_country": "PK",
            "specializations": ["trauma-ptsd", "anxiety"],
            "languages": ["en", "ur"],
            "country": "PK",
            "city": "Islamabad",
            "timezone": "Asia/Karachi",
            "gender": "female",
            "years_of_experience": 15,
            "bio": "Demo account, not a real psychologist. Trauma-focused therapy.",
        },
    },
    {
        "email": "demo.psych.imran@example.com",
        "full_name": "Dr. Imran Khan",
        "accepting": True,
        "profile": {
            "license_number": "DEMO-0004",
            "license_issuing_country": "PK",
            "specializations": ["addiction-substance-use", "anger-management"],
            "languages": ["ps", "ur", "en"],
            "country": "PK",
            "city": "Peshawar",
            "timezone": "Asia/Karachi",
            "gender": "male",
            "years_of_experience": 6,
            "bio": "Demo account, not a real psychologist. Addiction recovery and anger management.",
        },
    },
    {
        "email": "demo.psych.emily@example.com",
        "full_name": "Dr. Emily Carter",
        "accepting": False,
        "not_accepting_reason": "away",
        "profile": {
            "license_number": "DEMO-0005",
            "license_issuing_country": "GB",
            "specializations": ["couples-relationship", "family-therapy"],
            "languages": ["en"],
            "country": "GB",
            "city": "London",
            "timezone": "Europe/London",
            "gender": "female",
            "years_of_experience": 10,
            "bio": "Demo account, not a real psychologist. Couples and family therapy, online sessions.",
        },
    },
    {
        "email": "demo.psych.omar@example.com",
        "full_name": "Dr. Omar Farooq",
        "accepting": True,
        "profile": {
            "license_number": "DEMO-0006",
            "license_issuing_country": "AE",
            "specializations": ["ocd", "sleep-issues"],
            "languages": ["ar", "en", "ur"],
            "country": "AE",
            "city": "Dubai",
            "timezone": "Asia/Dubai",
            "gender": None,
            "years_of_experience": 4,
            "bio": "Demo account, not a real psychologist. OCD and insomnia.",
        },
    },
]

DEMO_PATIENTS = [
    {
        "email": "demo.patient.hina@example.com",
        "full_name": "Hina Raza",
        "timezone": "Asia/Karachi",
        "date_of_birth": date(1998, 4, 12),
        "gender": "female",
    },
    {
        "email": "demo.patient.daniyal@example.com",
        "full_name": "Daniyal Shah",
        "timezone": "Europe/London",
        "date_of_birth": date(1991, 9, 3),
        "gender": "male",
    },
]

# 6.3: one pending application, with fictional documents, for the admin review
# screen. Created through the real registration service; left pending.
DEMO_APPLICANT = {
    "email": "demo.applicant.nadia@example.com",
    "full_name": "Dr. Nadia Siddiqui",
    "profile": {
        "license_number": "DEMO-0007",
        "license_issuing_country": "PK",
        "specializations": ["anxiety", "sleep-issues"],
        "languages": ["en", "ur"],
        "country": "PK",
        "city": "Islamabad",
        "timezone": "Asia/Karachi",
        "gender": "female",
        "years_of_experience": 3,
        "bio": "Demo account, not a real psychologist. Applicant waiting for review.",
    },
}
# 6.3: one open report for the admin moderation screen (fictional).
DEMO_REPORT_DESCRIPTION = (
    "Demo report (fictional): messages were sent outside the agreed hours."
)

DEMO_PSYCHOLOGIST_EMAILS = [p["email"] for p in DEMO_PSYCHOLOGISTS]
DEMO_PATIENT_EMAILS = [p["email"] for p in DEMO_PATIENTS]
DEMO_EMAILS = DEMO_PSYCHOLOGIST_EMAILS + DEMO_PATIENT_EMAILS + [DEMO_APPLICANT["email"]]
# A minimal valid PDF, clearly marked fictional in its content.
DEMO_PDF = (
    b"%PDF-1.4\n% MindCare demo document - fictional, not a real credential\n"
    b"1 0 obj << /Type /Catalog >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF\n"
)
DEMO_INBOX_PSYCHOLOGIST = "demo.psych.sara@example.com"


def _psychologist_profile_data(spec):
    from apps.reference.models import Country, Language, Specialization

    p = spec["profile"]
    country = Country.objects.get(code=p["country"])
    return {
        "license_number": p["license_number"],
        "license_issuing_country": Country.objects.get(
            code=p["license_issuing_country"]
        ),
        "license_issuing_authority": "Demo Licensing Authority (fictional)",
        "qualifications": "Demo qualification (fictional)",
        "specializations": list(
            Specialization.objects.filter(slug__in=p["specializations"])
        ),
        "years_of_experience": p["years_of_experience"],
        "languages": list(Language.objects.filter(code__in=p["languages"])),
        "country": country,
        "city": p["city"],
        "timezone": p["timezone"],
        "gender": p["gender"],
        "bio": p["bio"],
    }


def _sync_name(user, full_name):
    """Accounts seeded before the name rule were called "… (Demo)"."""
    if user.full_name != full_name:
        user.full_name = full_name
        user.save(update_fields=["full_name"])


@transaction.atomic
def seed_demo_accounts(*, password):
    """Create any missing demo account; existing ones are left as they are,
    apart from re-applying the name, bio, approval, the accepting switch and
    date of birth."""
    created = existing = 0

    for spec in DEMO_PSYCHOLOGISTS:
        user = User.objects.filter(email=spec["email"]).first()
        if user is None:
            user = register_user(
                email=spec["email"],
                password=password,
                full_name=spec["full_name"],
                role=Role.PSYCHOLOGIST,
                is_adult_confirmed=True,
                profile_data=_psychologist_profile_data(spec),
            )
            created += 1
        else:
            existing += 1
            _sync_name(user, spec["full_name"])
            if user.psychologist_profile.bio != spec["profile"]["bio"]:
                update_psychologist_profile(
                    profile=user.psychologist_profile, bio=spec["profile"]["bio"]
                )
        # No approval service exists until Phase 2.5; this is what Django admin does.
        if user.approval_status != ApprovalStatus.APPROVED:
            user.approval_status = ApprovalStatus.APPROVED
            user.save(update_fields=["approval_status"])
        set_accepting_status(
            psychologist_user=user,
            accepting=spec["accepting"],
            reason=spec.get("not_accepting_reason"),
        )

    for spec in DEMO_PATIENTS:
        user = User.objects.filter(email=spec["email"]).first()
        if user is None:
            user = register_user(
                email=spec["email"],
                password=password,
                full_name=spec["full_name"],
                role=Role.PATIENT,
                is_adult_confirmed=True,
                profile_data={"timezone": spec["timezone"]},
            )
            created += 1
        else:
            existing += 1
            _sync_name(user, spec["full_name"])
        update_patient_profile(
            profile=user.patient_profile,
            date_of_birth=spec["date_of_birth"],
            gender=spec["gender"],
        )

    _ensure_demo_relationships()
    _ensure_demo_photos_and_history()
    applicant = User.objects.filter(email=DEMO_APPLICANT["email"]).first()
    if applicant is not None:
        existing += 1
        _sync_name(applicant, DEMO_APPLICANT["full_name"])
    else:
        register_user(
            email=DEMO_APPLICANT["email"],
            password=password,
            full_name=DEMO_APPLICANT["full_name"],
            role=Role.PSYCHOLOGIST,
            is_adult_confirmed=True,
            profile_data=_psychologist_profile_data(DEMO_APPLICANT),
            credential_documents=_demo_documents(),
        )
        created += 1
    _ensure_demo_report()
    _ensure_demo_city()
    _ensure_demo_emergency_contact()
    _ensure_demo_check_ins()
    _ensure_demo_bookings()
    _ensure_demo_notes()
    _ensure_demo_messages()
    _ensure_demo_care_plan()
    _ensure_demo_journal()
    _ensure_demo_report_history()
    _ensure_demo_payments()
    _ensure_demo_rewards()
    _ensure_demo_ai_draft()
    _ensure_demo_chat()
    _ensure_demo_payment_methods()
    _ensure_demo_notifications()
    _ensure_demo_community()
    return {"created": created, "existing": existing}


# 6.14 reports: about 90 days of fictional history for demo patient 1 (Hina Raza)
# with Dr. Sara Ahmed, so every report section and chart has data. Care is
# backdated to start 95 days ago; each piece below is added once.
DEMO_HISTORY_DAYS = 90
DEMO_CARE_STARTED_DAYS_AGO = 95
DEMO_OLDER_TAGS = [
    ["anxious", "tired"],
    ["stressed"],
    ["calm"],
    ["lonely"],
    ["hopeful"],
    ["tired"],
    ["grateful", "calm"],
]
DEMO_OLDER_NOTES = [  # (days ago, sections, progress, risk)
    (
        80,
        {
            "observations": "Demo note. First assessment: poor sleep, worry about "
            "exams and withdrawal from friends."
        },
        2,
        "high",
    ),
    (
        58,
        {
            "observations": "Demo note. Sleeping a little better; still avoids "
            "group study."
        },
        3,
        "medium",
    ),
    (
        35,
        {
            "interventions": "Demo note. Introduced a short breathing exercise and "
            "a walking routine."
        },
        3,
        "medium",
    ),
]
# (days ago, outcome): weekly sessions at 11:00 in the patient's timezone.
DEMO_PAST_SESSIONS = [
    (84, "completed"),
    (77, "completed"),
    (70, "completed"),
    (63, "cancelled_psychologist"),
    (56, "completed"),
    (49, "no_show"),
    (42, "completed"),
    (35, "late_cancel"),
    (28, "completed"),
    (21, "no_show"),
    (14, "completed"),
    (7, "completed"),
]
DEMO_HABIT_GOAL = {
    "title": "Build a gentle exercise habit",
    "description": "Demo goal. Small amounts of movement each week to lift "
    "energy and mood.",
    "category": "exercise",
}
DEMO_HABIT_TASKS = [  # (task, weekdays done, archived days ago or None)
    (
        {
            "title": "Twenty-minute walk",
            "instructions": "Demo task. Walk at an easy pace for twenty minutes.",
            "frequency": "weekly",
            "times_per_week": 3,
        },
        (0, 2, 4),
        None,
    ),
    (
        {
            "title": "Morning stretching",
            "instructions": "Demo task. Five minutes of gentle stretching after "
            "waking up.",
            "frequency": "daily",
        },
        (0, 1, 3, 5),
        30,
    ),
]


def _ensure_demo_report_history():
    from datetime import datetime, time, timedelta

    from django.utils import timezone

    from apps.appointments.models import CancelledBy, Session, SessionStatus
    from apps.clinical_notes import services as note_services
    from apps.clinical_notes.models import TherapyNote
    from apps.emergency.models import LocationSource, SOSEvent, SOSOutcome, SOSStatus
    from apps.journals.models import MoodCheckIn
    from apps.journals.selectors import patient_today
    from apps.recommendations import services as plan_services
    from apps.recommendations.models import CarePlanGoal, CarePlanTask, TaskCompletion
    from apps.reports.selectors import patient_tz

    patient = User.objects.get(email=DEMO_PATIENT_EMAILS[0])
    rel = patient_current(patient_user=patient)
    if rel is None or rel.status != RelationshipStatus.ACCEPTED:
        return
    profile, psych = rel.patient, rel.psychologist
    psych_user = psych.user
    now = timezone.now()
    today = patient_today(profile)
    tz = patient_tz(profile)

    # Care started 95 days ago, so the whole history is inside the pair's care.
    started = now - timedelta(days=DEMO_CARE_STARTED_DAYS_AGO)
    if rel.responded_at is None or rel.responded_at > started:
        CareRelationship.objects.filter(pk=rel.pk).update(
            requested_at=started - timedelta(hours=6), responded_at=started
        )

    # Mood: one check-in a day for 90 days (most days), a slow upward trend.
    existing = set(
        MoodCheckIn.objects.filter(patient=profile).values_list("local_date", flat=True)
    )
    for days_ago in range(8, DEMO_HISTORY_DAYS + 1):
        day = today - timedelta(days=days_ago)
        if day in existing or days_ago % 9 == 0:  # a few missed days
            continue
        trend = 2 if days_ago > 60 else 3 if days_ago > 25 else 4
        MoodCheckIn.objects.create(
            patient=profile,
            local_date=day,
            mood=max(1, min(5, trend + (days_ago % 3) - 1)),
            tags=DEMO_OLDER_TAGS[days_ago % len(DEMO_OLDER_TAGS)],
        )

    # Older rated notes with risk levels, so progress and risk have a trend.
    cutoff = now - timedelta(days=20)
    if not TherapyNote.objects.filter(
        patient=profile, psychologist=psych, created_at__lt=cutoff
    ).exists():
        for days_ago, note_sections, rating, risk in DEMO_OLDER_NOTES:
            note = note_services.create_note(
                psychologist_user=psych_user,
                relationship_id=rel.pk,
                progress_rating=rating,
                risk_level=risk,
                **note_sections,
            )
            TherapyNote.objects.filter(pk=note.pk).update(
                created_at=now - timedelta(days=days_ago)
            )

    # Past weekly sessions with each outcome. Past rows never block a slot.
    settings_row = psych.booking_settings
    if not Session.objects.filter(
        relationship=rel, status=SessionStatus.COMPLETED
    ).exists():
        for days_ago, outcome in DEMO_PAST_SESSIONS:
            day = today - timedelta(days=days_ago)
            starts = datetime.combine(day, time(11), tzinfo=tz)
            ends = starts + timedelta(minutes=settings_row.session_minutes)
            row = {
                "relationship": rel,
                "patient": profile,
                "psychologist": psych,
                "starts_at": starts,
                "ends_at": ends,
                "blocked_until": ends + timedelta(minutes=10),
                "duration_minutes": settings_row.session_minutes,
                "fee_pkr": settings_row.fee_pkr or 3000,
                "requested_starts_at": starts,
                "confirmed_at": starts - timedelta(days=3),
            }
            if outcome in ("completed", "no_show"):
                row["status"] = outcome
                row["outcome_marked_at"] = ends + timedelta(hours=1)
            else:
                row["status"] = SessionStatus.CANCELLED
                late = outcome == "late_cancel"
                row["cancelled_by"] = (
                    CancelledBy.PATIENT if late else CancelledBy.PSYCHOLOGIST
                )
                row["is_late_cancellation"] = late
                row["cancelled_at"] = starts - timedelta(hours=3 if late else 48)
            Session.objects.create(**row)

    # A care-plan goal from 85 days ago: a walk 3x a week, and a daily stretch
    # that was archived 30 days ago (shows past adherence with archived tasks).
    added = now - timedelta(days=85)
    if not CarePlanTask.objects.filter(
        goal__plan__patient=profile,
        goal__plan__psychologist=psych,
        created_at__lt=now - timedelta(days=60),
    ).exists():
        goal = plan_services.create_goal(
            psychologist_user=psych_user, relationship_id=rel.pk, **DEMO_HABIT_GOAL
        )
        CarePlanGoal.objects.filter(pk=goal.pk).update(created_at=added)
        for task_spec, weekdays, archived_days_ago in DEMO_HABIT_TASKS:
            task = plan_services.create_task(
                psychologist_user=psych_user,
                relationship_id=rel.pk,
                goal_id=goal.pk,
                **task_spec,
            )
            CarePlanTask.objects.filter(pk=task.pk).update(created_at=added)
            last = 1
            if archived_days_ago is not None:
                plan_services.update_task(
                    psychologist_user=psych_user,
                    relationship_id=rel.pk,
                    task_id=task.pk,
                    status="archived",
                )
                CarePlanTask.objects.filter(pk=task.pk).update(
                    archived_at=now - timedelta(days=archived_days_ago)
                )
                last = archived_days_ago + 1
            for days_ago in range(84, last - 1, -1):
                day = today - timedelta(days=days_ago)
                # Fewer completions early on, more later.
                if day.weekday() not in weekdays or (days_ago > 50 and days_ago % 2):
                    continue
                TaskCompletion.objects.create(
                    task=task,
                    local_date=day,
                    difficulty=4 if days_ago > 50 else 2,
                    note="Demo note. Felt better afterwards."
                    if days_ago % 20 == 0
                    else "",
                    created_at=datetime.combine(day, time(20), tzinfo=tz),
                )

    # One past SOS alert, closed as a false alarm (no location stored).
    if not SOSEvent.objects.filter(patient=profile).exists():
        event = SOSEvent.objects.create(
            patient=profile,
            status=SOSStatus.CLOSED,
            location_source=LocationSource.PROFILE_CITY
            if profile.city_id
            else LocationSource.NONE,
            country=profile.country,
            city=profile.city,
            closed_at=now - timedelta(days=40),
            outcome=SOSOutcome.FALSE_ALARM,
        )
        SOSEvent.objects.filter(pk=event.pk).update(
            created_at=now - timedelta(days=40, hours=1)
        )


# Care plan: one fictional plan by Dr. Sara Ahmed for demo patient 1 (Hina Raza),
# 2 goals / 3 tasks, added 10 days ago, with a few completions so adherence has
# numbers. Added once: skipped if the pair's plan already has goals.
DEMO_PLAN = [  # (goal, [(task, completion days ago, {day: note})])
    (
        {
            "title": "Sleep better before exams",
            "description": "Demo goal. Build a steady evening routine so sleep "
            "comes more easily in exam weeks.",
            "category": "sleep",
            "target_days": 60,
        },
        [
            (
                {
                    "title": "Keep a sleep diary",
                    "instructions": "Demo task. Write down when you went to bed, "
                    "when you woke up and how rested you feel.",
                    "frequency": "daily",
                },
                [1, 2, 3, 5, 6],
                {2: "Demo note. Fell asleep faster after writing the diary."},
            ),
            (
                {
                    "title": "No screens 30 minutes before bed",
                    "instructions": "Demo task. Put the phone away and read or "
                    "stretch instead.",
                    "frequency": "weekly",
                    "times_per_week": 4,
                },
                [1, 4],
                {},
            ),
        ],
    ),
    (
        {
            "title": "Feel calmer in group settings",
            "description": "Demo goal. Practise small steps that make group "
            "situations feel less overwhelming.",
            "category": "social",
            "target_days": 90,
        },
        [
            (
                {
                    "title": "Five-minute breathing exercise",
                    "instructions": "Demo task. Breathe in for four counts and out "
                    "for six, for five minutes, each morning.",
                    "frequency": "daily",
                },
                [1, 2, 4],
                {4: "Demo note. Helped before the class presentation."},
            ),
        ],
    ),
]


def _ensure_demo_care_plan():
    from datetime import timedelta

    from django.utils import timezone

    from apps.journals.selectors import patient_today
    from apps.recommendations import services as plan_services
    from apps.recommendations.models import CarePlan, CarePlanTask, TaskCompletion

    patient = User.objects.get(email=DEMO_PATIENT_EMAILS[0])
    rel = patient_current(patient_user=patient)
    if rel is None or rel.status != RelationshipStatus.ACCEPTED:
        return
    if CarePlan.objects.filter(
        patient=rel.patient, psychologist=rel.psychologist, goals__isnull=False
    ).exists():
        return
    psych_user = rel.psychologist.user
    today = patient_today(rel.patient)
    added = timezone.now() - timedelta(days=10)
    for goal_spec, tasks in DEMO_PLAN:
        goal_fields = {k: v for k, v in goal_spec.items() if k != "target_days"}
        goal = plan_services.create_goal(
            psychologist_user=psych_user,
            relationship_id=rel.pk,
            target_date=today + timedelta(days=goal_spec["target_days"]),
            **goal_fields,
        )
        for task_spec, done_days_ago, notes in tasks:
            task = plan_services.create_task(
                psychologist_user=psych_user,
                relationship_id=rel.pk,
                goal_id=goal.pk,
                **task_spec,
            )
            # Backdate so the past completions fall inside the task's schedule.
            CarePlanTask.objects.filter(pk=task.pk).update(created_at=added)
            for days_ago in done_days_ago:
                TaskCompletion.objects.create(
                    task=task,
                    local_date=today - timedelta(days=days_ago),
                    note=notes.get(days_ago, ""),
                    difficulty=2 + days_ago % 3,
                    created_at=added + timedelta(days=10 - days_ago),
                )


# Journal: two fictional, private entries for demo patient 1 (the psychologist
# never sees them). Added once: skipped if she already has entries.
DEMO_JOURNAL = [  # (days ago, title, body, tags)
    (
        3,
        "A hopeful afternoon",
        "Demo entry. Revised for two hours and still had energy for a walk. "
        "Writing things down helps me notice the good parts of the day.",
        ["hopeful"],
    ),
    (
        1,
        "",
        "Demo entry. Felt nervous before the group study session, but the "
        "breathing exercise helped and I stayed until the end.",
        ["anxious", "motivated"],
    ),
]


def _ensure_demo_journal():
    from datetime import timedelta

    from apps.journals.models import JournalEntry, MoodCheckIn
    from apps.journals.selectors import patient_today

    profile = User.objects.get(email=DEMO_PATIENT_EMAILS[0]).patient_profile
    if JournalEntry.objects.filter(patient=profile).exists():
        return
    today = patient_today(profile)
    for days_ago, title, body, tags in DEMO_JOURNAL:
        day = today - timedelta(days=days_ago)
        JournalEntry.objects.create(
            patient=profile,
            local_date=day,
            title=title,
            body=body,
            tags=",".join(sorted(tags)),
            mood=str(4 - days_ago % 2),
            check_in=MoodCheckIn.objects.filter(
                patient=profile, local_date=day
            ).first(),
        )


# Messaging: a short, fictional exchange between demo patient 1 (Hina Raza) and
# Dr. Sara Ahmed. Added once: skipped if the conversation already has messages.
DEMO_MESSAGES = [  # (from patient?, minutes ago, text)
    (
        True,
        180,
        "Hi Dr. Sara, is it okay if I share my sleep diary before our session?",
    ),
    (False, 170, "Of course, Hina. Bring it along and we will go through it together."),
    (True, 20, "Thank you. The breathing exercise has been helping in the mornings."),
]


def _ensure_demo_messages():
    from datetime import timedelta

    from django.utils import timezone

    from apps.messaging import services as messaging
    from apps.messaging.models import Conversation, Message

    patient = User.objects.get(email=DEMO_PATIENT_EMAILS[0])
    rel = patient_current(patient_user=patient)
    if rel is None or rel.status != RelationshipStatus.ACCEPTED:
        return
    conversation = messaging.ensure_conversation(
        patient=rel.patient, psychologist=rel.psychologist
    )
    if conversation.messages.exists():
        return
    psych_user = rel.psychologist.user
    for from_patient, minutes_ago, text in DEMO_MESSAGES:
        message = messaging.send_message(
            user=patient if from_patient else psych_user,
            conversation_id=conversation.pk,
            body=text,
        )
        when = timezone.now() - timedelta(minutes=minutes_ago)
        Message.objects.filter(pk=message.pk).update(
            created_at=when, read_at=None if from_patient and minutes_ago < 60 else when
        )
        Conversation.objects.filter(pk=conversation.pk).update(last_message_at=when)


# In-app notifications: a few for demo patient 1 (Hina Raza) and Dr. Sara Ahmed,
# matching the seeded data, so both bells have something to show. Idempotent:
# one per (recipient, type, target). They cascade with the demo users.
def _ensure_demo_notifications():
    from apps.appointments.models import BLOCKING_STATUSES, Session
    from apps.appointments.services import _when
    from apps.clinical_notes.models import ProgressSummary
    from apps.notifications.models import Notification
    from apps.notifications.models import NotificationType as T
    from apps.notifications.templates import render

    patient = User.objects.get(email=DEMO_PATIENT_EMAILS[0])
    rel = patient_current(patient_user=patient)
    if rel is None or rel.status != RelationshipStatus.ACCEPTED:
        return
    psych_user = rel.psychologist.user
    wanted = [(patient, T.CARE_ACCEPTED, rel.pk, "", True)]
    summary = ProgressSummary.objects.filter(
        patient=rel.patient, psychologist=rel.psychologist
    ).first()
    if summary is not None:
        wanted.append((patient, T.PROGRESS_SUMMARY_UPDATED, summary.pk, "", False))
    session = Session.objects.filter(
        relationship=rel, status__in=BLOCKING_STATUSES
    ).first()
    if session is not None:
        when = _when(session.starts_at, rel.psychologist.timezone)
        wanted.append((psych_user, T.SESSION_REQUESTED, session.pk, when, False))
    pending = CareRelationship.objects.filter(
        psychologist=rel.psychologist, status=RelationshipStatus.PENDING
    ).first()
    if pending is not None:
        wanted.append((psych_user, T.CARE_REQUESTED, pending.pk, "", False))
    for user, type, target_id, when, is_read in wanted:
        if Notification.objects.filter(
            recipient=user, type=type, target_id=target_id
        ).exists():
            continue
        title, body, target_type = render(type, when=when)
        Notification.objects.create(
            recipient=user,
            type=type,
            title=title,
            body=body,
            target_type=target_type,
            target_id=target_id,
            is_read=is_read,
        )


# Phase 2 module 5: two fictional therapy notes by Dr. Sara Ahmed about demo
# patient 1 (one already locked, one still editable) and a summary written for
# the patient, so the notes, progress chart and patient progress screens have data.
DEMO_NOTES = [  # (days ago, sections, progress, risk)
    (
        14,
        {
            "observations": "Demo note. Patient described trouble sleeping before "
            "exams and avoids group settings.",
            "plan": "Demo note. Start a sleep diary and a short daily breathing "
            "exercise.",
        },
        4,
        "medium",
    ),
    (
        0,
        {
            "observations": "Demo note. Sleep diary kept on most days; reports "
            "feeling calmer in the mornings.",
            "interventions": "Demo note. Reviewed the diary together and practised "
            "grounding techniques.",
        },
        6,
        "low",
    ),
]
DEMO_SUMMARY = (
    "Demo summary. You have kept your sleep diary well and your mornings are "
    "calmer. Keep the breathing exercise going before exams."
)


def _ensure_demo_notes():
    from datetime import timedelta

    from django.utils import timezone

    from apps.clinical_notes import services as note_services
    from apps.clinical_notes.models import TherapyNote

    patient = User.objects.get(email=DEMO_PATIENT_EMAILS[0])
    rel = patient_current(patient_user=patient)
    if rel is None or rel.status != RelationshipStatus.ACCEPTED:
        return
    psych_user = rel.psychologist.user
    if TherapyNote.objects.filter(
        patient=rel.patient, psychologist=rel.psychologist
    ).exists():
        return
    for days_ago, sections, progress_rating, risk_level in DEMO_NOTES:
        note = note_services.create_note(
            psychologist_user=psych_user,
            relationship_id=rel.pk,
            progress_rating=progress_rating,
            risk_level=risk_level,
            **sections,
        )
        if days_ago:  # backdate so the older note is past its 24-hour window
            TherapyNote.objects.filter(pk=note.pk).update(
                created_at=timezone.now() - timedelta(days=days_ago)
            )
    note_services.set_summary(
        psychologist_user=psych_user, relationship_id=rel.pk, text=DEMO_SUMMARY
    )


# Phase 2 module 4: every demo psychologist gets a fee, a session length and
# weekday hours 10:00-17:00 in their timezone, with Jitsi as the meeting provider
# (no accounts or saved links needed).
# Demo patient 1 has one session request with Dr. Sara Ahmed, so her requests
# list has something to confirm live.
DEMO_FEES_PKR = [3500, 2500, 4000, 3000, 5000, 2000]
DEMO_SESSION_MINUTES = [50, 30, 60, 50, 50, 30]


def _ensure_demo_time_off(profile):
    """A lunch break and a week's vacation for the calendar, both past the
    30-day booking horizon so no demo session is in the way."""
    from datetime import time, timedelta

    from django.utils import timezone

    from apps.appointments import selectors as booking_selectors
    from apps.appointments import services as booking_services

    if booking_selectors.upcoming_leaves(profile).exists():
        return
    today = timezone.localdate()
    monday = today + timedelta(days=35 - today.weekday())
    booking_services.set_slot_status(
        psychologist_profile=profile,
        date=monday,
        start_time=time(13),
        end_time=time(14),
        status="break",
    )
    booking_services.add_leave(
        psychologist_profile=profile,
        start_date=monday + timedelta(days=7),
        end_date=monday + timedelta(days=11),
        label="vacation",
    )


def _ensure_demo_bookings():
    from datetime import time

    from django.utils import timezone

    from apps.appointments import meetings, selectors as booking_selectors
    from apps.appointments import services as booking_services
    from apps.appointments.models import (
        BLOCKING_STATUSES,
        MeetingProvider,
        Session,
        SessionStatus,
    )

    for index, spec in enumerate(DEMO_PSYCHOLOGISTS):
        profile = User.objects.get(email=spec["email"]).psychologist_profile
        booking_services.update_booking_settings(
            psychologist_profile=profile,
            fee_pkr=DEMO_FEES_PKR[index % len(DEMO_FEES_PKR)],
            session_minutes=DEMO_SESSION_MINUTES[index % len(DEMO_SESSION_MINUTES)],
            default_provider=MeetingProvider.JITSI,
            # Earlier seeds saved a fake Zoom link.
            zoom_link="",
        )
        # Upcoming confirmed demo sessions get a room that actually opens.
        for session in Session.objects.filter(
            psychologist=profile,
            status=SessionStatus.CONFIRMED,
            ends_at__gt=timezone.now(),
        ).exclude(meeting_provider=MeetingProvider.JITSI):
            session.meeting_provider = MeetingProvider.JITSI
            session.meeting_link = meetings.jitsi_link()
            session.save(update_fields=["meeting_provider", "meeting_link"])
        if not booking_selectors.windows_for(profile).exists():
            booking_services.replace_working_windows(
                psychologist_profile=profile,
                windows=[
                    {"weekday": day, "start_time": time(10), "end_time": time(17)}
                    for day in range(5)
                ],
            )
        _ensure_demo_time_off(profile)

    patient = User.objects.get(email=DEMO_PATIENT_EMAILS[0])
    if Session.objects.filter(
        patient__user=patient, status__in=BLOCKING_STATUSES
    ).exists():
        return
    rel = patient_current(patient_user=patient)
    if rel is None or rel.status != RelationshipStatus.ACCEPTED:
        return
    slots = booking_selectors.free_slots(rel.psychologist)
    if slots:
        booking_services.book_session(patient_user=patient, starts_at=slots[0])


# Phase 2 module 3: a week of fictional mood check-ins for patient 1, ending
# yesterday, so the insights and the psychologist's mood view have data and
# today's check-in can still be made live in a demo.
DEMO_CHECK_INS = [  # (days ago, mood, tags)
    (7, 2, ["anxious", "tired"]),
    (6, 3, ["stressed"]),
    (5, 3, ["calm"]),
    (4, 2, ["lonely", "sad"]),
    (3, 4, ["hopeful"]),
    (2, 4, ["calm", "grateful"]),
    (1, 5, ["happy", "motivated"]),
]


def _ensure_demo_check_ins():
    from datetime import timedelta

    from apps.journals.models import MoodCheckIn
    from apps.journals.selectors import patient_today

    profile = User.objects.get(email=DEMO_PATIENT_EMAILS[0]).patient_profile
    if MoodCheckIn.objects.filter(patient=profile).exists():
        return
    today = patient_today(profile)
    for days_ago, mood, tags in DEMO_CHECK_INS:
        MoodCheckIn.objects.create(
            patient=profile,
            local_date=today - timedelta(days=days_ago),
            mood=mood,
            tags=tags,
        )


# 6.12: one fictional emergency contact for patient 1 (an @example.com address,
# so an SOS in the demo emails nobody real). No helplines or hospitals are seeded:
# only numbers an admin has verified may ever be shown.
DEMO_EMERGENCY_CONTACT = {
    "name": "Sara Malik",
    "relationship": "sibling",
    "email": "sara.malik.contact@example.com",
}


def _ensure_demo_emergency_contact():
    from apps.emergency.models import EmergencyContact
    from apps.emergency.services import add_contact

    hina = User.objects.get(email=DEMO_PATIENT_EMAILS[0])
    if not EmergencyContact.objects.filter(patient=hina.patient_profile).exists():
        add_contact(patient_user=hina, **DEMO_EMERGENCY_CONTACT)


# admin-panel-2: one fictional, unverified city for the admin verification screen.
# No demo admin accounts are seeded: a known demo password on an admin would be a
# way into production.
DEMO_CITY = "Demoville"


def _ensure_demo_city():
    from apps.reference.models import City, Country

    City.objects.get_or_create(
        country=Country.objects.get(code="PK"),
        name__iexact=DEMO_CITY,
        defaults={"name": DEMO_CITY, "is_verified": False},
    )


# 6.1 demo data: initials avatars (generated, clearly not real photos) and a
# fictional mental health history for demo patient 1.
DEMO_HISTORY = {
    "concerns": ["anxiety", "sleep-issues"],
    "previous_diagnosis": "no",
    "current_medication": "no",
    "previous_therapy": "yes",
    "notes": "Demo history (fictional): trouble sleeping before exams.",
}
AVATAR_COLOURS = ["#2F6F73", "#7A5C99", "#B5654A", "#3D6FA8", "#5F8A3E", "#A8486E"]


def _initials_avatar(full_name, colour):
    """A 256 px square with the person's initials: obviously an avatar, never a
    real face."""
    import io

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image, ImageDraw

    from core.files import check_photo

    words = [w for w in full_name.replace("Dr.", "").split() if w]
    initials = "".join(w[0] for w in words[:2]).upper()
    image = Image.new("RGB", (256, 256), colour)
    draw = ImageDraw.Draw(image)
    draw.text((128, 128), initials, fill="white", anchor="mm", font_size=110)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return check_photo(SimpleUploadedFile("avatar.png", out.getvalue()))


def _ensure_demo_photos_and_history():
    from apps.patients.models import MentalHealthHistory
    from apps.patients.services import save_mental_health_history, set_patient_photo
    from apps.psychologists.services import set_psychologist_photo
    from apps.reference.models import Specialization

    for index, spec in enumerate(DEMO_PSYCHOLOGISTS):
        profile = User.objects.get(email=spec["email"]).psychologist_profile
        if not profile.photo_key:
            set_psychologist_photo(
                profile=profile,
                checked=_initials_avatar(
                    spec["full_name"], AVATAR_COLOURS[index % len(AVATAR_COLOURS)]
                ),
            )
    hina = User.objects.get(email=DEMO_PATIENT_EMAILS[0])
    if not hina.patient_profile.photo_key:
        set_patient_photo(
            profile=hina.patient_profile,
            checked=_initials_avatar(hina.full_name, "#4A7C59"),
        )
    # 6.10: the fictional patient 1 has opted in, so the demo shows duas/surahs.
    from apps.motivation.services import set_religious_opt_in

    set_religious_opt_in(user=hina, opted_in=True)
    if not MentalHealthHistory.objects.filter(profile=hina.patient_profile).exists():
        save_mental_health_history(
            profile=hina.patient_profile,
            actor=hina,
            concerns=Specialization.objects.filter(slug__in=DEMO_HISTORY["concerns"]),
            previous_diagnosis=DEMO_HISTORY["previous_diagnosis"],
            current_medication=DEMO_HISTORY["current_medication"],
            previous_therapy=DEMO_HISTORY["previous_therapy"],
            notes=DEMO_HISTORY["notes"],
        )


def _demo_documents():
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.psychologists.models import DocumentKind
    from core.files import PDF, check_upload

    def checked(name):
        return check_upload(
            SimpleUploadedFile(name, DEMO_PDF),
            label="Demo document",
            allowed=(PDF,),
            max_mb=1,
        )

    return {
        DocumentKind.LICENSE: [checked("license.pdf")],
        DocumentKind.DEGREE: [checked("degree.pdf")],
    }


def _ensure_demo_report():
    """The inbox psychologist reports their accepted demo patient (fictional),
    unless an open report already exists."""
    from apps.moderation.models import Report, ReportReason, ReportStatus
    from apps.moderation.services import submit_report

    psych_user = User.objects.get(email=DEMO_INBOX_PSYCHOLOGIST)
    patient = User.objects.get(email=DEMO_PATIENT_EMAILS[0])
    rel = (
        CareRelationship.objects.filter(
            psychologist__user=psych_user,
            patient__user=patient,
            status=RelationshipStatus.ACCEPTED,
        )
        .order_by("-id")
        .first()
    )
    if (
        rel is None
        or Report.objects.filter(
            reporter=psych_user, relationship=rel, status=ReportStatus.OPEN
        ).exists()
    ):
        return
    submit_report(
        reporter=psych_user,
        reason=ReportReason.INAPPROPRIATE_CONTENT,
        description=DEMO_REPORT_DESCRIPTION,
        relationship_id=rel.pk,
    )


def _ensure_demo_relationships():
    """Patient 1 accepted with the inbox psychologist, patient 2 pending to her.
    A patient who already has an open row (e.g. changed during a demo) is left
    alone; an expired pending request is replaced by request_psychologist()."""
    psych_user = User.objects.get(email=DEMO_INBOX_PSYCHOLOGIST)
    psych_id = psych_user.psychologist_profile.pk
    accepted_email, pending_email = DEMO_PATIENT_EMAILS

    patient = User.objects.get(email=accepted_email)
    current = patient_current(patient_user=patient)
    if current is None:
        current = request_psychologist(patient_user=patient, psychologist_id=psych_id)
    if (
        current.status == RelationshipStatus.PENDING
        and current.psychologist_id == psych_id
    ):
        accept_request(psychologist_user=psych_user, relationship_id=current.pk)

    patient = User.objects.get(email=pending_email)
    if patient_current(patient_user=patient) is None:
        request_psychologist(patient_user=patient, psychologist_id=psych_id)


# 6.8: one fictional community run by demo patient 2 (made public), which demo
# patient 1 joined: a few posts, a reaction, an upcoming walk and one open report.
DEMO_COMMUNITY = {
    "name": "Calm Mornings (demo)",
    "description": "Demo community with fictional posts: small steps and quiet wins.",
    "topic": "anxiety",
}
DEMO_STORY = (
    "Demo application (fictional). For two years crowded places made me anxious, so "
    "I stayed home. Short morning walks and talking to someone helped me slowly."
)
DEMO_MOTIVATION = "Demo text: I want others to have company for their first steps."


def _ensure_demo_payments():
    """Fictional payments for the demo past sessions, added once: no Stripe ids,
    so they can't be refunded for real. Invoice numbers start with DEMO."""
    from apps.appointments.models import CancelledBy, Session, SessionStatus
    from apps.payments.models import Payment, PaymentStatus, RefundReason

    sessions = Session.objects.filter(patient__user__email=DEMO_PATIENT_EMAILS[0])
    if Payment.objects.filter(session__in=sessions).exists():
        return
    for session in sessions.order_by("starts_at"):
        refunded = (
            session.status == SessionStatus.CANCELLED
            and session.cancelled_by == CancelledBy.PSYCHOLOGIST
        )
        if not (refunded or session.status == SessionStatus.COMPLETED):
            continue
        paid_at = session.confirmed_at or session.created_at
        payment = Payment.objects.create(
            session=session,
            patient_id=session.patient_id,
            psychologist_id=session.psychologist_id,
            amount_pkr=session.fee_pkr,
            status=PaymentStatus.REFUNDED if refunded else PaymentStatus.PAID,
            refund_reason=RefundReason.PSYCHOLOGIST_CANCELLED if refunded else "",
            paid_at=paid_at,
            refunded_at=session.cancelled_at if refunded else None,
        )
        payment.invoice_number = f"DEMO-{payment.pk:06d}"
        payment.save(update_fields=["invoice_number"])
        Session.objects.filter(pk=session.pk).update(payment_required=True)


def _ensure_demo_rewards():
    """6.13: demo patient 1 has a 12-day activity streak, completed sessions and
    some care-plan tasks, so the progress screens show a level, badges and an
    unused discount voucher. Demo patient 2 starts fresh. Added once, straight
    into the ledger (no notifications); the totals are rebuilt from it."""
    from datetime import datetime, time, timedelta

    from django.utils import timezone

    from apps.appointments.models import Session, SessionStatus
    from apps.journals.selectors import patient_today
    from apps.patients.models import PatientProfile
    from apps.reports.selectors import patient_tz
    from apps.rewards import services as reward_services
    from apps.rewards.catalogue import POINTS, PointEvent
    from apps.rewards.models import PointEntry

    profile = PatientProfile.objects.filter(user__email=DEMO_PATIENT_EMAILS[0]).first()
    if profile is None or PointEntry.objects.filter(patient=profile).exists():
        return
    today = patient_today(profile)
    tz = patient_tz(profile)

    def add(event, day, source_id=0):
        PointEntry.objects.get_or_create(
            patient=profile,
            event=event,
            source_id=source_id,
            local_date=day,
            defaults={
                "points": POINTS[event],
                "created_at": datetime.combine(day, time(12), tzinfo=tz),
            },
        )

    for days_ago in range(12):
        day = today - timedelta(days=days_ago)
        add(PointEvent.CHECK_IN, day)
        if days_ago % 2 == 0:
            add(PointEvent.TASK, day, source_id=1)
        if days_ago % 3 == 0:
            add(PointEvent.JOURNAL, day)
    done = Session.objects.filter(patient=profile, status=SessionStatus.COMPLETED)
    for session in done.order_by("starts_at"):
        add(
            PointEvent.SESSION,
            session.starts_at.astimezone(tz).date(),
            source_id=session.pk,
        )
    reward_services.rebuild_progress(patient_profile=profile, now=timezone.now())


# AI chat (6.7): one short, fictional, closed conversation for demo patient 1
# (Hina Raza) with the notice accepted. Written directly (no AI call), no safety
# flag. Added once; deleted by the 30-day purge like any conversation.
DEMO_CHAT = [  # (role, text, suggestion codes)
    ("user", "I keep waking up at 3am and can't get back to sleep.", []),
    (
        "assistant",
        "That sounds tiring. Many people find a short wind-down routine helps: "
        "the same bedtime, dim lights and no screens for the last half hour. "
        "I'm an AI assistant, not a psychologist, so it's worth mentioning to "
        "your psychologist too.",
        ["wellness:sleep", "psychologist"],
    ),
    ("user", "Okay, I'll try that tonight.", []),
    ("assistant", "Good plan. You can tell me how it went tomorrow.", []),
]


def _ensure_demo_chat():
    from apps.chat import services as chat
    from apps.chat.models import ChatMessage, Conversation, ConversationStatus

    profile = User.objects.get(email=DEMO_PATIENT_EMAILS[0]).patient_profile
    if Conversation.objects.filter(patient=profile).exists():
        return
    chat.accept_notice(patient_profile=profile, version=chat.NOTICE_VERSION)
    conversation = Conversation.objects.create(patient=profile)
    for role, text, codes in DEMO_CHAT:
        ChatMessage.objects.create(
            conversation=conversation,
            role=role,
            text=text,
            safety="none" if role == "assistant" else "",
            suggestions=codes,
        )
    conversation.message_count = len(DEMO_CHAT)
    conversation.status = ConversationStatus.CLOSED
    conversation.closed_at = conversation.created_at
    conversation.save(update_fields=["message_count", "status", "closed_at"])


def _ensure_demo_ai_draft():
    """6.6: one open, fictional AI draft for demo patient 1's psychologist to
    review (no AI call; training consent stays off). Added once."""
    from datetime import timedelta

    from django.utils import timezone

    from apps.recommendations import drafts
    from apps.recommendations.models import DRAFT_LIFETIME_DAYS, AIDraft

    patient = User.objects.get(email=DEMO_PATIENT_EMAILS[0])
    rel = patient_current(patient_user=patient)
    if rel is None or rel.status != RelationshipStatus.ACCEPTED:
        return
    if AIDraft.objects.filter(
        patient=rel.patient, psychologist=rel.psychologist
    ).exists():
        return
    form = {
        "Age": 31,
        "Sleep Hours": 6.0,
        "Physical Activity (hrs/week)": 2.0,
        "cups_of_coffee": 3,
        "cups_of_tea": 1,
        "energy_drinks": 0,
        "cans_of_soda": 1,
        "pss_uncontrollable": 3,
        "pss_confident": 1,
        "pss_going_your_way": 1,
        "pss_difficulties_piling_up": 3,
        "Heart Rate (bpm)": 84,
        "Breathing Rate (breaths/min)": 17,
        "Therapy Sessions (per month)": 2,
        "Diet Quality (1-10)": 5,
        "Occupation": "Teacher",
        "Family History of Anxiety": "No",
    }
    response = {
        "caveat": "Demo data: fictional, not clinical advice.",
        "predicted_class": "Medium",
        "probabilities": {"Low": 0.31, "Medium": 0.67, "High": 0.02},
        "uncertainty_flag": False,
        "warnings": [],
        "estimated_caffeine_mg": 285.0,
        "estimated_stress_level": 6,
        "confidence": 0.67,
        "confidence_label": "borderline",
        "borderline_reasons": ["top two classes are close"],
        "borderline_between": ["Low", "Medium"],
        "estimated_severity_tier": "Moderate (5-6)",
        "severity_tier_basis": {
            "method": "demo",
            "share_of_matching_patients": None,
            "matching_patients": 0,
        },
        "recommendation_bundle": {
            "exercises": "4-7-8 Breathing 3x/day 5 min each; Walking 30 min/day",
            "sleep_schedule": "Target: 8 hrs/night; Screens off 30 min before bed",
            "nutrition": "Limit caffeine after noon; Drink water through the day",
        },
    }
    now = timezone.now()
    AIDraft.objects.create(
        patient=rel.patient,
        psychologist=rel.psychologist,
        input_snapshot=drafts.dump(form),
        ai_response=drafts.dump(response),
        items=drafts.dump(drafts.items_from_bundle(response["recommendation_bundle"])),
        created_at=now,
        expires_at=now + timedelta(days=DRAFT_LIFETIME_DAYS),
    )


def _ensure_demo_payment_methods():
    """Fake payment details for manual payments, added once and flagged `is_demo`
    so the apps show "Demo, no real money". Nothing here is a real account."""
    from apps.payments.models import PaymentMethodDetail

    if PaymentMethodDetail.objects.filter(is_demo=True).exists():
        return
    for order, (kind, title, number) in enumerate(
        (
            ("jazzcash", "MindCare Demo", "03001234567"),
            ("raast", "MindCare Demo", "03001234567"),
            ("bank_transfer", "MindCare Demo", "PK00DEMO0000000000000000"),
        )
    ):
        PaymentMethodDetail.objects.create(
            kind=kind,
            account_title=title,
            account_number=number,
            is_demo=True,
            sort_order=order,
        )


def _ensure_demo_community():
    """Added once. Rows are created directly, so seeding never notifies real
    admins."""
    from datetime import timedelta

    from django.utils import timezone

    from apps.communities.models import (
        Activity,
        ActivitySignup,
        Comment,
        Community,
        CreatorApplication,
        Membership,
        Post,
        Reaction,
    )
    from apps.moderation.models import ContentCase, ContentReport
    from apps.reference.models import City

    hina, daniyal = (
        User.objects.get(email=email).patient_profile for email in DEMO_PATIENT_EMAILS
    )
    if Community.objects.filter(creator=daniyal).exists():
        return
    update_patient_profile(profile=daniyal, is_profile_public=True)
    now = timezone.now()
    CreatorApplication.objects.create(
        patient=daniyal,
        story=DEMO_STORY,
        motivation=DEMO_MOTIVATION,
        status="approved",
        reviewed_at=now,
    )
    community = Community.objects.create(creator=daniyal, **DEMO_COMMUNITY)
    creator, member = (
        Membership.objects.create(community=community, patient=who, nickname=nickname)
        for who, nickname in ((daniyal, "Member-demo01"), (hina, "Member-demo02"))
    )
    welcome = Post.objects.create(
        community=community,
        author=creator,
        is_anonymous=False,
        body="Welcome. Share one small thing that went well this week.",
    )
    shared = Post.objects.create(
        community=community,
        author=member,
        body="I sat in the park for ten minutes today and it was alright.",
    )
    Comment.objects.create(
        post=shared,
        author=creator,
        is_anonymous=False,
        body="That is a real step. Well done.",
    )
    Reaction.objects.create(post=shared, patient=daniyal, kind="heart")
    walk = Activity.objects.create(
        community=community,
        activity_type="walk",
        title="Saturday morning walk",
        description="Demo activity (fictional): a slow walk, no need to talk.",
        meeting_place="Demo meeting point near the main park gate",
        city=City.objects.get(country__code="PK", name="Lahore"),
        starts_at=now + timedelta(days=7),
        spots=6,
    )
    ActivitySignup.objects.create(activity=walk, membership=member)
    case = ContentCase.objects.create(
        kind="post",
        community=community,
        post=welcome,
        target_user=daniyal.user,
    )
    ContentReport.objects.create(case=case, reporter=hina.user, reason="other")


def _remove_demo_community_data(users):
    """Demo communities (with everything in them) and anything demo accounts wrote
    or reported elsewhere. Most links are PROTECT, so the order matters."""
    from apps.communities.models import (
        Activity,
        Comment,
        Community,
        CreatorApplication,
        Membership,
        Post,
    )
    from apps.moderation.models import CommunityBan, ContentCase, ContentReport

    communities = Community.objects.filter(
        Q(creator__user__in=users) | Q(creator_psychologist__user__in=users)
    )
    cases = ContentCase.objects.filter(
        Q(community__in=communities) | Q(target_user__in=users)
    )
    CommunityBan.objects.filter(Q(case__in=cases) | Q(user__in=users)).delete()
    ContentReport.objects.filter(reporter__in=users).delete()
    cases.delete()
    by_demo = Q(author__patient__user__in=users) | Q(
        author__psychologist__user__in=users
    )
    Comment.objects.filter(by_demo | Q(post__community__in=communities)).delete()
    Post.objects.filter(by_demo | Q(community__in=communities)).delete()
    Activity.objects.filter(
        Q(community__in=communities) | Q(organiser_psychologist__user__in=users)
    ).delete()
    Membership.objects.filter(
        Q(patient__user__in=users) | Q(psychologist__user__in=users)
    ).delete()
    communities.delete()
    CreatorApplication.objects.filter(
        Q(patient__user__in=users) | Q(psychologist__user__in=users)
    ).delete()


@transaction.atomic
def remove_demo_accounts():
    """Delete the demo accounts only: reports and relationship rows first
    (PROTECT), document files from storage, then the users (profiles cascade).
    Audit rows stay: they are append-only and hold only ids."""
    from apps.moderation.models import Report
    from apps.psychologists.models import CredentialDocument
    from integrations.storage_client.client import delete_file

    users = User.objects.filter(email__in=DEMO_EMAILS)
    _remove_demo_community_data(users)
    Report.objects.filter(Q(reporter__in=users) | Q(reported_user__in=users)).delete()
    from apps.emergency.models import SOSEvent

    SOSEvent.objects.filter(patient__user__in=users).delete()  # PROTECT
    from apps.patients.models import AccountDeletionRequest

    AccountDeletionRequest.objects.filter(patient__user__in=users).delete()  # PROTECT
    from apps.clinical_notes.models import ProgressSummary, TherapyNote

    from apps.messaging.models import Conversation
    from apps.recommendations.models import AIDraft, CarePlan

    from apps.messaging.models import Enquiry

    Enquiry.objects.filter(
        Q(patient__user__in=users) | Q(psychologist__user__in=users)
    ).delete()
    for model in (
        TherapyNote,
        ProgressSummary,
        Conversation,
        CarePlan,
        AIDraft,
    ):  # PROTECT; children cascade
        model.objects.filter(
            Q(patient__user__in=users) | Q(psychologist__user__in=users)
        ).delete()
    from apps.appointments.models import Session
    from apps.payments.models import Payment

    from apps.payments.models import PaymentMethodDetail

    Payment.objects.filter(  # PROTECT the sessions
        Q(patient__user__in=users) | Q(psychologist__user__in=users)
    ).delete()
    PaymentMethodDetail.objects.filter(is_demo=True).delete()
    Session.objects.filter(  # PROTECT
        Q(patient__user__in=users) | Q(psychologist__user__in=users)
    ).delete()
    from apps.patients.models import PatientProfile
    from apps.psychologists.models import PsychologistProfile

    keys = list(
        CredentialDocument.objects.filter(profile__user__in=users).values_list(
            "storage_key", flat=True
        )
    )
    keys += [
        key
        for model in (PatientProfile, PsychologistProfile)
        for key in model.objects.filter(user__in=users).values_list(
            "photo_key", flat=True
        )
        if key
    ]
    transaction.on_commit(lambda: [delete_file(key) for key in keys])
    rels = CareRelationship.objects.filter(
        Q(patient__user__in=users) | Q(psychologist__user__in=users)
    )
    relationships = rels.count()
    rels.delete()
    count = users.count()
    users.delete()
    _remove_demo_city()
    return {"users": count, "relationships": relationships}


def _remove_demo_city():
    """Delete the demo city if nothing uses it (an admin may have merged it, or
    a real profile may have typed the same name)."""
    from apps.reference.models import City
    from apps.reference.services import city_usage_count

    for city in City.objects.filter(country__code="PK", name__iexact=DEMO_CITY):
        if not city_usage_count(city):
            city.delete()
