"""DRF views for the communities API (6.8). Thin: parse -> service/selector ->
serialize. Members are patients, and approved psychologists once
COMMUNITY_PSYCHOLOGISTS_ENABLED is on; admin views are under admin/."""

from django.db import transaction
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.parsers import JSONParser
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.accounts.api.admin_views import AdminAPIView
from apps.accounts.models import Role
from apps.audit.models import AuditResource
from apps.communities import selectors, services
from apps.communities.api.errors import CommunityErrorsMixin
from apps.communities.api.permissions import IsPatientOrCommunityPsychologist
from apps.communities.api.serializers import (
    ACTIVITY_SAFETY_NOTICE,
    SELF_HARM_NOTICE,
    ActivityQuerySerializer,
    ActivitySerializer,
    ActivityWriteSerializer,
    AdminApplicationDetailSerializer,
    AdminApplicationQuerySerializer,
    AdminApplicationSerializer,
    AdminCommunityQuerySerializer,
    AdminCommunitySerializer,
    ApplicationSerializer,
    ApplicationWriteSerializer,
    BlockSerializer,
    CommentSerializer,
    CommentWriteSerializer,
    CommunityQuerySerializer,
    CommunitySerializer,
    CommunityWriteSerializer,
    ContentReportResultSerializer,
    ContentReportWriteSerializer,
    MyStatusSerializer,
    PostSerializer,
    PostWriteSerializer,
    ReviewSerializer,
)
from apps.emergency.api.serializers import HelplineSerializer
from apps.emergency.selectors import helplines_for
from apps.moderation import services as moderation
from apps.moderation.models import ContentReason
from core.pagination import StandardPagination
from core.permissions import IsPatient

NOT_ALLOWED = OpenApiResponse(
    description="Not a member, not the creator, community closed, or community ban."
)
NOT_FOUND = OpenApiResponse(description="Doesn't exist or you can't see it.")
INVALID = OpenApiResponse(description="Invalid input or not possible right now.")


def _ip(request):
    return request.META.get("REMOTE_ADDR")


class _ScopedThrottle(UserRateThrottle):
    def __init__(self, scope):
        self.scope = scope
        super().__init__()


class MemberView(CommunityErrorsMixin, APIView):
    """Patients only, unless the view is a CommunityView. Reads share one limit;
    each view names its write limit. JSON only: a form post would read a missing
    `is_anonymous` as false."""

    permission_classes = [IsAuthenticated, IsPatient]
    parser_classes = [JSONParser]
    write_scope = "community_actions"

    def get_throttles(self):
        safe = self.request.method in SAFE_METHODS
        return [_ScopedThrottle("communities" if safe else self.write_scope)]

    @property
    def me(self):
        user = self.request.user
        if user.role == Role.PSYCHOLOGIST:
            return user.psychologist_profile
        return user.patient_profile

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        services.stamp_psychologist_visibility()

    def audit(self, resource, items=None):
        """Records what a psychologist was shown; nothing for a patient."""
        services.audit_psychologist_read(
            member=self.me, resource=resource, items=items, ip=_ip(self.request)
        )

    def page(self, rows, serializer_class, *, extra=None, resource=None):
        paginator = StandardPagination()
        page = paginator.paginate_queryset(rows, self.request, view=self)
        if resource in (AuditResource.COMMUNITY_POST, AuditResource.COMMUNITY_COMMENT):
            self.audit(resource, [(r.pk, r.author.patient_user_id) for r in page])
        elif resource:
            self.audit(resource)
        data = serializer_class(page, many=True, context={"viewer": self.me}).data
        response = paginator.get_paginated_response(data)
        response.data.update(extra or {})
        return response

    def one(self, obj, serializer_class, *, code=status.HTTP_200_OK):
        data = serializer_class(obj, context={"viewer": self.me}).data
        return Response(data, status=code)

    def body(self, serializer_class):
        serializer = serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def query(self, serializer_class):
        serializer = serializer_class(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class CommunityView(MemberView):
    """Also open to approved psychologists while the setting is on."""

    permission_classes = [IsAuthenticated, IsPatientOrCommunityPsychologist]


def _no_content():
    return Response(status=status.HTTP_204_NO_CONTENT)


# --- status and creator applications ----------------------------------------------


class MyStatusView(CommunityView):
    @extend_schema(
        responses={200: MyStatusSerializer},
        description="Your creator application, what you can do now, and any "
        "community ban.",
    )
    def get(self, request):
        return Response(MyStatusSerializer(selectors.my_status(self.me)).data)


class ApplicationsView(CommunityView):
    write_scope = "community_applications"

    @extend_schema(responses={200: ApplicationSerializer(many=True)})
    def get(self, request):
        return self.page(selectors.applications_of(self.me), ApplicationSerializer)

    @extend_schema(
        request=ApplicationWriteSerializer,
        responses={201: ApplicationSerializer, 400: INVALID, 403: NOT_ALLOWED},
        description="Apply to create communities. Needs a public profile.",
    )
    def post(self, request):
        application = services.apply_to_create(
            member=self.me,
            ip=_ip(request),
            **self.body(ApplicationWriteSerializer),
        )
        return self.one(application, ApplicationSerializer, code=201)


# --- communities --------------------------------------------------------------------


class CommunitiesView(CommunityView):
    write_scope = "community_manage"

    @extend_schema(
        parameters=[CommunityQuerySerializer],
        responses={200: CommunitySerializer(many=True)},
        description="Open communities; `joined=true` lists yours (closed ones "
        "included). Search by name, filter by topic.",
    )
    def get(self, request):
        rows = selectors.communities(self.me, **self.query(CommunityQuerySerializer))
        with transaction.atomic():
            return self.page(
                rows, CommunitySerializer, resource=AuditResource.COMMUNITY
            )

    @extend_schema(
        request=CommunityWriteSerializer,
        responses={201: CommunitySerializer, 400: INVALID, 403: NOT_ALLOWED},
        description="Create a community (approved creators with a public profile; "
        "at most 3 open).",
    )
    def post(self, request):
        community = services.create_community(
            member=self.me, **self.body(CommunityWriteSerializer)
        )
        return self.one(
            selectors.community_for(self.me, community.pk),
            CommunitySerializer,
            code=201,
        )


class CommunityDetailView(CommunityView):
    @extend_schema(responses={200: CommunitySerializer, 404: NOT_FOUND})
    def get(self, request, community_id):
        with transaction.atomic():
            community = selectors.community_for(self.me, community_id)
            self.audit(AuditResource.COMMUNITY, [(community.pk, None)])
            return self.one(community, CommunitySerializer)


class JoinView(CommunityView):
    write_scope = "community_membership"

    @extend_schema(
        request=None,
        responses={200: CommunitySerializer, 403: NOT_ALLOWED, 404: NOT_FOUND},
        description="Join at once. Safe to repeat.",
    )
    def post(self, request, community_id):
        services.join_community(member=self.me, community_id=community_id)
        return self.one(
            selectors.community_for(self.me, community_id), CommunitySerializer
        )


class LeaveView(CommunityView):
    write_scope = "community_membership"

    @extend_schema(request=None, responses={204: None, 400: INVALID, 404: NOT_FOUND})
    def post(self, request, community_id):
        services.leave_community(member=self.me, community_id=community_id)
        return _no_content()


class CloseView(CommunityView):
    write_scope = "community_manage"

    @extend_schema(
        request=None,
        responses={200: CommunitySerializer, 400: INVALID, 404: NOT_FOUND},
        description="Creator only, for good: read only and hidden from discovery; "
        "upcoming activities are cancelled.",
    )
    def post(self, request, community_id):
        services.close_community(member=self.me, community_id=community_id)
        return self.one(
            selectors.community_for(self.me, community_id), CommunitySerializer
        )


# --- posts and comments ----------------------------------------------------------------


class FeedView(MemberView):
    @extend_schema(
        responses={200: PostSerializer(many=True)},
        description="Newest posts from every community you belong to.",
    )
    def get(self, request):
        return self.page(selectors.feed(self.me), PostSerializer)


class CommunityPostsView(CommunityView):
    write_scope = "community_posts"

    @extend_schema(
        responses={
            200: PostSerializer(many=True),
            403: NOT_ALLOWED,
            404: NOT_FOUND,
        }
    )
    def get(self, request, community_id):
        rows = selectors.community_posts(self.me, community_id)
        with transaction.atomic():
            return self.page(
                rows, PostSerializer, resource=AuditResource.COMMUNITY_POST
            )

    @extend_schema(
        request=PostWriteSerializer,
        responses={
            201: PostSerializer,
            400: INVALID,
            403: NOT_ALLOWED,
            404: NOT_FOUND,
        },
        description="Anonymous unless `is_anonymous` is false.",
    )
    def post(self, request, community_id):
        post = services.create_post(
            member=self.me,
            community_id=community_id,
            ip=_ip(request),
            **self.body(PostWriteSerializer),
        )
        return self.one(selectors.post_for(self.me, post.pk), PostSerializer, code=201)


class PostDetailView(CommunityView):
    @extend_schema(responses={200: PostSerializer, 404: NOT_FOUND})
    def get(self, request, post_id):
        with transaction.atomic():
            post = selectors.post_for(self.me, post_id)
            self.audit(
                AuditResource.COMMUNITY_POST,
                [(post.pk, post.author.patient_user_id)],
            )
            return self.one(post, PostSerializer)

    @extend_schema(
        responses={204: None, 404: NOT_FOUND},
        description="Delete your post, or (creator) remove one in your community.",
    )
    def delete(self, request, post_id):
        services.delete_post(member=self.me, post_id=post_id, ip=_ip(request))
        return _no_content()


class PostCommentsView(CommunityView):
    write_scope = "community_comments"

    @extend_schema(
        responses={200: CommentSerializer(many=True), 404: NOT_FOUND},
        description="Oldest first.",
    )
    def get(self, request, post_id):
        rows = selectors.post_comments(self.me, post_id)
        with transaction.atomic():
            return self.page(
                rows, CommentSerializer, resource=AuditResource.COMMUNITY_COMMENT
            )

    @extend_schema(
        request=CommentWriteSerializer,
        responses={
            201: CommentSerializer,
            400: INVALID,
            403: NOT_ALLOWED,
            404: NOT_FOUND,
        },
    )
    def post(self, request, post_id):
        comment = services.create_comment(
            member=self.me,
            post_id=post_id,
            ip=_ip(request),
            **self.body(CommentWriteSerializer),
        )
        return self.one(comment, CommentSerializer, code=201)


class CommentDetailView(CommunityView):
    @extend_schema(
        responses={204: None, 404: NOT_FOUND},
        description="Delete your comment, or (creator) remove one in your community.",
    )
    def delete(self, request, comment_id):
        services.delete_comment(member=self.me, comment_id=comment_id, ip=_ip(request))
        return _no_content()


class ReactionView(MemberView):
    @extend_schema(
        request=None,
        responses={204: None, 400: INVALID, 403: NOT_ALLOWED, 404: NOT_FOUND},
        description="`kind` is heart or hug. Safe to repeat.",
    )
    def put(self, request, post_id, kind):
        services.react(member=self.me, post_id=post_id, kind=kind)
        return _no_content()

    @extend_schema(responses={204: None, 400: INVALID})
    def delete(self, request, post_id, kind):
        services.unreact(member=self.me, post_id=post_id, kind=kind)
        return _no_content()


class HidePostView(MemberView):
    @extend_schema(request=None, responses={204: None, 404: NOT_FOUND})
    def post(self, request, post_id):
        services.hide_post(member=self.me, post_id=post_id)
        return _no_content()

    @extend_schema(responses={204: None})
    def delete(self, request, post_id):
        services.unhide_post(member=self.me, post_id=post_id)
        return _no_content()


class _AuthorActionView(MemberView):
    """An action on whoever wrote a post or a comment."""

    action_name = None  # the service function (not `action`: DRF uses that)

    def act(self, **item):
        getattr(services, self.action_name)(member=self.me, **item)
        return _no_content()


class _PostAuthorView(_AuthorActionView):
    @extend_schema(request=None, responses={204: None, 400: INVALID, 404: NOT_FOUND})
    def post(self, request, post_id):
        return self.act(post_id=post_id)


class _CommentAuthorView(_AuthorActionView):
    @extend_schema(request=None, responses={204: None, 400: INVALID, 404: NOT_FOUND})
    def post(self, request, comment_id):
        return self.act(comment_id=comment_id)


class BlockPostAuthorView(_PostAuthorView):
    """Hide this author's items, as they appear on this post."""

    action_name = "block_author"


class BlockCommentAuthorView(_CommentAuthorView):
    """Hide this author's items, as they appear on this comment."""

    action_name = "block_author"


class RemovePostAuthorView(_PostAuthorView):
    """Creator only: remove this post's author from the community."""

    permission_classes = CommunityView.permission_classes
    action_name = "remove_author"


class RemoveCommentAuthorView(_CommentAuthorView):
    """Creator only: remove this comment's author from the community."""

    permission_classes = CommunityView.permission_classes
    action_name = "remove_author"


class BlocksView(MemberView):
    @extend_schema(responses={200: BlockSerializer(many=True)})
    def get(self, request):
        return self.page(selectors.blocks(self.me), BlockSerializer)


class BlockDetailView(MemberView):
    @extend_schema(responses={204: None, 404: NOT_FOUND}, description="Unblock.")
    def delete(self, request, block_id):
        services.unblock(member=self.me, block_id=block_id)
        return _no_content()


# --- activities ------------------------------------------------------------------------


class CommunityActivitiesView(CommunityView):
    write_scope = "community_manage"

    @extend_schema(
        parameters=[ActivityQuerySerializer],
        responses={
            200: ActivitySerializer(many=True),
            403: NOT_ALLOWED,
            404: NOT_FOUND,
        },
        description="Upcoming (soonest first) or past activities, with a fixed "
        "`safety_notice`.",
    )
    def get(self, request, community_id):
        past = self.query(ActivityQuerySerializer)["when"] == "past"
        rows = selectors.community_activities(self.me, community_id, past=past)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        with transaction.atomic():
            self.audit(AuditResource.COMMUNITY_ACTIVITY, [(a.pk, None) for a in page])
        cards = [
            selectors.activity_card(a, viewer=self.me, with_attendees=False)
            for a in page
        ]
        response = paginator.get_paginated_response(
            ActivitySerializer(cards, many=True).data
        )
        response.data["safety_notice"] = ACTIVITY_SAFETY_NOTICE
        return response

    @extend_schema(
        request=ActivityWriteSerializer,
        responses={
            201: ActivitySerializer,
            400: INVALID,
            403: NOT_ALLOWED,
            404: NOT_FOUND,
        },
        description="Creator only.",
    )
    def post(self, request, community_id):
        activity = services.create_activity(
            member=self.me,
            community_id=community_id,
            ip=_ip(request),
            **self.body(ActivityWriteSerializer),
        )
        return _activity_response(self.me, activity.pk, code=201)


def _activity_response(viewer, activity_id, *, code=status.HTTP_200_OK):
    card = selectors.activity_card(
        selectors.activity_for(viewer, activity_id), viewer=viewer
    )
    return Response(ActivitySerializer(card).data, status=code)


class ActivityDetailView(CommunityView):
    @extend_schema(
        responses={200: ActivitySerializer, 404: NOT_FOUND},
        description="The organiser also gets `attendees` (public names and a count "
        "of others).",
    )
    def get(self, request, activity_id):
        with transaction.atomic():
            response = _activity_response(self.me, activity_id)
            self.audit(AuditResource.COMMUNITY_ACTIVITY, [(activity_id, None)])
        return response


class CancelActivityView(CommunityView):
    write_scope = "community_manage"

    @extend_schema(
        request=None,
        responses={200: ActivitySerializer, 400: INVALID, 404: NOT_FOUND},
    )
    def post(self, request, activity_id):
        services.cancel_activity(
            member=self.me, activity_id=activity_id, ip=_ip(request)
        )
        return _activity_response(self.me, activity_id)


class SignUpView(MemberView):
    write_scope = "activity_signups"

    @extend_schema(
        request=None,
        responses={
            200: ActivitySerializer,
            400: INVALID,
            403: NOT_ALLOWED,
            404: NOT_FOUND,
        },
        description="Sign up (safe to repeat). The answer includes the meeting place.",
    )
    def post(self, request, activity_id):
        services.sign_up(member=self.me, activity_id=activity_id)
        return _activity_response(self.me, activity_id)

    @extend_schema(responses={204: None, 400: INVALID, 404: NOT_FOUND})
    def delete(self, request, activity_id):
        services.withdraw(member=self.me, activity_id=activity_id)
        return _no_content()


# --- reports -----------------------------------------------------------------------------


class ContentReportView(CommunityView):
    write_scope = "content_reports"

    @extend_schema(
        request=ContentReportWriteSerializer,
        responses={201: ContentReportResultSerializer, 400: INVALID, 404: NOT_FOUND},
        description="Report a post, comment, activity or community. Admins review "
        "it. A self-harm report also returns `safety` with helplines.",
    )
    def post(self, request):
        data = dict(self.body(ContentReportWriteSerializer))
        report = moderation.submit_content_report(
            member=self.me,
            item_id=data.pop("id"),
            ip=_ip(request),
            **data,
        )
        safety = None
        if report.reason == ContentReason.SELF_HARM:
            helplines = helplines_for(country=self.me.country)
            safety = {
                "notice": SELF_HARM_NOTICE,
                "helplines": HelplineSerializer(helplines, many=True).data,
            }
        return Response(
            {
                "id": report.pk,
                "reason": report.reason,
                "created_at": report.created_at,
                "safety": safety,
            },
            status=status.HTTP_201_CREATED,
        )


# --- admin ----------------------------------------------------------------------------


class _AdminView(CommunityErrorsMixin, AdminAPIView):
    def page(self, rows, serializer_class):
        paginator = StandardPagination()
        page = paginator.paginate_queryset(rows, self.request, view=self)
        return paginator.get_paginated_response(serializer_class(page, many=True).data)


class AdminApplicationsView(_AdminView):
    @extend_schema(
        parameters=[AdminApplicationQuerySerializer],
        responses={200: AdminApplicationSerializer(many=True)},
        description="Creator applications; `status=pending` lists the "
        "longest-waiting first.",
    )
    def get(self, request):
        query = AdminApplicationQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        rows = selectors.applications_for_admin(**query.validated_data)
        return self.page(rows, AdminApplicationSerializer)


class AdminApplicationDetailView(_AdminView):
    @extend_schema(
        responses={200: AdminApplicationDetailSerializer, 404: NOT_FOUND},
        description="Includes the applicant's story. Recorded in the access audit "
        "trail.",
    )
    def get(self, request, application_id):
        application = services.read_application_for_admin(
            admin=request.user, application_id=application_id, ip=_ip(request)
        )
        return Response(AdminApplicationDetailSerializer(application).data)


class _ReviewView(_AdminView):
    review_name = None  # the service function

    def review(self, request, application_id, **extra):
        application = getattr(services, self.review_name)(
            admin=request.user, application_id=application_id, **extra
        )
        return Response(AdminApplicationSerializer(application).data)


class ApproveApplicationView(_ReviewView):
    review_name = "approve_application"

    @extend_schema(
        request=None,
        responses={200: AdminApplicationSerializer, 400: INVALID, 404: NOT_FOUND},
    )
    def post(self, request, application_id):
        return self.review(request, application_id)


class _ReasonedReviewView(_ReviewView):
    @extend_schema(
        request=ReviewSerializer,
        responses={200: AdminApplicationSerializer, 400: INVALID, 404: NOT_FOUND},
    )
    def post(self, request, application_id):
        body = ReviewSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        return self.review(request, application_id, **body.validated_data)


class RejectApplicationView(_ReasonedReviewView):
    """Not approved; they can apply again after 30 days."""

    review_name = "reject_application"


class RevokeApplicationView(_ReasonedReviewView):
    """Take back an approval. Existing communities stay open."""

    review_name = "revoke_approval"


class AdminCommunitiesView(_AdminView):
    @extend_schema(
        parameters=[AdminCommunityQuerySerializer],
        responses={200: AdminCommunitySerializer(many=True)},
        description="Every community with counts (no posts), newest first.",
    )
    def get(self, request):
        query = AdminCommunityQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        rows = selectors.communities_for_admin(**query.validated_data)
        return self.page(rows, AdminCommunitySerializer)


class RemoveCommunityView(_AdminView):
    @extend_schema(
        request=None,
        responses={200: AdminCommunitySerializer, 404: NOT_FOUND},
        description="Hide a community from everyone and cancel its activities.",
    )
    def post(self, request, community_id):
        community = services.remove_community(
            admin=request.user, community_id=community_id
        )
        return Response(AdminCommunitySerializer(community).data)
