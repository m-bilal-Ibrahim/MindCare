"""Write-path business logic for moderation.

6.3 reports and complaints (docs/decisions.md, 2026-10-11):
- Only people who are or were in care together can report each other: a patient
  reports a psychologist they had an accepted relationship with; a psychologist
  reports a current or former patient (by relationship id). Object-level check,
  not just the role.
- The optional description is encrypted at rest, never logged, shown only to
  admins, and every write and admin read is audited (fail closed).
- Admins dismiss a report, or uphold it by deactivating the reported account
  (accounts.services.deactivate_account, which ends their relationships).
  Time-limited bans belong to community moderation (6.8).

6.8 community content (docs/decisions.md, "6.8 Community Support"):
- Every report reaches admins at once; reports about one item share a case.
  Severe reasons put a case first. Nobody else is alerted.
- Admins dismiss, remove the content, or remove it and ban the author from
  community writing for 7, 15 or 30 days. Bans lift by themselves.
- Every admin read of a case is audited (fail closed).
"""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import Role
from apps.audit.models import AuditAction, AuditResource
from apps.audit.services import record_access
from apps.communities import selectors as community_selectors
from apps.communities.actors import is_psychologist
from apps.communities import services as communities
from apps.communities.exceptions import NotFound
from apps.communities.models import (
    Activity,
    Comment,
    Community,
    Post,
    RemovedBy,
)
from apps.moderation.models import (
    BAN_DAYS,
    PRIORITY_REASONS,
    CaseStatus,
    CommunityBan,
    ContentCase,
    ContentKind,
    ContentReason,
    ContentReport,
    Report,
    ReportStatus,
)
from apps.relationships.models import CareRelationship, RelationshipStatus
from core.audit import log_admin_event
from core.exceptions import DomainValidationError

# A relationship gives standing to report only once care actually started.
REPORTABLE_STATUSES = (RelationshipStatus.ACCEPTED, RelationshipStatus.ENDED)
DUPLICATE_MESSAGE = "You already have an open report about this person."
PATIENT_STANDING_MESSAGE = (
    "You can only report a psychologist you have been in care with."
)
PSYCHOLOGIST_STANDING_MESSAGE = (
    "You can only report your own current or former patients."
)


class ReportNotFound(Exception):
    pass


def _relationship_for(reporter, *, psychologist_id, relationship_id):
    if reporter.role == Role.PATIENT:
        if not psychologist_id:
            raise DomainValidationError({"psychologist": ["This field is required."]})
        rel = (
            CareRelationship.objects.filter(
                patient__user=reporter,
                psychologist_id=psychologist_id,
                status__in=REPORTABLE_STATUSES,
            )
            .select_related("psychologist__user", "patient")
            .order_by("-requested_at", "-id")
            .first()
        )
        if rel is None:
            raise DomainValidationError({"psychologist": [PATIENT_STANDING_MESSAGE]})
        return rel, rel.psychologist.user
    if reporter.role == Role.PSYCHOLOGIST:
        if not relationship_id:
            raise DomainValidationError({"relationship": ["This field is required."]})
        rel = (
            CareRelationship.objects.filter(
                pk=relationship_id,
                psychologist__user=reporter,
                status__in=REPORTABLE_STATUSES,
            )
            .select_related("patient__user")
            .first()
        )
        if rel is None:
            raise DomainValidationError(
                {"relationship": [PSYCHOLOGIST_STANDING_MESSAGE]}
            )
        return rel, rel.patient.user
    raise PermissionError("Only patients and psychologists can submit reports.")


def submit_report(
    *,
    reporter,
    reason,
    description="",
    psychologist_id=None,
    relationship_id=None,
    ip=None,
):
    relationship, reported_user = _relationship_for(
        reporter, psychologist_id=psychologist_id, relationship_id=relationship_id
    )
    if Report.objects.filter(
        reporter=reporter, relationship=relationship, status=ReportStatus.OPEN
    ).exists():
        raise DomainValidationError({"non_field_errors": [DUPLICATE_MESSAGE]})
    try:
        with transaction.atomic():
            report = Report.objects.create(
                reporter=reporter,
                reported_user=reported_user,
                relationship=relationship,
                reason=reason,
                description=description or "",
            )
            if report.description:
                record_access(
                    actor=reporter,
                    action=AuditAction.CREATE,
                    resource_type=AuditResource.REPORT_DESCRIPTION,
                    resource_id=report.pk,
                    patient_user_id=relationship.patient.user_id,
                    ip=ip,
                )
            transaction.on_commit(
                lambda: log_admin_event(
                    event="report_submitted",
                    actor_id=reporter.pk,
                    target_user_id=reported_user.pk,
                    reason=reason,
                    ref_id=report.pk,
                )
            )
    except IntegrityError as exc:  # a concurrent duplicate hit the constraint
        raise DomainValidationError({"non_field_errors": [DUPLICATE_MESSAGE]}) from exc
    return report


def read_report_for_admin(*, admin, report_id, ip=None):
    """The full report for an admin. Reading a description is audited in the
    same transaction (fail closed)."""
    with transaction.atomic():
        report = (
            Report.objects.select_related(
                "reporter__patient_profile",
                "reporter__psychologist_profile",
                "reported_user__patient_profile",
                "reported_user__psychologist_profile",
                "relationship__patient",
            )
            .filter(pk=report_id)
            .first()
        )
        if report is None:
            raise ReportNotFound()
        if report.description:
            record_access(
                actor=admin,
                action=AuditAction.VIEW,
                resource_type=AuditResource.REPORT_DESCRIPTION,
                resource_id=report.pk,
                patient_user_id=report.relationship.patient.user_id,
                ip=ip,
            )
    return report


def _lock_open_report(report_id):
    report = Report.objects.select_for_update().filter(pk=report_id).first()
    if report is None:
        raise ReportNotFound()
    if report.status != ReportStatus.OPEN:
        raise DomainValidationError(
            {"status": ["This report has already been resolved."]}
        )
    return report


def _resolve(report, *, admin, status, when):
    report.status = status
    report.resolved_by = admin
    report.resolved_at = when
    report.save(update_fields=["status", "resolved_by", "resolved_at"])


def dismiss_report(*, admin, report_id):
    with transaction.atomic():
        report = _lock_open_report(report_id)
        _resolve(
            report, admin=admin, status=ReportStatus.DISMISSED, when=timezone.now()
        )
        transaction.on_commit(
            lambda: log_admin_event(
                event="report_dismissed",
                actor_id=admin.pk,
                target_user_id=report.reported_user_id,
                ref_id=report.pk,
            )
        )
    return report


def uphold_report(*, admin, report_id):
    """Deactivate the reported account (ending their relationships) and close
    every open report about them."""
    from apps.accounts.services import DeactivateReason, deactivate_account

    with transaction.atomic():
        report = _lock_open_report(report_id)
        target = report.reported_user
        if target.is_active:
            deactivate_account(
                admin=admin, user_id=target.pk, reason=DeactivateReason.REPORT_UPHELD
            )
        now = timezone.now()
        for open_report in Report.objects.select_for_update().filter(
            reported_user=target, status=ReportStatus.OPEN
        ):
            _resolve(open_report, admin=admin, status=ReportStatus.ACTIONED, when=now)
        transaction.on_commit(
            lambda: log_admin_event(
                event="report_actioned",
                actor_id=admin.pk,
                target_user_id=target.pk,
                ref_id=report.pk,
            )
        )
    report.refresh_from_db()
    return report


# --- community content (6.8) ---------------------------------------------------

ALREADY_REPORTED = "You've already reported this."
OWN_CONTENT = "You can't report your own content."
PSYCHOLOGISTS_REPORT_POSTS = "Psychologists can report posts."
UNKNOWN_TARGET = "Choose post, comment, activity or community."
UNKNOWN_REASON = "Choose a reason from the list."
UNKNOWN_BAN = "Choose 7, 15 or 30 days."
CASE_CLOSED = "This case has already been resolved."
BAN_OVER = "This ban is no longer active."
THREAD_LIMIT = 100


def _refuse(field, message):
    raise DomainValidationError({field: [message]})


def _locked_item(member, target, item_id):
    """The item being reported, locked so two first reports can't open two cases.
    Returns (item, community, author's user id). Only what the reporter can see."""
    mine = community_selectors.readable_community_ids(member)
    if target == ContentKind.COMMUNITY:
        community_selectors.community_for(member, item_id)
        community = (
            Community.objects.select_for_update(of=("self",))
            .select_related("creator", "creator_psychologist")
            .get(pk=item_id)
        )
        return community, community, community.creator_profile.user_id
    if target == ContentKind.ACTIVITY:
        qs = Activity.objects.select_related(
            "community__creator",
            "community__creator_psychologist",
            "organiser_psychologist",
        ).defer("description", "meeting_place")
        wanted = {"community_id__in": mine}
    else:
        model = Post if target == ContentKind.POST else Comment
        path = "community" if target == ContentKind.POST else "post__community"
        qs = model.objects.select_related(
            path, "author__patient", "author__psychologist"
        ).defer("body")
        wanted = {f"{path}_id__in": mine, "deleted_at__isnull": True}
    if is_psychologist(member):
        qs = qs.filter(community_selectors.since_psychologists())
    item = qs.select_for_update(of=("self",)).filter(pk=item_id, **wanted).first()
    if item is None:
        raise NotFound()
    if target == ContentKind.ACTIVITY:
        organiser = item.organiser_psychologist or item.community.creator_profile
        return item, item.community, organiser.user_id
    community = item.community if target == ContentKind.POST else item.post.community
    return item, community, item.author.profile.user_id


def submit_content_report(*, member, target, item_id, reason, description="", ip=None):
    if target not in ContentKind.values:
        _refuse("target", UNKNOWN_TARGET)
    if reason not in ContentReason.values:
        _refuse("reason", UNKNOWN_REASON)
    if is_psychologist(member) and target != ContentKind.POST:
        _refuse("target", PSYCHOLOGISTS_REPORT_POSTS)
    reporter = member.user
    with transaction.atomic():
        item, community, author_id = _locked_item(member, target, item_id)
        if author_id == reporter.pk:
            _refuse("non_field_errors", OWN_CONTENT)
        same_item = {"case__kind": target, f"case__{target}": item}
        if ContentReport.objects.filter(reporter=reporter, **same_item).exists():
            _refuse("non_field_errors", ALREADY_REPORTED)
        reference = {} if target == ContentKind.COMMUNITY else {target: item}
        case = ContentCase.objects.filter(
            kind=target, status=CaseStatus.OPEN, **{target: item}
        ).first()
        if case is None:
            case = ContentCase.objects.create(
                kind=target,
                community=community,
                target_user_id=author_id,
                **reference,
            )
        report = ContentReport.objects.create(
            case=case,
            reporter=reporter,
            reason=reason,
            description=description or "",
        )
        if reason in PRIORITY_REASONS and not case.is_priority:
            case.is_priority = True
            case.save(update_fields=["is_priority"])
        record_access(
            actor=reporter,
            action=AuditAction.CREATE,
            resource_type=AuditResource.COMMUNITY_REPORT,
            resource_id=report.pk,
            patient_user_id=None if is_psychologist(member) else reporter.pk,
            ip=ip,
        )
    return report


def _author(item, user_id):
    """How an admin sees who wrote something: as members do. A private identity is
    revealed only through the audited admin user page, by `user_id`."""
    if item is None:
        return None
    return {"user_id": user_id, **community_selectors.author_card(item, viewer=None)}


def _entry(item, *, show_deleted):
    """A post or comment for the admin. Deleted text is shown only for the item
    under an open case."""
    if item is None or (item.deleted_at and not show_deleted):
        return None
    return {
        "id": item.pk,
        "body": item.body,
        "created_at": item.created_at,
        "deleted": item.deleted_at is not None,
        "removed_by": item.removed_by,
        "author": _author(item, item.author.profile.user_id),
    }


def _thread(case):
    """The post and its comments around a reported post or comment."""
    related = (
        "author__patient__user",
        "author__psychologist__user",
        "author__community",
    )
    is_open = case.status == CaseStatus.OPEN
    post_id = case.post_id
    if case.kind == ContentKind.COMMENT and case.comment_id:
        post_id = (
            Comment.objects.filter(pk=case.comment_id)
            .values_list("post_id", flat=True)
            .first()
        )
    post = Post.objects.select_related(*related).filter(pk=post_id).first()
    comments = Comment.objects.select_related(*related).filter(post_id=post_id)
    shown = list(comments.filter(deleted_at__isnull=True)[:THREAD_LIMIT])
    reported = comments.filter(pk=case.comment_id).first()
    if reported and reported.pk not in {c.pk for c in shown}:
        if is_open or not reported.deleted_at:
            shown = sorted([*shown, reported], key=lambda c: (c.created_at, c.pk))
    return {
        "post": _entry(post, show_deleted=is_open and case.kind == ContentKind.POST),
        "comments": [_entry(c, show_deleted=True) for c in shown],
    }


def _content(case):
    content = {"post": None, "comments": [], "activity": None, "community": None}
    if case.kind in (ContentKind.POST, ContentKind.COMMENT):
        content.update(_thread(case))
    elif case.kind == ContentKind.ACTIVITY:
        content["activity"] = case.activity
    community = case.community
    content["community"] = community
    return content


def _case_author(case):
    """Who the case is about: as they appear on the reported post or comment,
    otherwise (an activity, a community, or erased text) under their public name."""
    model, item_id = {
        ContentKind.POST: (Post, case.post_id),
        ContentKind.COMMENT: (Comment, case.comment_id),
    }.get(case.kind, (None, None))
    if item_id is not None:
        item = (
            model.objects.select_related(
                "author__patient__user",
                "author__psychologist__user",
                "author__community",
            )
            .defer("body")
            .get(pk=item_id)
        )
        return _author(item, case.target_user_id)
    psychologist = getattr(case.target_user, "psychologist_profile", None)
    if psychologist is not None:
        name, profile = case.target_user.full_name, psychologist
    else:
        profile = case.target_user.patient_profile
        name = community_selectors.public_name(profile)
    return {
        "user_id": case.target_user_id,
        "name": name,
        "is_anonymous": False,
        "is_mine": False,
        "is_creator": case.community.is_created_by(profile),
        "is_psychologist": psychologist is not None,
    }


def read_case_for_admin(*, admin, case_id, ip=None):
    """A case with the reported content, its thread and the reports. One audit row
    per person whose writing is shown, in the same transaction (fail closed)."""
    with transaction.atomic():
        case = (
            ContentCase.objects.select_related(
                "community__creator__user",
                "community__creator_psychologist__user",
                "activity__city",
                "target_user",
            )
            .filter(pk=case_id)
            .first()
        )
        if case is None:
            raise NotFound()
        content = _content(case)
        reports = list(case.reports.all())
        entries = [e for e in [content["post"], *content["comments"]] if e]
        shown = {e["author"]["user_id"] for e in entries} | {case.target_user_id}
        shown |= {r.reporter_id for r in reports if r.description}
        for user_id in sorted(shown):
            record_access(
                actor=admin,
                action=AuditAction.VIEW,
                resource_type=AuditResource.COMMUNITY_CASE,
                resource_id=case.pk,
                patient_user_id=user_id,
                ip=ip,
            )
        history = ContentCase.objects.filter(
            target_user_id=case.target_user_id, status=CaseStatus.REMOVED
        ).exclude(pk=case.pk)
        return {
            "case": case,
            "content": content,
            "author": {
                **_case_author(case),
                "removed_before": history.count(),
                "bans_before": CommunityBan.objects.filter(
                    user_id=case.target_user_id
                ).count(),
            },
            "reports": [
                {
                    "id": r.pk,
                    "reporter_user_id": r.reporter_id,
                    "reason": r.reason,
                    "description": r.description,
                    "created_at": r.created_at,
                }
                for r in reports
            ],
        }


def _locked_case(case_id):
    case = ContentCase.objects.select_for_update().filter(pk=case_id).first()
    if case is None:
        raise NotFound()
    if case.status != CaseStatus.OPEN:
        _refuse("status", CASE_CLOSED)
    return case


def _close(case, *, admin, status, event):
    case.status = status
    case.resolved_by = admin
    case.resolved_at = timezone.now()
    case.save(update_fields=["status", "resolved_by", "resolved_at"])
    transaction.on_commit(
        lambda: log_admin_event(
            event=event,
            actor_id=admin.pk,
            target_user_id=case.target_user_id,
            ref_id=case.pk,
        )
    )


def dismiss_case(*, admin, case_id):
    with transaction.atomic():
        case = _locked_case(case_id)
        _close(
            case,
            admin=admin,
            status=CaseStatus.DISMISSED,
            event="community_case_dismissed",
        )
    return case


def _take_down(case, *, admin):
    if case.kind in (ContentKind.POST, ContentKind.COMMENT):
        model = Post if case.kind == ContentKind.POST else Comment
        item_id = case.post_id if case.kind == ContentKind.POST else case.comment_id
        # QuerySet.update: server-set values only, and the text is never loaded.
        model.objects.filter(pk=item_id, deleted_at__isnull=True).update(
            deleted_at=timezone.now(), removed_by=RemovedBy.ADMIN
        )
    elif case.kind == ContentKind.ACTIVITY:
        communities.cancel_upcoming_activities(pk=case.activity_id)
    else:
        communities.remove_community(admin=admin, community_id=case.community_id)


def remove_case_content(*, admin, case_id):
    with transaction.atomic():
        case = _locked_case(case_id)
        _take_down(case, admin=admin)
        _close(
            case,
            admin=admin,
            status=CaseStatus.REMOVED,
            event="community_content_removed",
        )
    return case


def remove_and_ban(*, admin, case_id, days, reason):
    if days not in BAN_DAYS:
        _refuse("days", UNKNOWN_BAN)
    if reason not in ContentReason.values:
        _refuse("reason", UNKNOWN_REASON)
    with transaction.atomic():
        case = remove_case_content(admin=admin, case_id=case_id)
        ban = CommunityBan.objects.create(
            user_id=case.target_user_id,
            case=case,
            reason=reason,
            days=days,
            ends_at=timezone.now() + timedelta(days=days),
            imposed_by=admin,
        )
        communities.withdraw_from_activities(user=case.target_user)
        transaction.on_commit(
            lambda: log_admin_event(
                event="community_ban_imposed",
                actor_id=admin.pk,
                target_user_id=ban.user_id,
                reason=reason,
                ref_id=ban.pk,
            )
        )
    return ban


def lift_ban(*, admin, ban_id):
    with transaction.atomic():
        ban = CommunityBan.objects.select_for_update().filter(pk=ban_id).first()
        if ban is None:
            raise NotFound()
        now = timezone.now()
        if ban.lifted_at is not None or ban.ends_at <= now:
            _refuse("status", BAN_OVER)
        ban.lifted_at = now
        ban.lifted_by = admin
        ban.save(update_fields=["lifted_at", "lifted_by"])
        transaction.on_commit(
            lambda: log_admin_event(
                event="community_ban_lifted",
                actor_id=admin.pk,
                target_user_id=ban.user_id,
                ref_id=ban.pk,
            )
        )
    return ban
