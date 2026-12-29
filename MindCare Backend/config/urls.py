"""
URL configuration for the config project.

Each app's api/urls.py is mounted under /api/v1/<app-name>/.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
)

API_V1_APPS = [
    "accounts",
    "contact",
    "reference",
    "stats",
    "ai",
    "motivation",
    "wellness",
    "patients",
    "psychologists",
    "relationships",
    "appointments",
    "clinical_notes",
    "journals",
    "recommendations",
    "wearables",
    "reports",
    "payments",
    "notifications",
    "communities",
    "moderation",
    "ngo",
    "rewards",
    "emergency",
    "messaging",
    "chat",
    "dashboard",
]

api_v1_patterns = [
    path(f"{app.replace('_', '-')}/", include(f"apps.{app}.api.urls"))
    for app in API_V1_APPS
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1_patterns)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="api-docs"
    ),
]


def media_patterns():
    """Uploaded files on local disk, so their links open under `runserver`.
    `static()` returns nothing unless DEBUG, and nothing for a storage URL with a
    host: production serves signed storage links, never this."""
    return static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


urlpatterns += media_patterns()
