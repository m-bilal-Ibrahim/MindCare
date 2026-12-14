"""Write-path (and audited read-path) logic for the care plan (docs/decisions.md,
2026-11-19).

- Only the CURRENT assigned psychologist (accepted relationship, approved and
  active) reads or changes a patient's plan, by relationship id. The plan
  belongs to the pair, so a returning patient keeps it.
- Every psychologist change bumps the plan version and stores an encrypted
  snapshot; completed history is never changed. Nothing is hard-deleted.
- The patient logs completions for today or yesterday (their timezone) while
  the plan's psychologist is their current one; undo only on the day it was
  logged.
- Every psychologist read and every write is audited in the same transaction
  (fail closed). The patient's own reads aren't.
- The patient gets a content-free "care plan updated" notification.
- Content is psychologist-written only. AI output enters a plan solely through
  `approve_draft()` below, after the psychologist has reviewed and edited it.
"""

import json
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.journals.selectors import patient_today
from apps.notifications.models import NotificationType
from apps.notifications.services import notify
from apps.ai import services as ai
from apps.recommendations import drafts, selectors
from apps.rewards import services as rewards
from apps.rewards.catalogue import PointEvent
from apps.recommendations.models import (
    DRAFT_LIFETIME_DAYS,
    MAX_ACTIVE_GOALS,
    MAX_ACTIVE_TASKS,
    MAX_ACTIVE_TASKS_PER_GOAL,
    AIDraft,
    CarePlan,
    CarePlanGoal,
    CarePlanTask,
    CarePlanVersion,
    DraftStatus,
    GoalStatus,
    RejectReason,
    TaskCompletion,
    TaskFrequency,
    TaskStatus,
    TrainingConsent,
)
from core.exceptions import DomainValidationError
from core.validators import age_on

NotFound = selectors.NotFound

DATE_WINDOW_DAYS = 365
TARGET_DATE_RANGE = "Target date must be between today and one year from now."
TASK_DATE_RANGE = "Dates must be between today and one year from now."
END_BEFORE_START = "End date can't be before the start date."
WEEKLY_NEEDS_TIMES = "Choose how many times a week (1 to 7)."
TIMES_ONLY_WEEKLY = "Times per week is only for weekly tasks."
TOO_MANY_GOALS = f"A care plan can have at most {MAX_ACTIVE_GOALS} active goals."
TOO_MANY_GOAL_TASKS = (
    f"A goal can have at most {MAX_ACTIVE_TASKS_PER_GOAL} active tasks."
)
TOO_MANY_TASKS = f"A care plan can have at most {MAX_ACTIVE_TASKS} active tasks."
GOAL_NOT_ACTIVE = "You can only add tasks to an active goal."
READ_ONLY = (
    "This care plan is read-only because care with this psychologist has ended "
    "or is paused."
)
COMPLETION_DAY = "You can mark a task done for today or yesterday only."
TASK_NOT_ACTIVE = "This task isn't active any more."
NOT_SCHEDULED = "This task isn't scheduled for that day."
ALREADY_DONE = "You've already marked this task done for that day."
ONCE_DONE = "This one-off task is already done."
UNDO_TOO_LATE = "You can only undo a completion on the day you marked it."

GOAL_FIELDS = ("title", "description", "category", "target_date", "status")
TASK_FIELDS = (
    "title",
    "instructions",
    "frequency",
    "times_per_week",
    "start_date",
    "end_date",
    "status",
    "content",
)
BLANKABLE = ("description", "instructions")


def _resolve_content(fields):
    """Replace a `content` id with the published library item (6.9), or a 400.
    Returns the item (or None) so the caller can mark it linked."""
    if fields.get("content") is None:
        return None
    from apps.wellness.services import item_for_link

    item = item_for_link(fields["content"])
    fields["content"] = item
    return item


class NotYourPatient(Exception):
    pass


class Forbidden(Exception):
    def __init__(self, message):
        super().__init__(message)
        self.message = message


def _invalid(field, message):
    return DomainValidationError({field: [message]})


def _current(psychologist_user, relationship_id):
    from apps.relationships.selectors import psychologist_patient

    rel = psychologist_patient(
        psychologist_user=psychologist_user, relationship_id=relationship_id
    )
    if rel is None:
        raise NotYourPatient()
    return rel


def _audit(actor, action, resource, resource_id, patient_user_id, ip):
    record_access(
        actor=actor,
        action=action,
        resource_type=resource,
        resource_id=resource_id,
        patient_user_id=patient_user_id,
        ip=ip,
    )


def _plan(rel, *, create=False):
    """The pair's plan, row-locked. Created when `create` (first goal)."""
    qs = CarePlan.objects.select_for_update().filter(
        patient=rel.patient, psychologist=rel.psychologist
    )
    plan = qs.first()
    if plan is None and create:
        try:
            with transaction.atomic():
                CarePlan.objects.create(
                    patient=rel.patient, psychologist=rel.psychologist
                )
        except IntegrityError:
            pass  # created by a parallel request
        plan = qs.first()
    if plan is None:
        raise NotFound()
    return plan


def _snapshot(plan):
    goals = []
    for goal in plan.goals.prefetch_related("tasks"):
        goals.append(
            {
                "id": goal.pk,
                "title": goal.title,
                "description": goal.description,
                "category": goal.category,
                "target_date": goal.target_date and goal.target_date.isoformat(),
                "status": goal.status,
                "tasks": [
                    {
                        "id": task.pk,
                        "title": task.title,
                        "instructions": task.instructions,
                        "frequency": task.frequency,
                        "times_per_week": task.times_per_week,
                        "start_date": task.start_date and task.start_date.isoformat(),
                        "end_date": task.end_date and task.end_date.isoformat(),
                        "status": task.status,
                        "content": task.content_id,
                    }
                    for task in goal.tasks.all()
                ],
            }
        )
    return json.dumps({"goals": goals})


def _changed(plan, psychologist_user, action, resource_id, ip):
    """After every psychologist change: new version + snapshot, audit row and
    the patient's notification, all in the caller's transaction."""
    now = timezone.now()
    plan.version += 1
    plan.updated_at = now
    plan.save(update_fields=["version", "updated_at"])
    CarePlanVersion.objects.create(
        plan=plan, version=plan.version, content=_snapshot(plan), saved_at=now
    )
    _audit(
        psychologist_user,
        action,
        AuditResource.CARE_PLAN,
        resource_id,
        plan.patient.user_id,
        ip,
    )
    notify(
        recipients=[plan.patient.user_id],
        type=NotificationType.CARE_PLAN_UPDATED,
        target_id=plan.pk,
    )


def _check_future_date(value, today, field, message):
    if value is not None and not (
        today <= value <= today + timedelta(days=DATE_WINDOW_DAYS)
    ):
        raise _invalid(field, message)


def _active_task_count(plan):
    return CarePlanTask.objects.filter(
        goal__plan=plan, goal__status=GoalStatus.ACTIVE, status=TaskStatus.ACTIVE
    ).count()


# --- psychologist: reading -------------------------------------------------


def get_plan(*, psychologist_user, relationship_id, ip=None):
    """The plan with adherence (an empty plan if none yet). Audited."""
    rel = _current(psychologist_user, relationship_id)
    with transaction.atomic():
        plan = selectors.plan_for_pair(
            patient=rel.patient, psychologist=rel.psychologist
        )
        data = (
            selectors.plan_detail(plan=plan)
            if plan
            else selectors.empty_plan(patient_profile=rel.patient)
        )
        _audit(
            psychologist_user,
            AuditAction.VIEW,
            AuditResource.CARE_PLAN,
            plan.pk if plan else "",
            rel.patient.user_id,
            ip,
        )
    return data


def list_completions(*, psychologist_user, relationship_id, days, ip=None):
    rel = _current(psychologist_user, relationship_id)
    with transaction.atomic():
        plan = selectors.plan_for_pair(
            patient=rel.patient, psychologist=rel.psychologist
        )
        rows = (
            list(selectors.completions_for_plan(plan=plan, days=days)) if plan else []
        )
        _audit(
            psychologist_user,
            AuditAction.VIEW,
            AuditResource.CARE_PLAN_COMPLETION,
            plan.pk if plan else "",
            rel.patient.user_id,
            ip,
        )
    return rows


def list_versions(*, psychologist_user, relationship_id, ip=None):
    rel = _current(psychologist_user, relationship_id)
    with transaction.atomic():
        plan = selectors.plan_for_pair(
            patient=rel.patient, psychologist=rel.psychologist
        )
        versions = (
            [
                {"version": v.version, "saved_at": v.saved_at, **json.loads(v.content)}
                for v in selectors.versions_for_plan(plan=plan)
            ]
            if plan
            else []
        )
        _audit(
            psychologist_user,
            AuditAction.VIEW,
            AuditResource.CARE_PLAN,
            plan.pk if plan else "",
            rel.patient.user_id,
            ip,
        )
    return versions


# --- psychologist: goals -----------------------------------------------------


def create_goal(*, psychologist_user, relationship_id, ip=None, **fields):
    rel = _current(psychologist_user, relationship_id)
    today = patient_today(rel.patient)
    _check_future_date(
        fields.get("target_date"), today, "target_date", TARGET_DATE_RANGE
    )
    with transaction.atomic():
        plan = _plan(rel, create=True)
        if plan.goals.filter(status=GoalStatus.ACTIVE).count() >= MAX_ACTIVE_GOALS:
            raise _invalid("non_field_errors", TOO_MANY_GOALS)
        goal = CarePlanGoal.objects.create(
            plan=plan,
            **{
                f: fields[f]
                for f in GOAL_FIELDS
                if f in fields and f != "status" and fields[f] is not None
            },
        )
        _changed(plan, psychologist_user, AuditAction.CREATE, goal.pk, ip)
    return goal


def _goal(plan, goal_id):
    goal = (
        CarePlanGoal.objects.select_for_update().filter(pk=goal_id, plan=plan).first()
    )
    if goal is None:
        raise NotFound()
    return goal


def update_goal(*, psychologist_user, relationship_id, goal_id, ip=None, **changes):
    rel = _current(psychologist_user, relationship_id)
    today = patient_today(rel.patient)
    with transaction.atomic():
        plan = _plan(rel)
        goal = _goal(plan, goal_id)
        fields = [f for f in GOAL_FIELDS if f in changes]
        if not fields:
            return goal
        if "target_date" in changes and changes["target_date"] != goal.target_date:
            _check_future_date(
                changes["target_date"], today, "target_date", TARGET_DATE_RANGE
            )
        reactivating = (
            changes.get("status") == GoalStatus.ACTIVE
            and goal.status != GoalStatus.ACTIVE
        )
        if reactivating:
            if plan.goals.filter(status=GoalStatus.ACTIVE).count() >= MAX_ACTIVE_GOALS:
                raise _invalid("status", TOO_MANY_GOALS)
            own = goal.tasks.filter(status=TaskStatus.ACTIVE).count()
            if _active_task_count(plan) + own > MAX_ACTIVE_TASKS:
                raise _invalid("status", TOO_MANY_TASKS)
        extra = []
        if "status" in changes and changes["status"] != goal.status:
            goal.closed_at = (
                None if changes["status"] == GoalStatus.ACTIVE else timezone.now()
            )
            extra.append("closed_at")
        for field in fields:
            value = changes[field]
            if field in BLANKABLE:
                value = value or ""
            setattr(goal, field, value)
        goal.save(update_fields=[*fields, *extra, "updated_at"])
        _changed(plan, psychologist_user, AuditAction.UPDATE, goal.pk, ip)
    return goal


# --- psychologist: tasks -----------------------------------------------------


def _check_task(task, today, changed):
    """Frequency and date rules on the task as it will be saved."""
    if task.frequency == TaskFrequency.WEEKLY and not task.times_per_week:
        raise _invalid("times_per_week", WEEKLY_NEEDS_TIMES)
    if task.frequency != TaskFrequency.WEEKLY and task.times_per_week:
        raise _invalid("times_per_week", TIMES_ONLY_WEEKLY)
    for field in ("start_date", "end_date"):
        if field in changed:
            _check_future_date(getattr(task, field), today, field, TASK_DATE_RANGE)
    if task.start_date and task.end_date and task.end_date < task.start_date:
        raise _invalid("end_date", END_BEFORE_START)


def _check_task_limits(plan, goal, field):
    if goal.tasks.filter(status=TaskStatus.ACTIVE).count() >= MAX_ACTIVE_TASKS_PER_GOAL:
        raise _invalid(field, TOO_MANY_GOAL_TASKS)
    if _active_task_count(plan) >= MAX_ACTIVE_TASKS:
        raise _invalid(field, TOO_MANY_TASKS)


def create_task(*, psychologist_user, relationship_id, goal_id, ip=None, **fields):
    rel = _current(psychologist_user, relationship_id)
    today = patient_today(rel.patient)
    with transaction.atomic():
        plan = _plan(rel)
        goal = _goal(plan, goal_id)
        if goal.status != GoalStatus.ACTIVE:
            raise _invalid("non_field_errors", GOAL_NOT_ACTIVE)
        _check_task_limits(plan, goal, "non_field_errors")
        fields = dict(fields)
        linked = _resolve_content(fields)
        task = CarePlanTask(
            goal=goal,
            **{
                f: fields[f]
                for f in TASK_FIELDS
                if f in fields and f != "status" and fields[f] is not None
            },
        )
        _check_task(task, today, changed=fields.keys())
        task.save()
        if linked is not None:
            from apps.wellness.services import mark_linked

            mark_linked(linked)
        _changed(plan, psychologist_user, AuditAction.CREATE, task.pk, ip)
    return task


def update_task(*, psychologist_user, relationship_id, task_id, ip=None, **changes):
    rel = _current(psychologist_user, relationship_id)
    today = patient_today(rel.patient)
    with transaction.atomic():
        plan = _plan(rel)
        task = (
            CarePlanTask.objects.select_for_update()
            .select_related("goal")
            .filter(pk=task_id, goal__plan=plan)
            .first()
        )
        if task is None:
            raise NotFound()
        fields = [f for f in TASK_FIELDS if f in changes]
        if not fields:
            return task
        linked = None
        if "content" in changes and changes["content"] != task.content_id:
            changes = dict(changes)
            linked = _resolve_content(changes)
        elif "content" in changes:
            fields.remove("content")  # unchanged: keep the item even if hidden
            if not fields:
                return task
        if (
            changes.get("status") == TaskStatus.ACTIVE
            and task.status != TaskStatus.ACTIVE
        ):
            if task.goal.status != GoalStatus.ACTIVE:
                raise _invalid("status", GOAL_NOT_ACTIVE)
            _check_task_limits(plan, task.goal, "status")
        changed = [
            f
            for f in fields
            if f in ("start_date", "end_date") and changes[f] != getattr(task, f)
        ]
        extra = []
        if "status" in changes and changes["status"] != task.status:
            task.archived_at = (
                timezone.now() if changes["status"] == TaskStatus.ARCHIVED else None
            )
            extra.append("archived_at")
        for field in fields:
            value = changes[field]
            if field in BLANKABLE:
                value = value or ""
            setattr(task, field, value)
        _check_task(task, today, changed=changed)
        task.save(update_fields=[*fields, *extra, "updated_at"])
        if linked is not None:
            from apps.wellness.services import mark_linked

            mark_linked(linked)
        _changed(plan, psychologist_user, AuditAction.UPDATE, task.pk, ip)
    return task


# --- patient: tracking -------------------------------------------------------


def _patient_task(plan, task_id):
    task = (
        CarePlanTask.objects.select_for_update()
        .select_related("goal")
        .filter(pk=task_id, goal__plan=plan)
        .first()
    )
    if task is None:
        raise NotFound()
    return task


def log_completion(
    *,
    patient_profile,
    plan_id,
    task_id,
    local_date=None,
    note="",
    difficulty=None,
    ip=None,
):
    plan = selectors.patient_plan(patient_profile=patient_profile, plan_id=plan_id)
    if not selectors.can_track(plan=plan):
        raise Forbidden(READ_ONLY)
    today = patient_today(patient_profile)
    day = local_date or today
    if day not in (today, today - timedelta(days=1)):
        raise _invalid("local_date", COMPLETION_DAY)
    with transaction.atomic():
        task = _patient_task(plan, task_id)
        if task.status != TaskStatus.ACTIVE or task.goal.status != GoalStatus.ACTIVE:
            raise _invalid("non_field_errors", TASK_NOT_ACTIVE)
        start, _ = selectors.task_range(task, patient_profile, today)
        if day < start or (task.end_date and day > task.end_date):
            raise _invalid("local_date", NOT_SCHEDULED)
        if task.frequency == TaskFrequency.ONCE and task.completions.exists():
            raise _invalid("non_field_errors", ONCE_DONE)
        try:
            with transaction.atomic():
                completion = TaskCompletion.objects.create(
                    task=task,
                    local_date=day,
                    note=note or "",
                    difficulty=difficulty,
                )
        except IntegrityError as exc:  # one per task per day
            raise _invalid("non_field_errors", ALREADY_DONE) from exc
        _audit(
            patient_profile.user,
            AuditAction.CREATE,
            AuditResource.CARE_PLAN_COMPLETION,
            completion.pk,
            patient_profile.user_id,
            ip,
        )
        if day == today:  # only today's activity earns points (6.13)
            rewards.earn(
                patient_profile=patient_profile,
                event=PointEvent.TASK,
                source_id=task.pk,
                local_date=today,
            )
    return completion


def undo_completion(*, patient_profile, plan_id, task_id, completion_id, ip=None):
    plan = selectors.patient_plan(patient_profile=patient_profile, plan_id=plan_id)
    if not selectors.can_track(plan=plan):
        raise Forbidden(READ_ONLY)
    today = patient_today(patient_profile)
    with transaction.atomic():
        completion = (
            TaskCompletion.objects.select_for_update()
            .filter(pk=completion_id, task_id=task_id, task__goal__plan=plan)
            .first()
        )
        if completion is None:
            raise NotFound()
        if selectors.local_date_of(completion.created_at, patient_profile) != today:
            raise _invalid("non_field_errors", UNDO_TOO_LATE)
        _audit(
            patient_profile.user,
            AuditAction.DELETE,
            AuditResource.CARE_PLAN_COMPLETION,
            completion.pk,
            patient_profile.user_id,
            ip,
        )
        completion.delete()


# --- AI drafts (6.6; docs/decisions.md, 2026-12-08) ---------------------------
#
# The psychologist fills the AI form for a CURRENT patient. The backend checks
# the age gate BEFORE any AI call, stores the triple (input snapshot, the AI's
# raw answer, the psychologist's final version) as distinct encrypted fields,
# and only on approval do the reviewed items land in the care plan. The patient
# never sees a draft. Every read and write is audited (fail closed); no health
# data is logged.

AIServiceUnavailable = ai.AIServiceUnavailable
AIPredictionRejected = ai.AIPredictionRejected

NO_DOB = (
    "AI recommendations aren't available for this patient: there is no date of "
    "birth on file. Write the plan yourself in the care plan."
)
AGE_RANGE = (
    f"AI recommendations are only available for patients aged {drafts.AGE_MIN} to "
    f"{drafts.AGE_MAX}, the range the AI is validated for. Write the plan yourself "
    "in the care plan."
)
OPEN_DRAFT_EXISTS = (
    "This patient already has an open AI draft. Approve, reject or discard it first."
)
DRAFT_CLOSED = "This draft is no longer open."
DRAFT_EXPIRED = "This draft has expired. Generate a new one."
NEED_ITEM = "Keep at least one item before approving."
TOO_MANY_ITEMS = (
    f"A draft can have at most {drafts.MAX_ITEMS_PER_CATEGORY} items per category "
    f"and {drafts.MAX_ITEMS} in total."
)
BAD_SOURCE = "An item points to an AI suggestion that doesn't exist or is used twice."
REJECT_REASON_REQUIRED = "Choose why you are rejecting this draft."


def _ai_age(patient):
    """The patient's age in whole years today (their timezone), or an error: no
    date of birth, or outside the range the AI is validated for."""
    if patient.date_of_birth is None:
        raise _invalid("non_field_errors", NO_DOB)
    age = age_on(patient.date_of_birth, patient_today(patient))
    if not drafts.AGE_MIN <= age <= drafts.AGE_MAX:
        raise _invalid("non_field_errors", AGE_RANGE)
    return age


def _expire_stale(patient, psychologist):
    AIDraft.objects.filter(
        patient=patient,
        psychologist=psychologist,
        status=DraftStatus.DRAFT,
        expires_at__lte=timezone.now(),
    ).update(status=DraftStatus.EXPIRED)


def _consent_granted(patient):
    return TrainingConsent.objects.filter(patient=patient, granted=True).exists()


def create_draft(*, psychologist_user, relationship_id, features, ip=None):
    """Ask the AI for a recommendation for a current patient. Raises
    `AIServiceUnavailable` / `AIPredictionRejected` (from the AI) or a 400."""
    rel = _current(psychologist_user, relationship_id)
    patient, psychologist = rel.patient, rel.psychologist
    age = _ai_age(patient)  # before any call: ineligible data never leaves
    _expire_stale(patient, psychologist)
    if AIDraft.objects.filter(
        patient=patient, psychologist=psychologist, status=DraftStatus.DRAFT
    ).exists():
        raise _invalid("non_field_errors", OPEN_DRAFT_EXISTS)
    snapshot = {**features, "Age": age}
    response = ai.predict_anxiety_risk(features=snapshot)  # slow: no transaction
    now = timezone.now()
    try:
        with transaction.atomic():
            draft = AIDraft.objects.create(
                patient=patient,
                psychologist=psychologist,
                input_snapshot=drafts.dump(snapshot),
                ai_response=drafts.dump(response),
                items=drafts.dump(
                    drafts.items_from_bundle(response.get("recommendation_bundle"))
                ),
                created_at=now,
                expires_at=now + timedelta(days=DRAFT_LIFETIME_DAYS),
            )
            _audit(
                psychologist_user,
                AuditAction.CREATE,
                AuditResource.AI_DRAFT,
                draft.pk,
                patient.user_id,
                ip,
            )
    except IntegrityError:  # a parallel request created the open draft
        raise _invalid("non_field_errors", OPEN_DRAFT_EXISTS) from None
    return selectors.draft_detail(draft)


def _proposed(draft):
    """What the AI's answer was turned into (recomputed; never stored twice)."""
    return drafts.items_from_bundle(
        json.loads(draft.ai_response).get("recommendation_bundle")
    )


def _locked_draft(rel, draft_id):
    """The pair's draft, row-locked, or NotFound."""
    draft = (
        AIDraft.objects.select_for_update()
        .filter(pk=draft_id, patient=rel.patient, psychologist=rel.psychologist)
        .first()
    )
    if draft is None:
        raise NotFound()
    return draft


def _open(draft):
    """The draft must still be open: not finalised, discarded or past 30 days."""
    if draft.status == DraftStatus.DRAFT and draft.expires_at <= timezone.now():
        draft.status = DraftStatus.EXPIRED
        draft.save(update_fields=["status"])
    if draft.status == DraftStatus.EXPIRED:
        raise _invalid("non_field_errors", DRAFT_EXPIRED)
    if draft.status != DraftStatus.DRAFT:
        raise _invalid("non_field_errors", DRAFT_CLOSED)


def _check_items(items, source_count):
    per_category = {}
    seen = set()
    for item in items:
        index = item.get("source_index")
        if index is not None:
            if index >= source_count or index in seen:
                raise _invalid("items", BAD_SOURCE)
            seen.add(index)
        per_category[item["category"]] = per_category.get(item["category"], 0) + 1
        if item["frequency"] == TaskFrequency.WEEKLY and not item["times_per_week"]:
            raise _invalid("items", WEEKLY_NEEDS_TIMES)
        if item["frequency"] != TaskFrequency.WEEKLY and item["times_per_week"]:
            raise _invalid("items", TIMES_ONLY_WEEKLY)
    if len(items) > drafts.MAX_ITEMS or any(
        n > drafts.MAX_ITEMS_PER_CATEGORY for n in per_category.values()
    ):
        raise _invalid("items", TOO_MANY_ITEMS)


def update_draft_items(*, psychologist_user, relationship_id, draft_id, items, ip=None):
    """Replace the proposed items with the psychologist's edits."""
    rel = _current(psychologist_user, relationship_id)
    with transaction.atomic():
        draft = _locked_draft(rel, draft_id)
        _open(draft)
        proposed = _proposed(draft)
        _check_items(items, len(proposed))
        draft.items = drafts.dump(drafts.link_sources(proposed, items))
        draft.save(update_fields=["items"])
        _audit(
            psychologist_user,
            AuditAction.UPDATE,
            AuditResource.AI_DRAFT,
            draft.pk,
            rel.patient.user_id,
            ip,
        )
    return selectors.draft_detail(draft)


def approve_draft(*, psychologist_user, relationship_id, draft_id, ip=None):
    """Land the reviewed items in the care plan (one goal per category, one
    task per item), in one plan version, and store the final version."""
    rel = _current(psychologist_user, relationship_id)
    with transaction.atomic():
        draft = _locked_draft(rel, draft_id)
        _open(draft)
        items = json.loads(draft.items)
        if not items:
            raise _invalid("non_field_errors", NEED_ITEM)
        categories = [
            c for c in drafts.CATEGORIES if any(i["category"] == c for i in items)
        ]
        plan = _plan(rel, create=True)
        active_goals = plan.goals.filter(status=GoalStatus.ACTIVE).count()
        if active_goals + len(categories) > MAX_ACTIVE_GOALS:
            raise _invalid("non_field_errors", TOO_MANY_GOALS)
        if _active_task_count(plan) + len(items) > MAX_ACTIVE_TASKS:
            raise _invalid("non_field_errors", TOO_MANY_TASKS)
        for category in categories:
            goal = CarePlanGoal.objects.create(
                plan=plan, title=drafts.GOAL_TITLES[category], category=category
            )
            for item in (i for i in items if i["category"] == category):
                CarePlanTask.objects.create(
                    goal=goal,
                    title=item["title"],
                    instructions=item["instructions"],
                    frequency=item["frequency"],
                    times_per_week=item["times_per_week"],
                )
        draft.status = DraftStatus.APPROVED
        proposed = _proposed(draft)
        draft.final_version = drafts.dump(drafts.link_sources(proposed, items))
        draft.change_summary = drafts.change_summary(proposed, items)
        draft.training_consent = _consent_granted(rel.patient)
        draft.finalised_at = timezone.now()
        draft.save()
        _audit(
            psychologist_user,
            AuditAction.UPDATE,
            AuditResource.AI_DRAFT,
            draft.pk,
            rel.patient.user_id,
            ip,
        )
        _changed(plan, psychologist_user, AuditAction.CREATE, plan.pk, ip)
    return selectors.draft_detail(draft)


def reject_draft(
    *, psychologist_user, relationship_id, draft_id, reason, note="", ip=None
):
    """Reject a draft: nothing lands, the reason is kept as feedback."""
    if reason not in RejectReason.values:
        raise _invalid("reason", REJECT_REASON_REQUIRED)
    rel = _current(psychologist_user, relationship_id)
    with transaction.atomic():
        draft = _locked_draft(rel, draft_id)
        _open(draft)
        draft.status = DraftStatus.REJECTED
        draft.reject_reason = reason
        draft.reject_note = note
        draft.training_consent = _consent_granted(rel.patient)
        draft.finalised_at = timezone.now()
        draft.save()
        _audit(
            psychologist_user,
            AuditAction.UPDATE,
            AuditResource.AI_DRAFT,
            draft.pk,
            rel.patient.user_id,
            ip,
        )
    return selectors.draft_detail(draft)


def discard_draft(*, psychologist_user, relationship_id, draft_id, ip=None):
    """Drop an open draft without feedback (a mistaken form, for example). It is
    never used for training."""
    rel = _current(psychologist_user, relationship_id)
    with transaction.atomic():
        draft = _locked_draft(rel, draft_id)
        _open(draft)
        draft.status = DraftStatus.DISCARDED
        draft.finalised_at = timezone.now()
        draft.save()
        _audit(
            psychologist_user,
            AuditAction.DELETE,
            AuditResource.AI_DRAFT,
            draft.pk,
            rel.patient.user_id,
            ip,
        )


def get_draft(*, psychologist_user, relationship_id, draft_id, ip=None):
    rel = _current(psychologist_user, relationship_id)
    with transaction.atomic():
        draft = AIDraft.objects.filter(
            pk=draft_id, patient=rel.patient, psychologist=rel.psychologist
        ).first()
        if draft is None:
            raise NotFound()
        _audit(
            psychologist_user,
            AuditAction.VIEW,
            AuditResource.AI_DRAFT,
            draft.pk,
            rel.patient.user_id,
            ip,
        )
    return selectors.draft_detail(draft)


def list_drafts(*, psychologist_user, relationship_id, ip=None):
    rel = _current(psychologist_user, relationship_id)
    with transaction.atomic():
        found = list(
            AIDraft.objects.filter(patient=rel.patient, psychologist=rel.psychologist)
        )
        _audit(
            psychologist_user,
            AuditAction.VIEW,
            AuditResource.AI_DRAFT,
            "",
            rel.patient.user_id,
            ip,
        )
    return [selectors.draft_summary(d) for d in found]


# --- patient: separate consent for training use -------------------------------


def set_training_consent(*, patient_profile, granted, ip=None):
    """Grant or withdraw the separate permission to use finalised drafts to
    improve the model. Withdrawing also removes the patient's finalised drafts
    from any future export. Nothing about receiving recommendations changes."""
    now = timezone.now()
    with transaction.atomic():
        consent, _ = TrainingConsent.objects.select_for_update().get_or_create(
            patient=patient_profile
        )
        if granted and not consent.granted:
            consent.granted_at, consent.withdrawn_at = now, None
        elif not granted and consent.granted:
            consent.withdrawn_at = now
        consent.granted = granted
        consent.wording_version = drafts.CONSENT_VERSION
        consent.updated_at = now
        consent.save()
        if not granted:
            AIDraft.objects.filter(patient=patient_profile).update(
                training_consent=False
            )
        _audit(
            patient_profile.user,
            AuditAction.UPDATE,
            AuditResource.AI_DRAFT,
            "consent",
            patient_profile.user_id,
            ip,
        )
    return selectors.training_consent(patient_profile)
