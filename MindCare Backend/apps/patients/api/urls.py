"""URL routes for the patients API, included under /api/v1/patients/."""

from django.urls import path

from apps.patients.api.views import (
    AdminDeletionRequestsView,
    CompleteDeletionView,
    DataExportView,
    DeclineDeletionView,
    MyDeletionRequestView,
    MyMentalHealthHistoryView,
    MyPatientPhotoView,
    MyPatientProfileView,
)

app_name = "patients"

urlpatterns = [
    path("me/", MyPatientProfileView.as_view(), name="me"),
    path("me/photo/", MyPatientPhotoView.as_view(), name="me-photo"),
    path("me/history/", MyMentalHealthHistoryView.as_view(), name="me-history"),
    path("me/export/", DataExportView.as_view(), name="me-export"),
    path(
        "me/deletion-request/",
        MyDeletionRequestView.as_view(),
        name="me-deletion-request",
    ),
    path(
        "admin/deletion-requests/",
        AdminDeletionRequestsView.as_view(),
        name="admin-deletion-requests",
    ),
    path(
        "admin/deletion-requests/<int:request_id>/complete/",
        CompleteDeletionView.as_view(),
        name="admin-deletion-complete",
    ),
    path(
        "admin/deletion-requests/<int:request_id>/decline/",
        DeclineDeletionView.as_view(),
        name="admin-deletion-decline",
    ),
]
