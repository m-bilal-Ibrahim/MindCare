"""URL routes for the appointments API, included under /api/v1/appointments/."""

from django.urls import path

from apps.appointments.api import views

app_name = "appointments"

urlpatterns = [
    # Psychologists: set-up and their sessions (Phase 2 module 4)
    path(
        "psychologist/settings/",
        views.BookingSettingsView.as_view(),
        name="psychologist-settings",
    ),
    path(
        "psychologist/working-hours/",
        views.WorkingHoursView.as_view(),
        name="psychologist-working-hours",
    ),
    path(
        "psychologist/days-off/",
        views.DaysOffView.as_view(),
        name="psychologist-days-off",
    ),
    path(
        "psychologist/days-off/<int:day_off_id>/",
        views.DayOffDetailView.as_view(),
        name="psychologist-day-off",
    ),
    path(
        "psychologist/calendar/",
        views.CalendarView.as_view(),
        name="psychologist-calendar",
    ),
    path(
        "psychologist/calendar/overrides/<str:date>/",
        views.DateOverrideView.as_view(),
        name="psychologist-calendar-override",
    ),
    path(
        "psychologist/calendar/blocks/",
        views.BlocksView.as_view(),
        name="psychologist-calendar-blocks",
    ),
    path(
        "psychologist/calendar/blocks/<int:block_id>/",
        views.BlockDetailView.as_view(),
        name="psychologist-calendar-block",
    ),
    path(
        "psychologist/calendar/slots/",
        views.SlotStatusView.as_view(),
        name="psychologist-calendar-slots",
    ),
    path(
        "psychologist/calendar/pattern/",
        views.PatternView.as_view(),
        name="psychologist-calendar-pattern",
    ),
    path(
        "psychologist/calendar/leave/",
        views.LeaveView.as_view(),
        name="psychologist-calendar-leave",
    ),
    path(
        "psychologist/calendar/leave/<int:leave_id>/",
        views.LeaveDetailView.as_view(),
        name="psychologist-calendar-leave-detail",
    ),
    path(
        "psychologist/slots/",
        views.PsychologistSlotsView.as_view(),
        name="psychologist-slots",
    ),
    path(
        "psychologist/sessions/",
        views.PsychologistSessionsView.as_view(),
        name="psychologist-sessions",
    ),
    path(
        "psychologist/sessions/<int:session_id>/confirm/",
        views.ConfirmSessionView.as_view(),
        name="psychologist-session-confirm",
    ),
    path(
        "psychologist/sessions/<int:session_id>/propose/",
        views.ProposeSessionView.as_view(),
        name="psychologist-session-propose",
    ),
    path(
        "psychologist/sessions/<int:session_id>/cancel/",
        views.PsychologistCancelSessionView.as_view(),
        name="psychologist-session-cancel",
    ),
    path(
        "psychologist/sessions/<int:session_id>/outcome/",
        views.SessionOutcomeView.as_view(),
        name="psychologist-session-outcome",
    ),
    # Patients: slots with their current psychologist, and their sessions
    path("slots/", views.SlotsView.as_view(), name="slots"),
    path("sessions/", views.PatientSessionsView.as_view(), name="sessions"),
    path(
        "sessions/<int:session_id>/accept/",
        views.AcceptProposalView.as_view(),
        name="session-accept",
    ),
    path(
        "sessions/<int:session_id>/cancel/",
        views.PatientCancelSessionView.as_view(),
        name="session-cancel",
    ),
    path(
        "sessions/<int:session_id>/reschedule/",
        views.RescheduleSessionView.as_view(),
        name="session-reschedule",
    ),
]
