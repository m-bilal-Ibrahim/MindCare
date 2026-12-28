"""Read-path query logic for accounts.

Views call into these functions to fetch data. Object-level ownership
filtering (e.g. scoping a psychologist's queries to their own patients)
belongs here, not just in permission classes.
"""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.db.models import Count, Prefetch, Q
from django.db.models.functions import TruncDate, TruncWeek
from django.utils import timezone
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import ApprovalStatus, Role, User
from apps.psychologists.models import PsychologistCnic


def get_user_from_refresh_token(refresh_token):
    """Decode a refresh token and look up its owning user, or None if invalid."""
    try:
        token = RefreshToken(refresh_token)
    except TokenError:
        return None
    return User.objects.filter(pk=token["user_id"]).first()


# --- Admin monitoring (6.3) ---------------------------------------------------

ADMIN_STATUS_FILTERS = {
    "active": Q(is_active=True, approval_status=ApprovalStatus.APPROVED),
    "pending": Q(approval_status=ApprovalStatus.PENDING),
    "rejected": Q(approval_status=ApprovalStatus.REJECTED),
    "deactivated": Q(is_active=False),
}
SIGNUP_WEEKS = 12
SESSION_DAYS = 30
TOP_COMMUNITIES = 5
# The platform's own day (as for the scheduled jobs), not any one user's.
PLATFORM_TIMEZONE = ZoneInfo("Asia/Karachi")


def pending_accounts(*, role):
    """Pending psychologist / NGO applications, oldest first, with profiles and
    documents loaded for the review screen."""
    return (
        User.objects.filter(role=role, approval_status=ApprovalStatus.PENDING)
        .select_related(
            "psychologist_profile__license_issuing_country",
            "psychologist_profile__country",
            "psychologist_profile__city__country",
            "ngo_profile__registration_country",
            "ngo_profile__country",
            "ngo_profile__city__country",
        )
        .prefetch_related(
            "psychologist_profile__specializations",
            "psychologist_profile__languages",
            "psychologist_profile__documents",
            # Only whether one exists: the number stays deferred, so encrypted.
            Prefetch(
                "psychologist_profile__cnic_record",
                queryset=PsychologistCnic.objects.only("id", "profile_id"),
            ),
            "ngo_profile__service_areas__country",
            "ngo_profile__service_areas__city__country",
        )
        .order_by("created_at", "id")
    )


def admin_users(*, role=None, status=None, search=None):
    """Every non-admin account for the admin Users page, newest first.

    Search never matches a patient's real name or email: patients are found by
    pseudonym only, so a search can't reveal who a private patient is.
    """
    qs = (
        User.objects.exclude(role=Role.ADMIN)
        .select_related("patient_profile", "psychologist_profile", "ngo_profile")
        .order_by("-created_at", "-id")
    )
    if role:
        qs = qs.filter(role=role)
    if status:
        qs = qs.filter(ADMIN_STATUS_FILTERS[status])
    if search:
        qs = qs.filter(
            Q(patient_profile__pseudonym__icontains=search)
            | (
                ~Q(role=Role.PATIENT)
                & (Q(full_name__icontains=search) | Q(email__icontains=search))
            )
        )
    return qs


def admin_user(*, user_id):
    return (
        User.objects.exclude(role=Role.ADMIN)
        .select_related("patient_profile", "psychologist_profile", "ngo_profile")
        .filter(pk=user_id)
        .first()
    )


RECENT_ACTION_DAYS = 30
RECENT_ACTION_LIMIT = 10


def recent_account_actions(*, now=None):
    """Accounts deactivated or rejected in the last 30 days, newest first (at most
    10). Rows only: callers show patients by their list identity (pseudonym)."""
    since = (now or timezone.now()) - timedelta(days=RECENT_ACTION_DAYS)
    base = User.objects.exclude(role=Role.ADMIN).select_related("patient_profile")
    deactivated = base.filter(is_active=False, deactivated_at__gte=since).order_by(
        "-deactivated_at"
    )[:RECENT_ACTION_LIMIT]
    rejected = base.filter(
        approval_status=ApprovalStatus.REJECTED, reviewed_at__gte=since
    ).order_by("-reviewed_at")[:RECENT_ACTION_LIMIT]
    actions = [(user, "deactivated", user.deactivated_at) for user in deactivated]
    actions += [(user, "rejected", user.reviewed_at) for user in rejected]
    actions.sort(key=lambda item: item[2], reverse=True)
    return actions[:RECENT_ACTION_LIMIT]


def admin_accounts():
    """Every admin account for the super-admin's Admins page, oldest first."""
    return (
        User.objects.filter(role=Role.ADMIN)
        .prefetch_related("admin_invites")
        .order_by("created_at", "id")
    )


def invite_status(user):
    """None for an admin with a password of their own; otherwise "pending",
    "expired" or "revoked"."""
    invites = list(user.admin_invites.all())  # newest first
    if not invites or any(i.used_at for i in invites):
        return None
    if invites[0].revoked_at:
        return "revoked"
    return "expired" if invites[0].expires_at <= timezone.now() else "pending"


def admin_psychologists(*, accepting=None, status=None, search=None, now=None):
    """Psychologists for the admin directory, with counts only: current patients
    (accepted relationships) and open requests. Never who the patients are."""
    from apps.psychologists.models import PsychologistProfile
    from apps.relationships.models import RelationshipStatus

    now = now or timezone.now()
    qs = (
        PsychologistProfile.objects.select_related("user", "country", "city")
        .prefetch_related("specializations")
        .annotate(
            current_patient_count=Count(
                "care_relationships",
                filter=Q(care_relationships__status=RelationshipStatus.ACCEPTED),
            ),
            pending_request_count=Count(
                "care_relationships",
                filter=Q(
                    care_relationships__status=RelationshipStatus.PENDING,
                    care_relationships__expires_at__gt=now,
                ),
            ),
        )
        .order_by("user__full_name", "pk")
    )
    if accepting is not None:
        qs = qs.filter(is_accepting_patients=accepting)
    if status:
        qs = qs.filter(
            **{
                f"user__{key}": value
                for key, value in ADMIN_STATUS_FILTERS[status].children
            }
        )
    if search:
        qs = qs.filter(
            Q(user__full_name__icontains=search) | Q(user__email__icontains=search)
        )
    return qs


def _sessions_per_day(days):
    """Booked sessions (confirmed, completed or missed) for each of the last
    `days` platform days, including the empty ones."""
    from apps.appointments.models import Session, SessionStatus

    today = timezone.now().astimezone(PLATFORM_TIMEZONE).date()
    first = today - timedelta(days=days - 1)
    counts = dict(
        Session.objects.filter(
            status__in=[
                SessionStatus.CONFIRMED,
                SessionStatus.COMPLETED,
                SessionStatus.NO_SHOW,
            ]
        )
        .annotate(day=TruncDate("starts_at", tzinfo=PLATFORM_TIMEZONE))
        .filter(day__gte=first, day__lte=today)
        .values("day")
        .annotate(n=Count("id"))
        .values_list("day", "n")
    )
    return [
        {"date": day.isoformat(), "sessions": counts.get(day, 0)}
        for day in (first + timedelta(days=n) for n in range(days))
    ]


def _top_communities():
    """The open circles with the most members. Names are public; counts only."""
    from apps.communities.models import Community, CommunityStatus, MembershipStatus

    return list(
        Community.objects.filter(status=CommunityStatus.OPEN)
        .annotate(
            members=Count(
                "memberships",
                filter=Q(memberships__status=MembershipStatus.ACTIVE),
            )
        )
        .order_by("-members", "name")
        .values("id", "name", "members")[:TOP_COMMUNITIES]
    )


def platform_overview(*, days=SESSION_DAYS, weeks=SIGNUP_WEEKS):
    """Counts for the admin Overview. Numbers only: no names, no health data."""
    from apps.emergency.selectors import open_sos_count
    from apps.moderation.models import Report, ReportStatus
    from apps.relationships.models import CareRelationship

    by_role = {
        row["role"]: row
        for row in User.objects.exclude(role=Role.ADMIN)
        .values("role")
        .annotate(
            total=Count("id"),
            active=Count(
                "id", filter=Q(is_active=True, approval_status=ApprovalStatus.APPROVED)
            ),
            pending=Count("id", filter=Q(approval_status=ApprovalStatus.PENDING)),
            rejected=Count("id", filter=Q(approval_status=ApprovalStatus.REJECTED)),
            deactivated=Count("id", filter=Q(is_active=False)),
        )
    }
    roles = {}
    for role in (Role.PATIENT, Role.PSYCHOLOGIST, Role.NGO):
        row = by_role.get(role, {})
        roles[role] = {
            key: row.get(key, 0)
            for key in ("total", "active", "pending", "rejected", "deactivated")
        }

    relationships = dict(
        CareRelationship.objects.values_list("status")
        .annotate(n=Count("id"))
        .values_list("status", "n")
    )

    since = timezone.now() - timedelta(weeks=weeks)
    weekly = (
        User.objects.exclude(role=Role.ADMIN)
        .filter(created_at__gte=since)
        .annotate(week=TruncWeek("created_at"))
        .values("week", "role")
        .annotate(n=Count("id"))
        .order_by("week")
    )
    signups = {}
    for row in weekly:
        week = row["week"].date().isoformat()
        signups.setdefault(
            week, {"week_start": week, "patient": 0, "psychologist": 0, "ngo": 0}
        )
        signups[week][row["role"]] = row["n"]

    return {
        "users": roles,
        "pending_approvals": {
            "psychologist": roles[Role.PSYCHOLOGIST]["pending"],
            "ngo": roles[Role.NGO]["pending"],
        },
        "relationships": relationships,
        "open_reports": Report.objects.filter(status=ReportStatus.OPEN).count(),
        "open_sos_count": open_sos_count(),
        "weekly_signups": list(signups.values()),
        "sessions_per_day": _sessions_per_day(days),
        "top_communities": _top_communities(),
        "recent_account_actions": recent_account_actions(),
    }
