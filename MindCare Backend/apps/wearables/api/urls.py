"""URL routes for the wearables API, included under /api/v1/wearables/."""

from django.urls import path

from apps.wearables.api import views

app_name = "wearables"

PATIENT = "psychologist/patients/<int:relationship_id>/"

urlpatterns = [
    # Patients
    path("consent/", views.ConsentView.as_view(), name="consent"),
    path("device/", views.DeviceView.as_view(), name="device"),
    path("readings/", views.ReadingsView.as_view(), name="readings"),
    path("data/", views.DataView.as_view(), name="data"),
    path("latest/", views.LatestView.as_view(), name="latest"),
    path("days/<str:day>/", views.DayView.as_view(), name="day"),
    path("summary/", views.SummaryView.as_view(), name="summary"),
    path("sleep/", views.SleepView.as_view(), name="sleep"),
    path("goals/", views.GoalsView.as_view(), name="goals"),
    path("suggestions/", views.SuggestionsView.as_view(), name="suggestions"),
    # Psychologists: a CURRENT patient, by relationship id
    path(PATIENT + "latest/", views.PsychologistLatestView.as_view(), name="p-latest"),
    path(
        PATIENT + "days/<str:day>/",
        views.PsychologistDayView.as_view(),
        name="p-day",
    ),
    path(
        PATIENT + "summary/", views.PsychologistSummaryView.as_view(), name="p-summary"
    ),
    path(PATIENT + "goals/", views.PsychologistGoalsView.as_view(), name="p-goals"),
    path(
        PATIENT + "ai-prefill/",
        views.PsychologistAiPrefillView.as_view(),
        name="p-ai-prefill",
    ),
]
