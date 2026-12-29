"""Write-path business logic for communities (6.8).

docs/decisions.md, "6.8 Community Support":
- `member` is a patient profile or an approved psychologist's profile
  (actors.py). Creating a community needs an admin-approved application (and, for
  a patient, a public profile); at most MAX_OPEN_COMMUNITIES open at once.
- A psychologist reads without joining, is joined on their first write, always
  writes under their real name, and every read and write is audited.
- A community ban (apps/moderation) stops applying, creating, posting, commenting,
  reacting, organising and signing up. Reading, joining, reporting and the rest of
  MindCare (therapy, SOS) are never affected.
- Application, post and comment writes and every admin read of an application are
  audited (fail closed). Nothing a person wrote is ever logged or put in an error
  or a notification.
"""

import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import ApprovalStatus
from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.communities import selectors
from apps.communities.actors import active_creator, created_by, is_psychologist, own
from apps.communities.exceptions import Forbidden, NotFound
from apps.communities.models import (
    ACTIVITY_MAX_DAYS_AHEAD,
    ACTIVITY_MIN_NOTICE_HOURS,
    MAX_OPEN_COMMUNITIES,
    PURGE_AFTER_DAYS,
    REVIEW_REASON_MAX,
    REVIEW_REASON_MIN,
    SPOTS_MAX,
    SPOTS_MIN,
    Activity,
    ActivitySignup,
    ActivityStatus,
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
    RemovedBy,
)
from apps.moderation.selectors import active_community_ban, ban_message
from apps.notifications.models import Notification, NotificationType
from apps.notifications.services import notify, notify_admins
from apps.reference.models import City
from core.audit import log_admin_event
from core.exceptions import DomainValidationError
from core.validators import (
    FreeTextValidator,
    normalize_multiline_text,
    normalize_single_line,
    run_validator,
    whole_number_message,
)

PUBLIC_TO_APPLY = (
    "Make your profile public before applying to create communities. Your real name "
    "is shown on communities you create."
)
ALREADY_PENDING = "Your application is already waiting for review."
ALREADY_APPROVED = "You're already approved to create communities."
REAPPLY_LATER = "You can apply again from {date}."
NOT_PENDING = "This application has already been reviewed."
NOT_APPROVED = "Only an approved application can be revoked."
APPLICANT_INACTIVE = "This account is deactivated."
APPROVAL_NEEDED = "An admin must approve your creator application first."
PUBLIC_TO_CREATE = "Make your profile public to create or organise."
TOO_MANY_COMMUNITIES = (
    f"You can run at most {MAX_OPEN_COMMUNITIES} open communities. Close one first."
)
NAME_TAKEN = "A community with this name already exists."
REMOVED_MEMBER = "You were removed from this community and can't rejoin."
OWNER_CANNOT_LEAVE = "You created this community. Close it instead of leaving."
ALREADY_CLOSED = "This community is already closed."
CLOSED_READ_ONLY = "This community is closed: you can read it but not add to it."
PUBLIC_TO_NAME = "Make your profile public to post under your real name."
ALWAYS_NAMED = "Psychologists always post under their real name."
CANNOT_BLOCK_SELF = "You can't block yourself."
CANNOT_REMOVE_SELF = "You can't remove yourself."
UNKNOWN_REACTION = "Choose heart or hug."
ONLY_CREATOR = "Only the community's creator can organise activities."
CHOOSE_CITY = "Choose a city from the list."
BAD_TIME = (
    f"Choose a time at least {ACTIVITY_MIN_NOTICE_HOURS} hour from now and no more "
    f"than {ACTIVITY_MAX_DAYS_AHEAD} days ahead."
)
ACTIVITY_FULL = "This activity is full."
ACTIVITY_CANCELLED = "This activity was cancelled."
ACTIVITY_STARTED = "This activity has already started."
ORGANISER_SIGNUP = "You're organising this activity."


def require_not_banned(member):
    ban = active_community_ban(user=member.user)
    if ban is not None:
        raise Forbidden(ban_message(ban), code="community_banned")


def _lock_profile(member):
    """Serialises one person's writes so a limit can't be passed twice at once."""
    type(member).objects.select_for_update().filter(pk=member.pk).first()


def _audit(actor, action, resource_type, resource_id, patient_user_id, ip):
    record_access(
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_user_id=patient_user_id,
        ip=ip,
    )


def _subject(member):
    """The audit row's patient_user_id: only ever a patient."""
    return None if is_psychologist(member) else member.user_id


def audit_psychologist_read(*, member, resource, items=None, ip=None):
    """One row per post, comment or activity a psychologist was shown, naming the
    patient who wrote it; one row for a list of communities. Call in the same
    transaction as the read (fail closed). Patients' own reads aren't audited."""
    if not is_psychologist(member):
        return
    for resource_id, patient_user_id in [("", None)] if items is None else items:
        _audit(
            member.user,
            AuditAction.VIEW,
            resource,
            resource_id,
            patient_user_id,
            ip,
        )


def stamp_psychologist_visibility():
    """Records, once per community, when psychologists could first read it."""
    if settings.COMMUNITY_PSYCHOLOGISTS_ENABLED:
        Community.objects.filter(psychologists_visible_since__isnull=True).update(
            psychologists_visible_since=timezone.now()
        )


def _log(event, *, admin, target_user_id, ref_id, reason=None):
    transaction.on_commit(
        lambda: log_admin_event(
            event=event,
            actor_id=admin.pk,
            target_user_id=target_user_id,
            reason=reason,
            ref_id=ref_id,
        )
    )


# --- creator applications -----------------------------------------------------


def is_approved_creator(member):
    return CreatorApplication.objects.filter(
        status=ApplicationStatus.APPROVED, **own(member)
    ).exists()


def apply_to_create(*, member, story, motivation, ip=None, now=None):
    now = now or timezone.now()
    require_not_banned(member)
    try:
        with transaction.atomic():
            _lock_profile(member)
            if not is_psychologist(member) and not member.is_profile_public:
                _refuse(PUBLIC_TO_APPLY)
            latest = (
                CreatorApplication.objects.filter(**own(member))
                .defer("story", "motivation")
                .order_by("-created_at", "-id")
                .first()
            )
            if latest is not None:
                if latest.status == ApplicationStatus.PENDING:
                    _refuse(ALREADY_PENDING)
                if latest.status == ApplicationStatus.APPROVED:
                    _refuse(ALREADY_APPROVED)
                again = selectors.reapply_date(latest)
                if now < again:
                    _refuse(REAPPLY_LATER.format(date=again.date().isoformat()))
            application = CreatorApplication.objects.create(
                story=story, motivation=motivation, **own(member)
            )
            _audit(
                member.user,
                AuditAction.CREATE,
                AuditResource.COMMUNITY_APPLICATION,
                application.pk,
                _subject(member),
                ip,
            )
            notify_admins(
                type=NotificationType.COMMUNITY_APPLICATION_SUBMITTED,
                target_id=application.pk,
            )
    except IntegrityError as exc:  # a concurrent duplicate hit the constraint
        raise DomainValidationError({"non_field_errors": [ALREADY_PENDING]}) from exc
    return application


def _refuse(message, field="non_field_errors"):
    raise DomainValidationError({field: [message]})


def read_application_for_admin(*, admin, application_id, ip=None):
    with transaction.atomic():
        application = (
            CreatorApplication.objects.select_related(
                "patient__user", "psychologist__user"
            )
            .filter(pk=application_id)
            .first()
        )
        if application is None:
            raise NotFound()
        _audit(
            admin,
            AuditAction.VIEW,
            AuditResource.COMMUNITY_APPLICATION,
            application.pk,
            _subject(application.applicant),
            ip,
        )
    return application


def _locked_application(application_id):
    # The encrypted text is never needed for a decision.
    application = (
        CreatorApplication.objects.select_for_update(of=("self",))
        .select_related("patient__user", "psychologist__user")
        .defer("story", "motivation")
        .filter(pk=application_id)
        .first()
    )
    if application is None:
        raise NotFound()
    return application


def _clean_reason(reason):
    reason = normalize_multiline_text(reason or "")
    if reason:
        run_validator(
            FreeTextValidator("Reason", REVIEW_REASON_MIN, REVIEW_REASON_MAX),
            reason,
            field="reason",
        )
    return reason


def _review(*, admin, application_id, status, reason, needs, wrong, event, kind):
    reason = _clean_reason(reason)
    with transaction.atomic():
        application = _locked_application(application_id)
        if application.status != needs:
            _refuse(wrong, "status")
        user = application.applicant.user
        if status == ApplicationStatus.APPROVED and not user.is_active:
            _refuse(APPLICANT_INACTIVE, "status")
        application.status = status
        application.review_reason = reason
        application.reviewed_by = admin
        application.reviewed_at = timezone.now()
        application.save(
            update_fields=["status", "review_reason", "reviewed_by", "reviewed_at"]
        )
        notify(recipients=[user], type=kind, target_id=application.pk)
        _log(event, admin=admin, target_user_id=user.pk, ref_id=application.pk)
    return application


def approve_application(*, admin, application_id):
    return _review(
        admin=admin,
        application_id=application_id,
        status=ApplicationStatus.APPROVED,
        reason="",
        needs=ApplicationStatus.PENDING,
        wrong=NOT_PENDING,
        event="community_application_approved",
        kind=NotificationType.COMMUNITY_APPLICATION_APPROVED,
    )


def reject_application(*, admin, application_id, reason=""):
    return _review(
        admin=admin,
        application_id=application_id,
        status=ApplicationStatus.REJECTED,
        reason=reason,
        needs=ApplicationStatus.PENDING,
        wrong=NOT_PENDING,
        event="community_application_rejected",
        kind=NotificationType.COMMUNITY_APPLICATION_REJECTED,
    )


def revoke_approval(*, admin, application_id, reason=""):
    return _review(
        admin=admin,
        application_id=application_id,
        status=ApplicationStatus.REVOKED,
        reason=reason,
        needs=ApplicationStatus.APPROVED,
        wrong=NOT_APPROVED,
        event="community_approval_revoked",
        kind=NotificationType.COMMUNITY_APPROVAL_REVOKED,
    )


# --- communities and membership ------------------------------------------------


def require_creator_rights(member):
    """What creating a community or organising an activity needs."""
    require_not_banned(member)
    if not is_approved_creator(member):
        raise Forbidden(APPROVAL_NEEDED, code="not_a_creator")
    if not is_psychologist(member) and not member.is_profile_public:
        raise Forbidden(PUBLIC_TO_CREATE, code="profile_private")


def _new_membership(community, member):
    for _ in range(5):
        nickname = f"Member-{secrets.token_hex(3)}"
        if not Membership.objects.filter(
            community=community, nickname=nickname
        ).exists():
            return Membership.objects.create(
                community=community, nickname=nickname, **own(member)
            )
    raise RuntimeError("Couldn't generate a unique community nickname.")


def create_community(*, member, name, description, topic):
    require_creator_rights(member)
    name = normalize_single_line(name)
    try:
        with transaction.atomic():
            _lock_profile(member)
            open_count = Community.objects.filter(
                status=CommunityStatus.OPEN, **created_by(member)
            ).count()
            if open_count >= MAX_OPEN_COMMUNITIES:
                _refuse(TOO_MANY_COMMUNITIES)
            if Community.objects.filter(name__iexact=name).exists():
                _refuse(NAME_TAKEN, "name")
            community = Community.objects.create(
                name=name,
                description=description,
                topic=topic,
                psychologists_visible_since=(
                    timezone.now() if settings.COMMUNITY_PSYCHOLOGISTS_ENABLED else None
                ),
                **created_by(member),
            )
            _new_membership(community, member)
    except IntegrityError as exc:  # the same name, created at the same moment
        raise DomainValidationError({"name": [NAME_TAKEN]}) from exc
    return community


def _owned_community(member, community_id):
    community = (
        Community.objects.select_for_update()
        .filter(pk=community_id, **created_by(member))
        .exclude(status=CommunityStatus.REMOVED)
        .first()
    )
    if community is None:
        raise NotFound()
    return community


def close_community(*, member, community_id):
    """The creator closes it for good: read only, hidden from discovery."""
    with transaction.atomic():
        community = _owned_community(member, community_id)
        if community.status != CommunityStatus.OPEN:
            _refuse(ALREADY_CLOSED)
        community.status = CommunityStatus.CLOSED
        community.closed_at = timezone.now()
        community.save(update_fields=["status", "closed_at"])
        cancel_upcoming_activities(community=community)
    return community


def remove_community(*, admin, community_id):
    with transaction.atomic():
        community = (
            Community.objects.select_for_update(of=("self",))
            .select_related("creator", "creator_psychologist")
            .filter(pk=community_id)
            .first()
        )
        if community is None:
            raise NotFound()
        if community.status != CommunityStatus.REMOVED:
            community.status = CommunityStatus.REMOVED
            community.closed_at = community.closed_at or timezone.now()
            community.save(update_fields=["status", "closed_at"])
            cancel_upcoming_activities(community=community)
            _log(
                "community_removed",
                admin=admin,
                target_user_id=community.creator_profile.user_id,
                ref_id=community.pk,
            )
    return community


def _creator_is_around(community):
    creator = community.creator_profile
    if community.creator_psychologist_id:
        return creator.user.is_active and (
            creator.user.approval_status == ApprovalStatus.APPROVED
        )
    return creator.user.is_active


def join_community(*, member, community_id):
    """Instant (Q3). Joining again is a no-op; someone who left comes back under
    the same nickname."""
    with transaction.atomic():
        _lock_profile(member)
        community = Community.objects.filter(pk=community_id).first()
        if community is None or community.status == CommunityStatus.REMOVED:
            raise NotFound()
        membership = Membership.objects.filter(
            community=community, **own(member)
        ).first()
        if membership is not None:
            if membership.status == MembershipStatus.ACTIVE:
                return membership
            if membership.status == MembershipStatus.REMOVED:
                raise Forbidden(REMOVED_MEMBER, code="removed_member")
        if community.status != CommunityStatus.OPEN or not _creator_is_around(
            community
        ):
            raise NotFound()
        if membership is None:
            return _new_membership(community, member)
        membership.status = MembershipStatus.ACTIVE
        membership.save(update_fields=["status"])
    return membership


def _writer_membership(member, community_id):
    """The membership a new post, comment or activity hangs from. A patient must
    have joined; a psychologist is joined on their first write."""
    if not is_psychologist(member):
        return selectors.require_member(member, community_id)
    community = selectors.community_for(member, community_id)
    _require_open(community)
    join_community(member=member, community_id=community_id)
    return selectors.require_member(member, community_id)


def leave_community(*, member, community_id):
    with transaction.atomic():
        membership = (
            Membership.objects.select_for_update(of=("self",))
            .select_related("community")
            .filter(
                community_id=community_id,
                status=MembershipStatus.ACTIVE,
                **own(member),
            )
            .first()
        )
        if membership is None:
            raise NotFound()
        if membership.community.is_created_by(member):
            _refuse(OWNER_CANNOT_LEAVE)
        membership.status = MembershipStatus.LEFT
        membership.save(update_fields=["status"])
        _drop_upcoming_signups(membership=membership)
    return membership


# --- posts and comments ----------------------------------------------------------


def _require_open(community):
    if community.status != CommunityStatus.OPEN:
        raise Forbidden(CLOSED_READ_ONLY, code="community_closed")


def _anonymity(member, is_anonymous):
    """Not said: patients are anonymous, psychologists are named."""
    return not is_psychologist(member) if is_anonymous is None else is_anonymous


def _require_name_allowed(member, is_anonymous):
    if is_psychologist(member):
        if is_anonymous:
            _refuse(ALWAYS_NAMED, "is_anonymous")
    elif not is_anonymous and not member.is_profile_public:
        _refuse(PUBLIC_TO_NAME, "is_anonymous")


def _visible_post(member, post_id):
    post = (
        selectors.visible_posts(member)
        .select_related(
            "community", "author__patient__user", "author__psychologist__user"
        )
        .defer("body")
        .filter(pk=post_id)
        .first()
    )
    if post is None:
        raise NotFound()
    return post


def create_post(*, member, community_id, body, is_anonymous=None, ip=None):
    require_not_banned(member)
    with transaction.atomic():
        is_anonymous = _anonymity(member, is_anonymous)
        _require_name_allowed(member, is_anonymous)
        membership = _writer_membership(member, community_id)
        _require_open(membership.community)
        post = Post.objects.create(
            community=membership.community,
            author=membership,
            body=body,
            is_anonymous=is_anonymous,
        )
        _audit(
            member.user,
            AuditAction.CREATE,
            AuditResource.COMMUNITY_POST,
            post.pk,
            _subject(member),
            ip,
        )
    return post


def create_comment(*, member, post_id, body, is_anonymous=None, ip=None):
    require_not_banned(member)
    with transaction.atomic():
        post = _visible_post(member, post_id)
        _require_open(post.community)
        is_anonymous = _anonymity(member, is_anonymous)
        _require_name_allowed(member, is_anonymous)
        membership = _writer_membership(member, post.community_id)
        comment = Comment.objects.create(
            post=post, author=membership, body=body, is_anonymous=is_anonymous
        )
        _audit(
            member.user,
            AuditAction.CREATE,
            AuditResource.COMMUNITY_COMMENT,
            comment.pk,
            _subject(member),
            ip,
        )
        _notify_post_author(post, comment)
    return comment


def _blocks(patient_id, commenter, comment, post):
    mine = Block.objects.filter(blocker_id=patient_id)
    if commenter.psychologist_id:
        return mine.filter(blocked_psychologist_id=commenter.psychologist_id).exists()
    return mine.filter(
        blocked_id=commenter.patient_id,
        is_anonymous=comment.is_anonymous,
        community_id=post.community_id if comment.is_anonymous else None,
    ).exists()


def _notify_post_author(post, comment):
    """One unread notification per post, never for the author's own comment or one
    they wouldn't see."""
    owner, commenter = post.author, comment.author
    if owner.pk == commenter.pk:  # one membership per person in a community
        return
    if owner.status != MembershipStatus.ACTIVE:
        return
    if owner.patient_id and _blocks(owner.patient_id, commenter, comment, post):
        return
    recipient = owner.profile.user
    if Notification.objects.filter(
        recipient=recipient,
        type=NotificationType.COMMUNITY_COMMENT,
        target_id=post.pk,
        is_read=False,
    ).exists():
        return
    notify(
        recipients=[recipient],
        type=NotificationType.COMMUNITY_COMMENT,
        target_id=post.pk,
    )


def _soft_delete(*, model, community_path, member, item_id, resource, ip):
    """The author deletes their own item, or the creator removes one in their
    community. The text is kept PURGE_AFTER_DAYS in case of a moderation case."""
    mine = Q(**own(member, "author__"))
    as_creator = Q(**created_by(member, f"{community_path}__")) & ~Q(
        **{f"{community_path}__status": CommunityStatus.REMOVED}
    )
    with transaction.atomic():
        item = (
            model.objects.select_for_update(of=("self",))
            .select_related("author__patient__user", "author__psychologist__user")
            .defer("body")
            .filter(mine | as_creator, pk=item_id, deleted_at__isnull=True)
            .first()
        )
        if item is None:
            raise NotFound()
        is_author = item.author.is_of(member)
        item.deleted_at = timezone.now()
        item.removed_by = RemovedBy.AUTHOR if is_author else RemovedBy.CREATOR
        item.save(update_fields=["deleted_at", "removed_by"])
        _audit(
            member.user,
            AuditAction.DELETE,
            resource,
            item.pk,
            _subject(item.author.profile),
            ip,
        )


def delete_post(*, member, post_id, ip=None):
    _soft_delete(
        model=Post,
        community_path="community",
        member=member,
        item_id=post_id,
        resource=AuditResource.COMMUNITY_POST,
        ip=ip,
    )


def delete_comment(*, member, comment_id, ip=None):
    _soft_delete(
        model=Comment,
        community_path="post__community",
        member=member,
        item_id=comment_id,
        resource=AuditResource.COMMUNITY_COMMENT,
        ip=ip,
    )


# --- reactions, hiding, blocking, removing members --------------------------------


def _reaction_kind(kind):
    if kind not in ReactionKind.values:
        _refuse(UNKNOWN_REACTION, "kind")


def react(*, member, post_id, kind):
    _reaction_kind(kind)
    require_not_banned(member)
    post = _visible_post(member, post_id)
    _require_open(post.community)
    Reaction.objects.get_or_create(post=post, patient=member, kind=kind)


def unreact(*, member, post_id, kind):
    _reaction_kind(kind)
    Reaction.objects.filter(post_id=post_id, patient=member, kind=kind).delete()


def hide_post(*, member, post_id):
    if HiddenPost.objects.filter(patient=member, post_id=post_id).exists():
        return
    post = _visible_post(member, post_id)
    HiddenPost.objects.get_or_create(patient=member, post=post)


def unhide_post(*, member, post_id):
    HiddenPost.objects.filter(patient=member, post_id=post_id).delete()


def _item(post_id, comment_id, *, post_filter, comment_filter):
    """The post or comment named by exactly one of the ids, without its text."""
    if post_id is not None:
        model, item_id, wanted = Post, post_id, post_filter
    else:
        model, item_id, wanted = Comment, comment_id, comment_filter
    item = (
        model.objects.select_related(
            "author__community",
            "author__patient__user",
            "author__psychologist__user",
        )
        .defer("body")
        .filter(wanted, pk=item_id)
        .first()
    )
    if item is None:
        raise NotFound()
    return item


def block_author(*, member, post_id=None, comment_id=None):
    """Hide this author as they appeared on this item, so a block never links
    someone's anonymous and named items."""
    mine = selectors.member_community_ids(member)
    item = _item(
        post_id,
        comment_id,
        post_filter=Q(community_id__in=mine),
        comment_filter=Q(post__community_id__in=mine),
    )
    membership = item.author
    if membership.is_of(member):
        _refuse(CANNOT_BLOCK_SELF)
    if membership.psychologist_id:
        block, _ = Block.objects.get_or_create(
            blocker=member,
            blocked_psychologist=membership.psychologist,
            defaults={"is_anonymous": False},
        )
        return block
    block, _ = Block.objects.get_or_create(
        blocker=member,
        blocked=membership.patient,
        is_anonymous=item.is_anonymous,
        community=membership.community if item.is_anonymous else None,
    )
    return block


def unblock(*, member, block_id):
    deleted, _ = Block.objects.filter(pk=block_id, blocker=member).delete()
    if not deleted:
        raise NotFound()


def _drop_upcoming_signups(**filters):
    ActivitySignup.objects.filter(
        activity__starts_at__gt=timezone.now(), **filters
    ).delete()


def remove_author(*, member, post_id=None, comment_id=None):
    """The creator removes whoever wrote an item. Always silent, even if that
    person is already gone, so repeating it through another item reveals nothing."""
    owned = Q(**created_by(member, "author__community__")) & ~Q(
        author__community__status=CommunityStatus.REMOVED
    )
    with transaction.atomic():
        item = _item(post_id, comment_id, post_filter=owned, comment_filter=owned)
        membership = item.author
        if membership.is_of(member):
            _refuse(CANNOT_REMOVE_SELF)
        Membership.objects.filter(pk=membership.pk).update(
            status=MembershipStatus.REMOVED
        )
        _drop_upcoming_signups(membership=membership)
        if membership.psychologist_id:
            cancel_upcoming_activities(
                community_id=membership.community_id,
                organiser_psychologist_id=membership.psychologist_id,
            )
        # Ids only; the creator never sees the member's id (the API stays silent).
        # The actor is the creator, logged like any moderation decision.
        _log(
            "community_member_removed",
            admin=member.user,
            target_user_id=membership.profile.user_id,
            ref_id=membership.community_id,
        )


# --- activities: cancelling -----------------------------------------------------


def cancel(activity):
    """Mark one activity cancelled and tell the people who signed up. The caller
    holds the transaction and the row."""
    activity.status = ActivityStatus.CANCELLED
    activity.cancelled_at = timezone.now()
    activity.save(update_fields=["status", "cancelled_at"])
    recipients = list(
        ActivitySignup.objects.filter(
            activity=activity, membership__patient__user__is_active=True
        ).values_list("membership__patient__user_id", flat=True)
    )
    if recipients and activity.starts_at > activity.cancelled_at:
        notify(
            recipients=recipients,
            type=NotificationType.COMMUNITY_ACTIVITY_CANCELLED,
            target_id=activity.pk,
        )


def cancel_upcoming_activities(*conditions, **filters):
    with transaction.atomic():
        upcoming = (
            Activity.objects.select_for_update(of=("self",))
            .defer("description", "meeting_place")
            .filter(
                *conditions,
                status=ActivityStatus.SCHEDULED,
                starts_at__gt=timezone.now(),
                **filters,
            )
        )
        for activity in upcoming:
            cancel(activity)


def withdraw_from_activities(*, user):
    """For someone banned or deactivated: cancel what they organise and take them
    off what they signed up for."""
    with transaction.atomic():
        cancel_upcoming_activities(
            Q(
                community__creator__user=user,
                organiser_psychologist__isnull=True,
            )
            | Q(organiser_psychologist__user=user)
            | Q(community__creator_psychologist__user=user)
        )
        _drop_upcoming_signups(membership__patient__user=user)


# --- activities: organising and signing up ----------------------------------------


def create_activity(
    *,
    member,
    community_id,
    activity_type,
    title,
    description,
    meeting_place,
    city,
    starts_at,
    spots,
    ip=None,
):
    if is_psychologist(member):
        # Any approved psychologist may organise in an open community.
        community = selectors.community_for(member, community_id)
        _require_open(community)
        require_not_banned(member)
    else:
        community = selectors.require_member(member, community_id).community
        if not community.is_created_by(member):
            raise Forbidden(ONLY_CREATOR, code="not_the_creator")
        _require_open(community)
        require_creator_rights(member)
    now = timezone.now()
    earliest = now + timedelta(hours=ACTIVITY_MIN_NOTICE_HOURS)
    if not earliest <= starts_at <= now + timedelta(days=ACTIVITY_MAX_DAYS_AHEAD):
        _refuse(BAD_TIME, "starts_at")
    if not SPOTS_MIN <= spots <= SPOTS_MAX:
        _refuse(whole_number_message("Spots", SPOTS_MIN, SPOTS_MAX), "spots")
    chosen = City.objects.filter(pk=city, is_verified=True).first()
    if chosen is None:
        _refuse(CHOOSE_CITY, "city")
    with transaction.atomic():
        organiser = {}
        if is_psychologist(member):
            _writer_membership(member, community_id)
            organiser = {"organiser_psychologist": member}
        activity = Activity.objects.create(
            community=community,
            activity_type=activity_type,
            title=normalize_single_line(title),
            description=description,
            meeting_place=meeting_place,
            city=chosen,
            starts_at=starts_at,
            spots=spots,
            **organiser,
        )
        _audit(
            member.user,
            AuditAction.CREATE,
            AuditResource.COMMUNITY_ACTIVITY,
            activity.pk,
            _subject(member),
            ip,
        )
    return activity


def _locked_activity(activity_id, *conditions, **filters):
    activity = (
        Activity.objects.select_for_update(of=("self",))
        .select_related("community")
        .defer("description", "meeting_place")
        .filter(*conditions, pk=activity_id, **filters)
        .first()
    )
    if activity is None:
        raise NotFound()
    return activity


def _require_upcoming(activity):
    if activity.status != ActivityStatus.SCHEDULED:
        _refuse(ACTIVITY_CANCELLED)
    if activity.starts_at <= timezone.now():
        _refuse(ACTIVITY_STARTED)


def cancel_activity(*, member, activity_id, ip=None):
    """By whoever organised it, or the community's creator."""
    may = Q(**created_by(member, "community__"))
    if is_psychologist(member):
        may |= Q(organiser_psychologist=member)
    with transaction.atomic():
        activity = _locked_activity(
            activity_id,
            may,
            community__status__in=[CommunityStatus.OPEN, CommunityStatus.CLOSED],
        )
        _require_upcoming(activity)
        cancel(activity)
        _audit(
            member.user,
            AuditAction.UPDATE,
            AuditResource.COMMUNITY_ACTIVITY,
            activity.pk,
            _subject(member),
            ip,
        )


def _member_activity(member, activity_id):
    return _locked_activity(
        activity_id,
        active_creator("community__"),
        community_id__in=selectors.member_community_ids(member),
    )


def sign_up(*, member, activity_id):
    """The activity row is locked, so the last spot can't be taken twice."""
    require_not_banned(member)
    with transaction.atomic():
        activity = _member_activity(member, activity_id)
        if activity.is_organised_by(member):
            _refuse(ORGANISER_SIGNUP)
        _require_open(activity.community)
        _require_upcoming(activity)
        membership = selectors.require_member(member, activity.community_id)
        if ActivitySignup.objects.filter(
            activity=activity, membership=membership
        ).exists():
            return
        taken = ActivitySignup.objects.filter(
            activity=activity, membership__patient__user__is_active=True
        ).count()
        if taken >= activity.spots:
            _refuse(ACTIVITY_FULL)
        ActivitySignup.objects.create(activity=activity, membership=membership)


def withdraw(*, member, activity_id):
    with transaction.atomic():
        activity = _member_activity(member, activity_id)
        signup = ActivitySignup.objects.filter(
            activity=activity, membership__patient=member
        )
        if signup.exists():
            if activity.starts_at <= timezone.now():
                _refuse(ACTIVITY_STARTED)
            signup.delete()


# --- erasing deleted content ------------------------------------------------------


def purge_deleted_content(*, now=None):
    """Erase posts and comments deleted more than PURGE_AFTER_DAYS ago, unless a
    moderation case is open on them. Returns how many were erased directly.

    Runs in the scheduler, which has no FIELD_ENCRYPTION_KEY: `only("pk")` keeps
    the delete from loading (and decrypting) any text."""
    cutoff = (now or timezone.now()) - timedelta(days=PURGE_AFTER_DAYS)
    with transaction.atomic():
        comments = (
            Comment.objects.filter(deleted_at__lt=cutoff)
            .exclude(moderation_cases__status="open")
            .only("pk")
        )
        _, erased_comments = comments.delete()
        posts = (
            Post.objects.filter(deleted_at__lt=cutoff)
            .exclude(moderation_cases__status="open")
            .exclude(comments__moderation_cases__status="open")
            .only("pk")
        )
        _, erased_posts = posts.delete()
    return erased_comments.get("communities.Comment", 0) + erased_posts.get(
        "communities.Post", 0
    )
