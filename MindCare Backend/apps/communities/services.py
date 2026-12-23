"""Write-path business logic for communities (6.8).

docs/decisions.md, "6.8 Community Support":
- Patients only. Creating a community needs an admin-approved application and a
  public profile; at most MAX_OPEN_COMMUNITIES open at once.
- A community ban (apps/moderation) stops applying, creating, posting, commenting,
  reacting, organising and signing up. Reading, joining, reporting and the rest of
  MindCare (therapy, SOS) are never affected.
- Application, post and comment writes and every admin read of an application are
  audited (fail closed). Nothing a person wrote is ever logged or put in an error
  or a notification.
"""

import secrets
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.communities import selectors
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
from apps.patients.models import PatientProfile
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


def require_not_banned(patient_profile):
    ban = active_community_ban(user=patient_profile.user)
    if ban is not None:
        raise Forbidden(ban_message(ban), code="community_banned")


def _lock_profile(patient_profile):
    """Serialises one person's writes so a limit can't be passed twice at once."""
    PatientProfile.objects.select_for_update().filter(pk=patient_profile.pk).first()


def _audit(actor, action, resource_type, resource_id, patient_user_id, ip):
    record_access(
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_user_id=patient_user_id,
        ip=ip,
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


def is_approved_creator(patient_profile):
    return CreatorApplication.objects.filter(
        patient=patient_profile, status=ApplicationStatus.APPROVED
    ).exists()


def apply_to_create(*, patient_profile, story, motivation, ip=None, now=None):
    now = now or timezone.now()
    require_not_banned(patient_profile)
    try:
        with transaction.atomic():
            _lock_profile(patient_profile)
            if not patient_profile.is_profile_public:
                _refuse(PUBLIC_TO_APPLY)
            latest = (
                CreatorApplication.objects.filter(patient=patient_profile)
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
                patient=patient_profile, story=story, motivation=motivation
            )
            _audit(
                patient_profile.user,
                AuditAction.CREATE,
                AuditResource.COMMUNITY_APPLICATION,
                application.pk,
                patient_profile.user_id,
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
            CreatorApplication.objects.select_related("patient__user")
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
            application.patient.user_id,
            ip,
        )
    return application


def _locked_application(application_id):
    # The encrypted text is never needed for a decision.
    application = (
        CreatorApplication.objects.select_for_update(of=("self",))
        .select_related("patient__user")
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
        user = application.patient.user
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


def require_creator_rights(patient_profile):
    """What creating a community or organising an activity needs."""
    require_not_banned(patient_profile)
    if not is_approved_creator(patient_profile):
        raise Forbidden(APPROVAL_NEEDED, code="not_a_creator")
    if not patient_profile.is_profile_public:
        raise Forbidden(PUBLIC_TO_CREATE, code="profile_private")


def _new_membership(community, patient_profile):
    for _ in range(5):
        nickname = f"Member-{secrets.token_hex(3)}"
        if not Membership.objects.filter(
            community=community, nickname=nickname
        ).exists():
            return Membership.objects.create(
                community=community, patient=patient_profile, nickname=nickname
            )
    raise RuntimeError("Couldn't generate a unique community nickname.")


def create_community(*, patient_profile, name, description, topic):
    require_creator_rights(patient_profile)
    name = normalize_single_line(name)
    try:
        with transaction.atomic():
            _lock_profile(patient_profile)
            open_count = Community.objects.filter(
                creator=patient_profile, status=CommunityStatus.OPEN
            ).count()
            if open_count >= MAX_OPEN_COMMUNITIES:
                _refuse(TOO_MANY_COMMUNITIES)
            if Community.objects.filter(name__iexact=name).exists():
                _refuse(NAME_TAKEN, "name")
            community = Community.objects.create(
                creator=patient_profile,
                name=name,
                description=description,
                topic=topic,
            )
            _new_membership(community, patient_profile)
    except IntegrityError as exc:  # the same name, created at the same moment
        raise DomainValidationError({"name": [NAME_TAKEN]}) from exc
    return community


def _owned_community(patient_profile, community_id):
    community = (
        Community.objects.select_for_update()
        .filter(pk=community_id, creator=patient_profile)
        .exclude(status=CommunityStatus.REMOVED)
        .first()
    )
    if community is None:
        raise NotFound()
    return community


def close_community(*, patient_profile, community_id):
    """The creator closes it for good: read only, hidden from discovery."""
    with transaction.atomic():
        community = _owned_community(patient_profile, community_id)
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
            .select_related("creator")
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
                target_user_id=community.creator.user_id,
                ref_id=community.pk,
            )
    return community


def join_community(*, patient_profile, community_id):
    """Instant (Q3). Joining again is a no-op; someone who left comes back under
    the same nickname."""
    with transaction.atomic():
        _lock_profile(patient_profile)
        community = Community.objects.filter(pk=community_id).first()
        if community is None or community.status == CommunityStatus.REMOVED:
            raise NotFound()
        membership = Membership.objects.filter(
            community=community, patient=patient_profile
        ).first()
        if membership is not None:
            if membership.status == MembershipStatus.ACTIVE:
                return membership
            if membership.status == MembershipStatus.REMOVED:
                raise Forbidden(REMOVED_MEMBER, code="removed_member")
        if (
            community.status != CommunityStatus.OPEN
            or not community.creator.user.is_active
        ):
            raise NotFound()
        if membership is None:
            return _new_membership(community, patient_profile)
        membership.status = MembershipStatus.ACTIVE
        membership.save(update_fields=["status"])
    return membership


def leave_community(*, patient_profile, community_id):
    with transaction.atomic():
        membership = (
            Membership.objects.select_for_update(of=("self",))
            .select_related("community")
            .filter(
                community_id=community_id,
                patient=patient_profile,
                status=MembershipStatus.ACTIVE,
            )
            .first()
        )
        if membership is None:
            raise NotFound()
        if membership.community.creator_id == patient_profile.pk:
            _refuse(OWNER_CANNOT_LEAVE)
        membership.status = MembershipStatus.LEFT
        membership.save(update_fields=["status"])
        _drop_upcoming_signups(membership=membership)
    return membership


# --- posts and comments ----------------------------------------------------------


def _require_open(community):
    if community.status != CommunityStatus.OPEN:
        raise Forbidden(CLOSED_READ_ONLY, code="community_closed")


def _require_name_allowed(patient_profile, is_anonymous):
    if not is_anonymous and not patient_profile.is_profile_public:
        _refuse(PUBLIC_TO_NAME, "is_anonymous")


def _visible_post(patient_profile, post_id):
    post = (
        selectors.visible_posts(patient_profile)
        .select_related("community", "author__patient__user")
        .defer("body")
        .filter(pk=post_id)
        .first()
    )
    if post is None:
        raise NotFound()
    return post


def create_post(*, patient_profile, community_id, body, is_anonymous=True, ip=None):
    require_not_banned(patient_profile)
    with transaction.atomic():
        membership = selectors.require_member(patient_profile, community_id)
        _require_open(membership.community)
        _require_name_allowed(patient_profile, is_anonymous)
        post = Post.objects.create(
            community=membership.community,
            author=membership,
            body=body,
            is_anonymous=is_anonymous,
        )
        _audit(
            patient_profile.user,
            AuditAction.CREATE,
            AuditResource.COMMUNITY_POST,
            post.pk,
            patient_profile.user_id,
            ip,
        )
    return post


def create_comment(*, patient_profile, post_id, body, is_anonymous=True, ip=None):
    require_not_banned(patient_profile)
    with transaction.atomic():
        post = _visible_post(patient_profile, post_id)
        _require_open(post.community)
        _require_name_allowed(patient_profile, is_anonymous)
        membership = selectors.require_member(patient_profile, post.community_id)
        comment = Comment.objects.create(
            post=post, author=membership, body=body, is_anonymous=is_anonymous
        )
        _audit(
            patient_profile.user,
            AuditAction.CREATE,
            AuditResource.COMMUNITY_COMMENT,
            comment.pk,
            patient_profile.user_id,
            ip,
        )
        _notify_post_author(post, comment)
    return comment


def _notify_post_author(post, comment):
    """One unread notification per post, never for the author's own comment or one
    they wouldn't see."""
    owner, commenter = post.author, comment.author
    if owner.patient_id == commenter.patient_id:
        return
    if owner.status != MembershipStatus.ACTIVE:
        return
    if Block.objects.filter(
        blocker_id=owner.patient_id,
        blocked_id=commenter.patient_id,
        is_anonymous=comment.is_anonymous,
        community_id=post.community_id if comment.is_anonymous else None,
    ).exists():
        return
    recipient = owner.patient.user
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


def _soft_delete(*, model, community_path, patient_profile, item_id, resource, ip):
    """The author deletes their own item, or the creator removes one in their
    community. The text is kept PURGE_AFTER_DAYS in case of a moderation case."""
    mine = Q(author__patient=patient_profile)
    as_creator = Q(**{f"{community_path}__creator": patient_profile}) & ~Q(
        **{f"{community_path}__status": CommunityStatus.REMOVED}
    )
    with transaction.atomic():
        item = (
            model.objects.select_for_update(of=("self",))
            .select_related("author__patient__user")
            .defer("body")
            .filter(mine | as_creator, pk=item_id, deleted_at__isnull=True)
            .first()
        )
        if item is None:
            raise NotFound()
        own = item.author.patient_id == patient_profile.pk
        item.deleted_at = timezone.now()
        item.removed_by = RemovedBy.AUTHOR if own else RemovedBy.CREATOR
        item.save(update_fields=["deleted_at", "removed_by"])
        _audit(
            patient_profile.user,
            AuditAction.DELETE,
            resource,
            item.pk,
            item.author.patient.user_id,
            ip,
        )


def delete_post(*, patient_profile, post_id, ip=None):
    _soft_delete(
        model=Post,
        community_path="community",
        patient_profile=patient_profile,
        item_id=post_id,
        resource=AuditResource.COMMUNITY_POST,
        ip=ip,
    )


def delete_comment(*, patient_profile, comment_id, ip=None):
    _soft_delete(
        model=Comment,
        community_path="post__community",
        patient_profile=patient_profile,
        item_id=comment_id,
        resource=AuditResource.COMMUNITY_COMMENT,
        ip=ip,
    )


# --- reactions, hiding, blocking, removing members --------------------------------


def _reaction_kind(kind):
    if kind not in ReactionKind.values:
        _refuse(UNKNOWN_REACTION, "kind")


def react(*, patient_profile, post_id, kind):
    _reaction_kind(kind)
    require_not_banned(patient_profile)
    post = _visible_post(patient_profile, post_id)
    _require_open(post.community)
    Reaction.objects.get_or_create(post=post, patient=patient_profile, kind=kind)


def unreact(*, patient_profile, post_id, kind):
    _reaction_kind(kind)
    Reaction.objects.filter(
        post_id=post_id, patient=patient_profile, kind=kind
    ).delete()


def hide_post(*, patient_profile, post_id):
    if HiddenPost.objects.filter(patient=patient_profile, post_id=post_id).exists():
        return
    post = _visible_post(patient_profile, post_id)
    HiddenPost.objects.get_or_create(patient=patient_profile, post=post)


def unhide_post(*, patient_profile, post_id):
    HiddenPost.objects.filter(patient=patient_profile, post_id=post_id).delete()


def _item(post_id, comment_id, *, post_filter, comment_filter):
    """The post or comment named by exactly one of the ids, without its text."""
    if post_id is not None:
        model, item_id, wanted = Post, post_id, post_filter
    else:
        model, item_id, wanted = Comment, comment_id, comment_filter
    item = (
        model.objects.select_related("author__community", "author__patient__user")
        .defer("body")
        .filter(wanted, pk=item_id)
        .first()
    )
    if item is None:
        raise NotFound()
    return item


def block_author(*, patient_profile, post_id=None, comment_id=None):
    """Hide this author as they appeared on this item, so a block never links
    someone's anonymous and named items."""
    mine = selectors.member_community_ids(patient_profile)
    item = _item(
        post_id,
        comment_id,
        post_filter=Q(community_id__in=mine),
        comment_filter=Q(post__community_id__in=mine),
    )
    membership = item.author
    if membership.patient_id == patient_profile.pk:
        _refuse(CANNOT_BLOCK_SELF)
    block, _ = Block.objects.get_or_create(
        blocker=patient_profile,
        blocked=membership.patient,
        is_anonymous=item.is_anonymous,
        community=membership.community if item.is_anonymous else None,
    )
    return block


def unblock(*, patient_profile, block_id):
    deleted, _ = Block.objects.filter(pk=block_id, blocker=patient_profile).delete()
    if not deleted:
        raise NotFound()


def _drop_upcoming_signups(**filters):
    ActivitySignup.objects.filter(
        activity__starts_at__gt=timezone.now(), **filters
    ).delete()


def remove_author(*, patient_profile, post_id=None, comment_id=None):
    """The creator removes whoever wrote an item. Always silent, even if that
    person is already gone, so repeating it through another item reveals nothing."""
    owned = Q(author__community__creator=patient_profile) & ~Q(
        author__community__status=CommunityStatus.REMOVED
    )
    with transaction.atomic():
        item = _item(post_id, comment_id, post_filter=owned, comment_filter=owned)
        membership = item.author
        if membership.patient_id == patient_profile.pk:
            _refuse(CANNOT_REMOVE_SELF)
        Membership.objects.filter(pk=membership.pk).update(
            status=MembershipStatus.REMOVED
        )
        _drop_upcoming_signups(membership=membership)
        # Ids only; the creator never sees the member's id (the API stays silent).
        # The actor is the creator, logged like any moderation decision.
        _log(
            "community_member_removed",
            admin=patient_profile.user,
            target_user_id=membership.patient.user_id,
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


def cancel_upcoming_activities(**filters):
    with transaction.atomic():
        upcoming = (
            Activity.objects.select_for_update(of=("self",))
            .defer("description", "meeting_place")
            .filter(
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
        cancel_upcoming_activities(community__creator__user=user)
        _drop_upcoming_signups(membership__patient__user=user)


# --- activities: organising and signing up ----------------------------------------


def create_activity(
    *,
    patient_profile,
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
    membership = selectors.require_member(patient_profile, community_id)
    community = membership.community
    if community.creator_id != patient_profile.pk:
        raise Forbidden(ONLY_CREATOR, code="not_the_creator")
    _require_open(community)
    require_creator_rights(patient_profile)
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
        activity = Activity.objects.create(
            community=community,
            activity_type=activity_type,
            title=normalize_single_line(title),
            description=description,
            meeting_place=meeting_place,
            city=chosen,
            starts_at=starts_at,
            spots=spots,
        )
        _audit(
            patient_profile.user,
            AuditAction.CREATE,
            AuditResource.COMMUNITY_ACTIVITY,
            activity.pk,
            patient_profile.user_id,
            ip,
        )
    return activity


def _locked_activity(activity_id, **filters):
    activity = (
        Activity.objects.select_for_update(of=("self",))
        .select_related("community")
        .defer("description", "meeting_place")
        .filter(pk=activity_id, **filters)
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


def cancel_activity(*, patient_profile, activity_id, ip=None):
    with transaction.atomic():
        activity = _locked_activity(
            activity_id,
            community__creator=patient_profile,
            community__status__in=[CommunityStatus.OPEN, CommunityStatus.CLOSED],
        )
        _require_upcoming(activity)
        cancel(activity)
        _audit(
            patient_profile.user,
            AuditAction.UPDATE,
            AuditResource.COMMUNITY_ACTIVITY,
            activity.pk,
            patient_profile.user_id,
            ip,
        )


def _member_activity(patient_profile, activity_id):
    return _locked_activity(
        activity_id,
        community_id__in=selectors.member_community_ids(patient_profile),
        community__creator__user__is_active=True,
    )


def sign_up(*, patient_profile, activity_id):
    """The activity row is locked, so the last spot can't be taken twice."""
    require_not_banned(patient_profile)
    with transaction.atomic():
        activity = _member_activity(patient_profile, activity_id)
        if activity.community.creator_id == patient_profile.pk:
            _refuse(ORGANISER_SIGNUP)
        _require_open(activity.community)
        _require_upcoming(activity)
        membership = selectors.require_member(patient_profile, activity.community_id)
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


def withdraw(*, patient_profile, activity_id):
    with transaction.atomic():
        activity = _member_activity(patient_profile, activity_id)
        signup = ActivitySignup.objects.filter(
            activity=activity, membership__patient=patient_profile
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
