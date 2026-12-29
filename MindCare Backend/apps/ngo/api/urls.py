"""URL routes for the ngo API, included under /api/v1/ngo/."""

from django.urls import path

from apps.ngo.api.views import (
    AdminNGODetailView,
    AdminNGOListView,
    MyNGOProfileView,
)

app_name = "ngo"

urlpatterns = [
    path("me/", MyNGOProfileView.as_view(), name="me"),
    path("admin/ngos/", AdminNGOListView.as_view(), name="admin-ngos"),
    path("admin/ngos/<int:user_id>/", AdminNGODetailView.as_view(), name="admin-ngo"),
]
