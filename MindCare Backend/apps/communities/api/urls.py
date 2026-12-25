"""URL routes for the communities API, included under /api/v1/communities/."""

from django.urls import path

from apps.communities.api import views as v

app_name = "communities"

urlpatterns = [
    # Patients: status and creator applications
    path("me/", v.MyStatusView.as_view(), name="me"),
    path("applications/", v.ApplicationsView.as_view(), name="applications"),
    # Communities
    path("", v.CommunitiesView.as_view(), name="communities"),
    path("<int:community_id>/", v.CommunityDetailView.as_view(), name="community"),
    path("<int:community_id>/join/", v.JoinView.as_view(), name="join"),
    path("<int:community_id>/leave/", v.LeaveView.as_view(), name="leave"),
    path("<int:community_id>/close/", v.CloseView.as_view(), name="close"),
    # Posts, comments, reactions
    path("feed/", v.FeedView.as_view(), name="feed"),
    path(
        "<int:community_id>/posts/",
        v.CommunityPostsView.as_view(),
        name="community-posts",
    ),
    path("posts/<int:post_id>/", v.PostDetailView.as_view(), name="post"),
    path(
        "posts/<int:post_id>/comments/",
        v.PostCommentsView.as_view(),
        name="comments",
    ),
    path("comments/<int:comment_id>/", v.CommentDetailView.as_view(), name="comment"),
    path(
        "posts/<int:post_id>/reactions/<str:kind>/",
        v.ReactionView.as_view(),
        name="reaction",
    ),
    # Hide, block, remove
    path("posts/<int:post_id>/hide/", v.HidePostView.as_view(), name="hide"),
    path(
        "posts/<int:post_id>/block-author/",
        v.BlockPostAuthorView.as_view(),
        name="block-post-author",
    ),
    path(
        "comments/<int:comment_id>/block-author/",
        v.BlockCommentAuthorView.as_view(),
        name="block-comment-author",
    ),
    path(
        "posts/<int:post_id>/remove-author/",
        v.RemovePostAuthorView.as_view(),
        name="remove-post-author",
    ),
    path(
        "comments/<int:comment_id>/remove-author/",
        v.RemoveCommentAuthorView.as_view(),
        name="remove-comment-author",
    ),
    path("blocks/", v.BlocksView.as_view(), name="blocks"),
    path("blocks/<int:block_id>/", v.BlockDetailView.as_view(), name="block"),
    # Activities
    path(
        "<int:community_id>/activities/",
        v.CommunityActivitiesView.as_view(),
        name="community-activities",
    ),
    path(
        "activities/<int:activity_id>/",
        v.ActivityDetailView.as_view(),
        name="activity",
    ),
    path(
        "activities/<int:activity_id>/cancel/",
        v.CancelActivityView.as_view(),
        name="activity-cancel",
    ),
    path(
        "activities/<int:activity_id>/signup/",
        v.SignUpView.as_view(),
        name="activity-signup",
    ),
    # Reports
    path("reports/", v.ContentReportView.as_view(), name="content-reports"),
    # Admins
    path(
        "admin/applications/",
        v.AdminApplicationsView.as_view(),
        name="admin-applications",
    ),
    path(
        "admin/applications/<int:application_id>/",
        v.AdminApplicationDetailView.as_view(),
        name="admin-application",
    ),
    path(
        "admin/applications/<int:application_id>/approve/",
        v.ApproveApplicationView.as_view(),
        name="admin-application-approve",
    ),
    path(
        "admin/applications/<int:application_id>/reject/",
        v.RejectApplicationView.as_view(),
        name="admin-application-reject",
    ),
    path(
        "admin/applications/<int:application_id>/revoke/",
        v.RevokeApplicationView.as_view(),
        name="admin-application-revoke",
    ),
    path(
        "admin/communities/",
        v.AdminCommunitiesView.as_view(),
        name="admin-communities",
    ),
    path(
        "admin/communities/<int:community_id>/remove/",
        v.RemoveCommunityView.as_view(),
        name="admin-community-remove",
    ),
]
