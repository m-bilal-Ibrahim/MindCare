"""One call per page: what each home screen needs, gathered from the other apps'
selectors (so their ownership and visibility rules apply unchanged). No models,
nothing cached: most of this is per person."""

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.accounts.models import Role
from apps.accounts.selectors import pending_accounts, platform_overview
from apps.appointments import selectors as appointments
from apps.journals.selectors import DEFAULT_TZ, today_check_in
from apps.messaging.selectors import visible_conversations
from apps.moderation.models import CaseStatus
from apps.moderation.selectors import content_cases
from apps.notifications.selectors import unread_count
from apps.recommendations import selectors as care_plans
from apps.relationships import selectors as relationships
from apps.rewards.selectors import summary as rewards_summary

APPLICATIONS_SHOWN = 4


def _unread_messages(user):
    return sum(c.unread for c in visible_conversations(user=user))


def patient_home(*, user):
    profile = user.patient_profile
    local_date, check_in = today_check_in(patient_profile=profile)
    rel = relationships.patient_current(patient_user=user)
    return {
        "local_date": local_date,
        "check_in": check_in,
        "psychologist": rel
        and {
            "id": rel.psychologist_id,
            "full_name": rel.psychologist.user.full_name,
            "status": rel.effective_status,
        },
        "upcoming_sessions": appointments.patient_next_sessions(
            patient_profile=profile
        ),
        "care_plans": [
            care_plans.plan_summary(plan=plan)
            for plan in care_plans.patient_plans(patient_profile=profile)
        ],
        "rewards": rewards_summary(profile),
        "unread_messages": _unread_messages(user),
        "unread_notifications": unread_count(user=user),
    }


def psychologist_today(*, user, now=None):
    profile = user.psychologist_profile
    try:
        tz = ZoneInfo(profile.timezone or DEFAULT_TZ)
    except (ValueError, KeyError):
        tz = ZoneInfo(DEFAULT_TZ)
    today = (now or timezone.now()).astimezone(tz).date()
    start = datetime.combine(today, time.min, tzinfo=tz)
    end = datetime.combine(today + timedelta(days=1), time.min, tzinfo=tz)
    sessions = list(
        appointments.psychologist_sessions_on(
            psychologist_profile=profile, start=start, end=end
        )
    )
    return {
        "local_date": today,
        "sessions": sessions,
        # For the serializer: one ownership query for the whole list.
        "assigned_ids": relationships.assigned_patient_ids(
            viewer=user, patient_ids=[s.patient_id for s in sessions]
        ),
        "session_requests": appointments.psychologist_sessions(
            psychologist_profile=profile, view="requests"
        ).count(),
        "care_requests": relationships.psychologist_inbox(
            psychologist_user=user
        ).count(),
        "current_patients": relationships.psychologist_patients(
            psychologist_user=user
        ).count(),
        "unread_messages": _unread_messages(user),
        "unread_notifications": unread_count(user=user),
    }


def admin_overview():
    """The overview counts, the oldest applications and the moderation queue
    size. Names only of applicants (psychologists and NGOs), never patients."""
    applications = sorted(
        [
            account
            for role in (Role.PSYCHOLOGIST, Role.NGO)
            for account in pending_accounts(role=role)[:APPLICATIONS_SHOWN]
        ],
        key=lambda a: (a.created_at, a.pk),
    )[:APPLICATIONS_SHOWN]
    return {
        "overview": platform_overview(),
        "pending_applications": [
            {
                "id": a.pk,
                "role": a.role,
                "full_name": a.full_name,
                "organization_name": a.ngo_profile.organization_name
                if a.role == Role.NGO
                else None,
                "submitted_at": a.created_at,
            }
            for a in applications
        ],
        "open_content_cases": content_cases(status=CaseStatus.OPEN).count(),
    }
