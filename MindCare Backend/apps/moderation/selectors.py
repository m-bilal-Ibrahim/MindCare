"""Read-path query logic for moderation."""

from django.db.models import Count, Prefetch
from django.utils import timezone

from apps.moderation.models import (
    CaseStatus,
    CommunityBan,
    ContentCase,
    ContentReport,
    Report,
    ReportStatus,
)

_PARTIES = (
    "reporter__patient_profile",
    "reporter__psychologist_profile",
    "reported_user__patient_profile",
    "reported_user__psychologist_profile",
)


def reports_by(*, reporter):
    """A reporter's own reports (only status comes back to them)."""
    return Report.objects.filter(reporter=reporter)


def reports_for_admin(*, status=None):
    """Open reports oldest first (the longest-waiting is handled first); any other
    filter, or no filter, newest first."""
    qs = Report.objects.select_related(*_PARTIES)
    if status:
        qs = qs.filter(status=status)
    if status == ReportStatus.OPEN:
        return qs.order_by("created_at", "id")
    return qs.order_by("-created_at", "-id")


# --- community bans (6.8) ------------------------------------------------------


def active_community_ban(*, user, now=None):
    """The ban currently pausing this person's community posting (the one that
    ends last), or None. Bans lift by themselves: nothing has to run."""
    return (
        CommunityBan.objects.filter(
            user=user, lifted_at__isnull=True, ends_at__gt=now or timezone.now()
        )
        .order_by("-ends_at", "-id")
        .first()
    )


def ban_message(ban):
    return (
        f"Your community posting is paused until {ban.ends_at.date().isoformat()}. "
        f"Reason: {ban.get_reason_display()}."
    )


def active_bans(*, now=None):
    """Bans in force now, the one ending soonest first."""
    return (
        CommunityBan.objects.filter(
            lifted_at__isnull=True, ends_at__gt=now or timezone.now()
        )
        .select_related("user__patient_profile__user", "user__psychologist_profile")
        .order_by("ends_at", "id")
    )


# --- community content cases (6.8) ---------------------------------------------


def content_cases(*, status=None):
    """The admin queue. Open cases: severe reasons first, then the most reported,
    then the longest waiting. Otherwise newest first. No content is included."""
    qs = (
        ContentCase.objects.select_related("community")
        .annotate(report_count=Count("reports"))
        .prefetch_related(
            Prefetch(
                "reports",
                queryset=ContentReport.objects.defer("description"),
                to_attr="report_rows",
            )
        )
    )
    if status:
        qs = qs.filter(status=status)
    if status == CaseStatus.OPEN:
        return qs.order_by("-is_priority", "-report_count", "created_at", "id")
    return qs.order_by("-created_at", "-id")
