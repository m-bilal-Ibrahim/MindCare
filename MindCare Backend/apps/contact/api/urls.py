"""URL routes for the contact API, included under /api/v1/contact/."""

from django.urls import path

from apps.contact.api.views import ContactView

app_name = "contact"

urlpatterns = [path("", ContactView.as_view(), name="contact")]
