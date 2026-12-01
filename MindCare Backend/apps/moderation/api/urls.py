"""URL routes for the moderation API, included under /api/v1/moderation/."""

from django.urls import path

from apps.moderation.api.views import (
    AdminReportDetailView,
    AdminReportsView,
    CommunityBansView,
    ContentCaseDetailView,
    ContentCasesView,
    DismissCaseView,
    DismissReportView,
    LiftBanView,
    RemoveAndBanView,
    RemoveCaseContentView,
    ReportCreateView,
    UpholdReportView,
)

app_name = "moderation"

urlpatterns = [
    path("reports/", ReportCreateView.as_view(), name="reports"),
    # Admin review (6.3): admins only.
    path("admin/reports/", AdminReportsView.as_view(), name="admin-reports"),
    path(
        "admin/reports/<int:report_id>/",
        AdminReportDetailView.as_view(),
        name="admin-report",
    ),
    path(
        "admin/reports/<int:report_id>/dismiss/",
        DismissReportView.as_view(),
        name="admin-report-dismiss",
    ),
    path(
        "admin/reports/<int:report_id>/uphold/",
        UpholdReportView.as_view(),
        name="admin-report-uphold",
    ),
    # Community content (6.8): admins only.
    path(
        "admin/content-cases/", ContentCasesView.as_view(), name="admin-content-cases"
    ),
    path(
        "admin/content-cases/<int:case_id>/",
        ContentCaseDetailView.as_view(),
        name="admin-content-case",
    ),
    path(
        "admin/content-cases/<int:case_id>/dismiss/",
        DismissCaseView.as_view(),
        name="admin-content-case-dismiss",
    ),
    path(
        "admin/content-cases/<int:case_id>/remove/",
        RemoveCaseContentView.as_view(),
        name="admin-content-case-remove",
    ),
    path(
        "admin/content-cases/<int:case_id>/remove-and-ban/",
        RemoveAndBanView.as_view(),
        name="admin-content-case-ban",
    ),
    path(
        "admin/community-bans/",
        CommunityBansView.as_view(),
        name="admin-community-bans",
    ),
    path(
        "admin/community-bans/<int:ban_id>/lift/",
        LiftBanView.as_view(),
        name="admin-community-ban-lift",
    ),
]
