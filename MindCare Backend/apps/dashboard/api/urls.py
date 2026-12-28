from django.urls import path

from apps.dashboard.api import views

urlpatterns = [
    path("patient-home/", views.PatientHomeView.as_view()),
    path("psychologist-today/", views.PsychologistTodayView.as_view()),
    path("admin-overview/", views.AdminOverviewDashboardView.as_view()),
]
