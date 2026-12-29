"""Read-path query logic for communities (6.8).

Every function takes the viewer's profile (patient or psychologist) and returns
only what they may see. Patients: posts of communities they're an active member
of, minus deleted items, deactivated authors, removed communities, posts they hid
and authors they blocked. Psychologists: every community that isn't removed (no
join needed), except ones whose creator removed them; patients appear to them
only as community nicknames, and nothing written before the community's
`psychologists_visible_since` exists for them.
"""

from datetime import timedelta

from django.conf import settings
from django.db.models import (
    Count,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.communities.actors import (
    active_creator,
    active_person,
    created_by,
    is_psychologist,
    own,
    usable_psychologist,
)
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
from apps.moderation.models import CaseStatus, ContentCase
from apps.moderation.selectors import active_community_ban, ban_message
from apps.patients.selectors import get_patient_display_identity

JOIN_FIRST = "Join this community to see its posts."

# Shown to everyone, before and after psychologists are let in, so patients are
# told first (docs/decisions.md, "Psychologists in the community").
PSYCHOLOGISTS_COMING = (
    "Soon, verified psychologists will be able to read and answer new posts here. "
    "They won't see earlier ones. They'll see your community nickname, never your "
    "name."
)
PSYCHOLOGISTS_HERE = (
    "Verified psychologists can read and answer newer posts here, not ones written "
    "before they were let in. They see your community nickname, never your name."
)


def psychologists_notice():
    if settings.COMMUNITY_PSYCHOLOGISTS_ENABLED:
        return PSYCHOLOGISTS_HERE
    return PSYCHOLOGISTS_COMING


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
        status=MembershipStatus.ACTIVE, **own(viewer)
    ).exclude(community__status=CommunityStatus.REMOVED)


def member_community_ids(viewer):
    return _memberships(viewer).values("community_id")


def readable_community_ids(viewer):
    """Whose posts and activities the viewer may read."""
    if not is_psychologist(viewer):
        return member_community_ids(viewer)
    removed = Membership.objects.filter(
        status=MembershipStatus.REMOVED, psychologist=viewer
    )
    return (
        Community.objects.exclude(status=CommunityStatus.REMOVED)
        .exclude(pk__in=removed.values("community_id"))
        .values("pk")
    )


def since_psychologists(community="community__"):
    """Filter for what a psychologist may see: only what was written once members
    were told. No time recorded yet matches nothing."""
    return Q(created_at__gte=F(f"{community}psychologists_visible_since"))


def _cards(viewer):
    mine = Membership.objects.filter(community=OuterRef("pk"), **own(viewer))
    creator_nickname = Membership.objects.filter(
        community=OuterRef("pk"), patient_id=OuterRef("creator_id")
    ).values("nickname")[:1]
    members = (
        Membership.objects.filter(
            active_person(), community=OuterRef("pk"), status=MembershipStatus.ACTIVE
        )
        .order_by()
        .values("community_id")
        .annotate(n=Count("id"))
        .values("n")
    )
    return (
        Community.objects.exclude(status=CommunityStatus.REMOVED)
        .select_related("creator__user", "creator_psychologist__user")
        .annotate(
            member_count=Coalesce(Subquery(members, output_field=IntegerField()), 0),
            is_member=Exists(mine.filter(status=MembershipStatus.ACTIVE)),
            is_removed=Exists(mine.filter(status=MembershipStatus.REMOVED)),
            creator_nickname=Subquery(creator_nickname),
        )
    )


def _discoverable():
    return Q(status=CommunityStatus.OPEN) & active_creator()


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
    if is_psychologist(viewer):
        visible = Q(is_removed=False)
    else:
        visible = Q(is_member=True) | (_discoverable() & Q(is_removed=False))
    community = _cards(viewer).filter(visible).filter(pk=community_id).first()
    if community is None:
        raise NotFound()
    return community


def creator_name(community, *, viewer):
    """A patient creator is only their community nickname to a psychologist."""
    if community.creator_psychologist_id:
        return community.creator_psychologist.user.full_name
    if viewer is not None and is_psychologist(viewer):
        return community.creator_nickname or "Member"
    return public_name(community.creator)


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


def require_reader(viewer, community_id):
    """Members read; psychologists read without joining."""
    if not is_psychologist(viewer):
        require_member(viewer, community_id)
    elif not readable_community_ids(viewer).filter(pk=community_id).exists():
        raise NotFound()


# --- posts and comments ----------------------------------------------------------


def _without_blocked(qs, viewer):
    if is_psychologist(viewer):
        return qs  # blocking is a patient's tool
    mine = Block.objects.filter(blocker=viewer, is_anonymous=False)
    named = mine.filter(blocked__isnull=False)
    psychologists = mine.filter(blocked_psychologist__isnull=False)
    anonymous = Block.objects.filter(
        blocker=viewer,
        is_anonymous=True,
        blocked_id=OuterRef("author__patient_id"),
        community_id=OuterRef("author__community_id"),
    )
    return (
        qs.exclude(
            is_anonymous=False, author__patient_id__in=named.values("blocked_id")
        )
        .exclude(
            author__psychologist_id__in=psychologists.values("blocked_psychologist_id")
        )
        .exclude(Q(Exists(anonymous), is_anonymous=True))
    )


def _visible(qs, viewer):
    qs = qs.filter(active_person("author__"), deleted_at__isnull=True)
    return _without_blocked(qs, viewer)


def visible_posts(viewer):
    qs = _visible(
        Post.objects.filter(community_id__in=readable_community_ids(viewer)), viewer
    )
    if is_psychologist(viewer):
        # Comments and reactions hang off a post, so they're covered too.
        return qs.filter(since_psychologists())
    hidden = HiddenPost.objects.filter(patient=viewer).values("post_id")
    return qs.exclude(pk__in=hidden)


def _count(qs):
    grouped = qs.order_by().values("post_id").annotate(n=Count("id")).values("n")
    return Coalesce(Subquery(grouped, output_field=IntegerField()), 0)


def feed(viewer):
    """Newest first, across every community the viewer can read, with counts and
    the viewer's own reactions (no query per post)."""
    reactions = Reaction.objects.filter(post_id=OuterRef("pk"))
    comments = _visible(Comment.objects.filter(post_id=OuterRef("pk")), viewer)
    mine = (
        Reaction.objects.none()
        if is_psychologist(viewer)
        else Reaction.objects.filter(patient=viewer)
    )
    return (
        visible_posts(viewer)
        .select_related(
            "community", "author__patient__user", "author__psychologist__user"
        )
        .select_related("author__community")
        .annotate(
            comment_count=_count(comments),
            hearts=_count(reactions.filter(kind=ReactionKind.HEART)),
            hugs=_count(reactions.filter(kind=ReactionKind.HUG)),
        )
        .prefetch_related(
            Prefetch(
                "reactions",
                queryset=mine,
                to_attr="my_reaction_rows",
            )
        )
        .order_by("-created_at", "-id")
    )


def community_posts(viewer, community_id):
    require_reader(viewer, community_id)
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
        .select_related(
            "author__patient__user",
            "author__psychologist__user",
            "author__community",
        )
        .order_by("created_at", "id")
    )


def author_card(item, *, viewer):
    """How a post or comment's author appears. A psychologist is always their real
    name. A patient's anonymous item shows only the community nickname, and is
    never marked as the creator's (their name is public, so the mark would
    identify them). To a psychologist every patient item is anonymous."""
    membership = item.author
    mine = viewer is not None and membership.is_of(viewer)
    anonymous = not membership.psychologist_id and (
        item.is_anonymous or (viewer is not None and is_psychologist(viewer))
    )
    if membership.psychologist_id:
        name = membership.psychologist.user.full_name
        is_creator = (
            membership.psychologist_id == membership.community.creator_psychologist_id
        )
    elif anonymous:
        name, is_creator = membership.nickname, False
    else:
        name = public_name(membership.patient)
        is_creator = membership.patient_id == membership.community.creator_id
    return {
        "name": name,
        "is_anonymous": anonymous,
        "is_mine": mine,
        "is_creator": is_creator,
        "is_psychologist": bool(membership.psychologist_id),
    }


def blocks(viewer):
    """The viewer's blocks, each described only as it appeared when blocked."""
    nickname = Membership.objects.filter(
        community_id=OuterRef("community_id"), patient_id=OuterRef("blocked_id")
    ).values("nickname")[:1]
    return (
        Block.objects.filter(blocker=viewer)
        .select_related("blocked__user", "blocked_psychologist__user", "community")
        .annotate(nickname=Subquery(nickname))
    )


def block_name(block):
    if block.blocked_psychologist_id:
        return block.blocked_psychologist.user.full_name
    if block.is_anonymous:
        return block.nickname or ""
    return public_name(block.blocked)


# --- activities ------------------------------------------------------------------


def _activities(viewer):
    signups = ActivitySignup.objects.filter(activity_id=OuterRef("pk"))
    active = signups.filter(membership__patient__user__is_active=True)
    signed = (
        signups.none()
        if is_psychologist(viewer)
        else signups.filter(membership__patient=viewer)
    )
    taken = active.order_by().values("activity_id").annotate(n=Count("id")).values("n")
    qs = Activity.objects.all()
    if is_psychologist(viewer):
        qs = qs.filter(since_psychologists())
    return (
        qs.filter(
            active_creator("community__"),
            Q(organiser_psychologist__isnull=True)
            | usable_psychologist("organiser_psychologist"),
            community_id__in=readable_community_ids(viewer),
        )
        .select_related("community", "city__country", "organiser_psychologist__user")
        .annotate(
            spots_taken=Coalesce(Subquery(taken, output_field=IntegerField()), 0),
            signed_up=Exists(signed),
        )
    )


def community_activities(viewer, community_id, *, past=False):
    """Upcoming soonest first; with `past`, the earlier ones newest first."""
    require_reader(viewer, community_id)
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


def _attendees(activity, *, viewer):
    """For the organiser: the names of people whose profiles are public; everyone
    else is only counted. A psychologist gets the count alone."""
    rows = ActivitySignup.objects.filter(
        activity=activity, membership__patient__user__is_active=True
    ).select_related("membership__patient__user")
    public = [r.membership.patient for r in rows]
    if is_psychologist(viewer):
        return {"public_names": [], "private_count": len(public)}
    names = [public_name(p) for p in public if p.is_profile_public]
    return {"public_names": names, "private_count": len(public) - len(names)}


def activity_card(activity, *, viewer, with_attendees=True):
    """The meeting place is only for the organiser and people who signed up."""
    organiser = activity.is_organised_by(viewer)
    psychologist = activity.organiser_psychologist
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
        "attendees": (
            _attendees(activity, viewer=viewer)
            if organiser and with_attendees
            else None
        ),
        "organiser_is_psychologist": psychologist is not None,
        "organiser_name": psychologist.user.full_name if psychologist else None,
    }


# --- creator applications and status ----------------------------------------------


def reapply_date(application):
    """The first moment a rejected or revoked applicant may apply again."""
    return application.reviewed_at + timedelta(days=REAPPLY_AFTER_DAYS)


def applications_of(viewer):
    return CreatorApplication.objects.filter(**own(viewer)).defer("story", "motivation")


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
        status=CommunityStatus.OPEN, **created_by(viewer)
    ).count()
    # A psychologist is always named, so needs no public profile.
    allowed = (is_psychologist(viewer) or viewer.is_profile_public) and ban is None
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
    qs = CreatorApplication.objects.select_related(
        "patient__user", "psychologist__user"
    ).defer("story", "motivation")
    if status:
        qs = qs.filter(status=status)
    if status == ApplicationStatus.PENDING:
        return qs.order_by("created_at", "id")
    return qs.order_by("-created_at", "-id")


def _per_community(qs, path="community_id"):
    grouped = (
        qs.filter(**{path: OuterRef("pk")})
        .order_by()
        .values(path)
        .annotate(n=Count("id"))
        .values("n")
    )
    return Coalesce(Subquery(grouped, output_field=IntegerField()), 0)


def communities_for_admin(*, search="", status=None):
    """Cards with counts only; posts are read through moderation cases."""
    qs = Community.objects.select_related(
        "creator__user", "creator_psychologist__user"
    ).annotate(
        member_count=_per_community(
            Membership.objects.filter(active_person(), status=MembershipStatus.ACTIVE)
        ),
        post_count=_per_community(Post.objects.filter(deleted_at__isnull=True)),
        comment_count=_per_community(
            Comment.objects.filter(deleted_at__isnull=True), "post__community_id"
        ),
        activity_count=_per_community(Activity.objects.all()),
        open_case_count=_per_community(
            ContentCase.objects.filter(status=CaseStatus.OPEN)
        ),
    )
    if search:
        qs = qs.filter(name__icontains=search)
    if status:
        qs = qs.filter(status=status)
    return qs.order_by("-created_at", "-id")
