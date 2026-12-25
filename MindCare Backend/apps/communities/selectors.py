"""Read-path query logic for communities (6.8).

Every function takes the viewing patient's profile and returns only what they may
see: posts of communities they're an active member of, minus deleted items,
deactivated authors, removed communities, posts they hid and authors they blocked.
"""

from datetime import timedelta

from django.db.models import (
    Count,
    Exists,
    IntegerField,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.communities.exceptions import Forbidden, NotFound
from apps.communities.models import (
    MAX_OPEN_COMMUNITIES,
    REAPPLY_AFTER_DAYS,
    Activity,
    ActivitySignup,
    ApplicationStatus,
    Block,
    Comment,
    Community,
    CommunityStatus,
    CreatorApplication,
    HiddenPost,
    Membership,
    MembershipStatus,
    Post,
    Reaction,
    ReactionKind,
)
from apps.moderation.selectors import active_community_ban, ban_message
from apps.patients.selectors import get_patient_display_identity

JOIN_FIRST = "Join this community to see its posts."


def public_name(patient_profile):
    """A patient as any other member sees them: the one display-identity rule,
    with no viewer (real name only if the profile is public)."""
    return get_patient_display_identity(patient_profile=patient_profile, viewer=None)[
        "display_name"
    ]


# --- communities ---------------------------------------------------------------


def _memberships(viewer):
    """The viewer's active memberships in communities that still exist."""
    return Membership.objects.filter(
        patient=viewer, status=MembershipStatus.ACTIVE
    ).exclude(community__status=CommunityStatus.REMOVED)


def member_community_ids(viewer):
    return _memberships(viewer).values("community_id")


def _cards(viewer):
    mine = Membership.objects.filter(community=OuterRef("pk"), patient=viewer)
    return (
        Community.objects.exclude(status=CommunityStatus.REMOVED)
        .select_related("creator__user")
        .annotate(
            member_count=Count(
                "memberships",
                filter=Q(
                    memberships__status=MembershipStatus.ACTIVE,
                    memberships__patient__user__is_active=True,
                ),
            ),
            is_member=Exists(mine.filter(status=MembershipStatus.ACTIVE)),
            is_removed=Exists(mine.filter(status=MembershipStatus.REMOVED)),
        )
    )


def _discoverable():
    return Q(status=CommunityStatus.OPEN, creator__user__is_active=True)


def communities(viewer, *, search="", topic="", joined=False):
    """Discovery (open communities), or with `joined` the viewer's own."""
    qs = _cards(viewer)
    if joined:
        qs = qs.filter(is_member=True)
    else:
        qs = qs.filter(_discoverable(), is_removed=False)
    if search:
        qs = qs.filter(name__icontains=search)
    if topic:
        qs = qs.filter(topic=topic)
    return qs.order_by("name", "id")


def community_for(viewer, community_id):
    community = (
        _cards(viewer)
        .filter(Q(is_member=True) | (_discoverable() & Q(is_removed=False)))
        .filter(pk=community_id)
        .first()
    )
    if community is None:
        raise NotFound()
    return community


def require_member(viewer, community_id):
    """The viewer's membership; 403 for a visible community they haven't joined,
    404 otherwise."""
    membership = (
        _memberships(viewer)
        .select_related("community")
        .filter(community_id=community_id)
        .first()
    )
    if membership is None:
        community_for(viewer, community_id)  # raises NotFound if invisible
        raise Forbidden(JOIN_FIRST, code="not_a_member")
    return membership


# --- posts and comments ----------------------------------------------------------


def _without_blocked(qs, viewer):
    named = Block.objects.filter(blocker=viewer, is_anonymous=False)
    anonymous = Block.objects.filter(
        blocker=viewer,
        is_anonymous=True,
        blocked_id=OuterRef("author__patient_id"),
        community_id=OuterRef("author__community_id"),
    )
    return qs.exclude(
        is_anonymous=False, author__patient_id__in=named.values("blocked_id")
    ).exclude(Q(Exists(anonymous), is_anonymous=True))


def _visible(qs, viewer):
    qs = qs.filter(deleted_at__isnull=True, author__patient__user__is_active=True)
    return _without_blocked(qs, viewer)


def visible_posts(viewer):
    mine = member_community_ids(viewer)
    hidden = HiddenPost.objects.filter(patient=viewer).values("post_id")
    return _visible(Post.objects.filter(community_id__in=mine), viewer).exclude(
        pk__in=hidden
    )


def _count(qs):
    grouped = qs.order_by().values("post_id").annotate(n=Count("id")).values("n")
    return Coalesce(Subquery(grouped, output_field=IntegerField()), 0)


def feed(viewer):
    """Newest first, across every community the viewer belongs to, with counts and
    the viewer's own reactions (no query per post)."""
    reactions = Reaction.objects.filter(post_id=OuterRef("pk"))
    comments = _visible(Comment.objects.filter(post_id=OuterRef("pk")), viewer)
    return (
        visible_posts(viewer)
        .select_related("community", "author__patient__user", "author__community")
        .annotate(
            comment_count=_count(comments),
            hearts=_count(reactions.filter(kind=ReactionKind.HEART)),
            hugs=_count(reactions.filter(kind=ReactionKind.HUG)),
        )
        .prefetch_related(
            Prefetch(
                "reactions",
                queryset=Reaction.objects.filter(patient=viewer),
                to_attr="my_reaction_rows",
            )
        )
        .order_by("-created_at", "-id")
    )


def community_posts(viewer, community_id):
    require_member(viewer, community_id)
    return feed(viewer).filter(community_id=community_id)


def post_for(viewer, post_id):
    post = feed(viewer).filter(pk=post_id).first()
    if post is None:
        raise NotFound()
    return post


def post_comments(viewer, post_id):
    """Oldest first."""
    if not visible_posts(viewer).filter(pk=post_id).exists():
        raise NotFound()
    return (
        _visible(Comment.objects.filter(post_id=post_id), viewer)
        .select_related("author__patient__user", "author__community")
        .order_by("created_at", "id")
    )


def author_card(item, *, viewer):
    """How a post or comment's author appears. An anonymous item shows only the
    community nickname, and is never marked as the creator's (their name is
    public, so the mark would identify them)."""
    membership = item.author
    mine = viewer is not None and membership.patient_id == viewer.pk
    if item.is_anonymous:
        name, is_creator = membership.nickname, False
    else:
        name = public_name(membership.patient)
        is_creator = membership.patient_id == membership.community.creator_id
    return {
        "name": name,
        "is_anonymous": item.is_anonymous,
        "is_mine": mine,
        "is_creator": is_creator,
    }


def blocks(viewer):
    """The viewer's blocks, each described only as it appeared when blocked."""
    nickname = Membership.objects.filter(
        community_id=OuterRef("community_id"), patient_id=OuterRef("blocked_id")
    ).values("nickname")[:1]
    return (
        Block.objects.filter(blocker=viewer)
        .select_related("blocked__user", "community")
        .annotate(nickname=Subquery(nickname))
    )


def block_name(block):
    if block.is_anonymous:
        return block.nickname or ""
    return public_name(block.blocked)


# --- activities ------------------------------------------------------------------


def _activities(viewer):
    signups = ActivitySignup.objects.filter(activity_id=OuterRef("pk"))
    active = signups.filter(membership__patient__user__is_active=True)
    taken = active.order_by().values("activity_id").annotate(n=Count("id")).values("n")
    return (
        Activity.objects.filter(
            community_id__in=member_community_ids(viewer),
            community__creator__user__is_active=True,
        )
        .select_related("community", "city__country")
        .annotate(
            spots_taken=Coalesce(Subquery(taken, output_field=IntegerField()), 0),
            signed_up=Exists(signups.filter(membership__patient=viewer)),
        )
    )


def community_activities(viewer, community_id, *, past=False):
    """Upcoming soonest first; with `past`, the earlier ones newest first."""
    require_member(viewer, community_id)
    qs = _activities(viewer).filter(community_id=community_id)
    now = timezone.now()
    if past:
        return qs.filter(starts_at__lte=now).order_by("-starts_at", "-id")
    return qs.filter(starts_at__gt=now).order_by("starts_at", "id")


def activity_for(viewer, activity_id):
    activity = _activities(viewer).filter(pk=activity_id).first()
    if activity is None:
        raise NotFound()
    return activity


def _attendees(activity):
    """For the organiser: the names of people whose profiles are public; everyone
    else is only counted."""
    rows = ActivitySignup.objects.filter(
        activity=activity, membership__patient__user__is_active=True
    ).select_related("membership__patient__user")
    public = [r.membership.patient for r in rows]
    names = [public_name(p) for p in public if p.is_profile_public]
    return {"public_names": names, "private_count": len(public) - len(names)}


def activity_card(activity, *, viewer, with_attendees=True):
    """The meeting place is only for the organiser and people who signed up."""
    organiser = activity.community.creator_id == viewer.pk
    may_see_place = organiser or activity.signed_up
    return {
        "id": activity.pk,
        "community": activity.community_id,
        "activity_type": activity.activity_type,
        "title": activity.title,
        "description": activity.description,
        "meeting_place": activity.meeting_place if may_see_place else None,
        "city": activity.city,
        "starts_at": activity.starts_at,
        "spots": activity.spots,
        "spots_taken": activity.spots_taken,
        "signed_up": activity.signed_up,
        "is_organiser": organiser,
        "status": activity.status,
        "attendees": _attendees(activity) if organiser and with_attendees else None,
    }


# --- creator applications and status ----------------------------------------------


def reapply_date(application):
    """The first moment a rejected or revoked applicant may apply again."""
    return application.reviewed_at + timedelta(days=REAPPLY_AFTER_DAYS)


def applications_of(viewer):
    return CreatorApplication.objects.filter(patient=viewer).defer(
        "story", "motivation"
    )


def my_status(viewer, *, now=None):
    """What this patient can do in communities right now, and why not."""
    now = now or timezone.now()
    latest = applications_of(viewer).order_by("-created_at", "-id").first()
    status = latest.status if latest else None
    ban = active_community_ban(user=viewer.user, now=now)
    again = None
    if status in (ApplicationStatus.REJECTED, ApplicationStatus.REVOKED):
        again = reapply_date(latest) if now < reapply_date(latest) else None
    open_count = Community.objects.filter(
        creator=viewer, status=CommunityStatus.OPEN
    ).count()
    allowed = viewer.is_profile_public and ban is None
    return {
        "application": latest,
        "can_apply": allowed
        and status not in (ApplicationStatus.PENDING, ApplicationStatus.APPROVED)
        and again is None,
        "can_apply_from": again,
        "can_create": allowed
        and status == ApplicationStatus.APPROVED
        and open_count < MAX_OPEN_COMMUNITIES,
        "open_communities": open_count,
        "max_open_communities": MAX_OPEN_COMMUNITIES,
        "is_profile_public": viewer.is_profile_public,
        "ban": None
        if ban is None
        else {
            "ends_at": ban.ends_at,
            "reason": ban.reason,
            "message": ban_message(ban),
        },
    }


# --- admin ---------------------------------------------------------------------


def applications_for_admin(*, status=None):
    """Waiting applications oldest first; otherwise newest first. No text."""
    qs = CreatorApplication.objects.select_related("patient__user").defer(
        "story", "motivation"
    )
    if status:
        qs = qs.filter(status=status)
    if status == ApplicationStatus.PENDING:
        return qs.order_by("created_at", "id")
    return qs.order_by("-created_at", "-id")


def communities_for_admin(*, search="", status=None):
    qs = Community.objects.select_related("creator__user")
    if search:
        qs = qs.filter(name__icontains=search)
    if status:
        qs = qs.filter(status=status)
    return qs.order_by("-created_at", "-id")
