"""URL routes for the rewards API, included under /api/v1/rewards/."""

from django.urls import path

from apps.rewards.api import views

app_name = "rewards"

urlpatterns = [
    path("me/", views.SummaryView.as_view(), name="summary"),
    path("me/levels/", views.LevelsView.as_view(), name="levels"),
    path("me/history/", views.HistoryView.as_view(), name="history"),
    path("me/badges/", views.BadgesView.as_view(), name="badges"),
    path("me/vouchers/", views.VouchersView.as_view(), name="vouchers"),
    path("me/settings/", views.SettingsView.as_view(), name="settings"),
    path(
        "me/wellness/<int:item_id>/done/",
        views.WellnessDoneView.as_view(),
        name="wellness-done",
    ),
]
